# Development narrative (how the solution was built with AI)

This is a distilled, honest log of how I directed an AI coding agent (Claude Code) to
build this solution. The raw, turn-by-turn transcript is exported alongside it (see
[README.md](README.md)); this file is the readable version of the *reasoning chain* —
what we tried, what the data said, what broke, and why each decision was made.

The work was deliberately **evidence-first**: every design choice was forced by a
measurement or a picture, not assumed up front.

---

## 1. Understand the problem before touching it

I had the agent read the whole assessment site (Understand / Playground / Task / Get
started / Test / Submit) and the starter kit's `CONTRACT.md`, then state the problem back
in one line: *the official cadastre outlines are the right shape but sit a few metres off
the real fields; return a better boundary per plot plus an honest confidence, and flag the
ones you can't place.* Key contract facts that shaped everything: output is a per-plot
`predictions.geojson` with `status` (corrected/flagged) and a **scored** confidence;
grading is IoU vs hidden truth, **confidence calibration**, and **restraint** (don't move
already-correct plots); and an explicit warning **not to overfit to the handful of public
truths**.

## 2. Make the plumbing work (and discover a real data bug)

The kit's `quickstart.py` crashed in `pyproj` (`Error creating Transformer from CRS`).
Two root causes, found by inspecting env + the raster CRS:

1. The machine had a global `PROJ_LIB` pointing at PostgreSQL's old PROJ database, which
   shadowed the wheel's data and broke every transform. Fixed with a small shim
   (`_projenv.py`) that pins PROJ to pyproj's bundled DB — a no-op on a clean machine.
2. `imagery.tif`'s CRS is a degenerate `LOCAL_CS["WGS 84 / Pseudo-Mercator"]` with no EPSG
   authority, so a generic `from_crs('EPSG:4326', src.crs)` fails. Decision: **don't trust
   the CRS tag** — treat imagery as EPSG:3857 (the contract says so) and do all pixel work
   through the raster's affine transform, which needs no CRS. (`solution/geo.py`.)

## 3. Characterise the error — let the data choose the method

Before writing any correction, I measured the official→truth displacement for every public
truth in true metres (`explore.py`):

- The shift is **per-plot, ~4–19 m**, with a **coherent component** (Vadner dy≈+11 m,
  Malatavadi dx≈+10 m) **plus local variation** — exactly the kit's hint "a coherent
  offset, but not entirely."
- Crucially, IoU after the *per-plot optimal translation* jumps to **0.79–1.00**, and
  truth/official area ratio ≈ 1.0. → **The shape is right; it just needs translating.**
  Rotation/reshape is mostly unnecessary, so I did not build it.
- `boundaries.tif` is a binary field-edge raster. I overlaid official (red) / truth
  (green) / boundary-hints (cyan) on the imagery and *looked*: the truth wraps the visible
  field and the hints trace real edges crisply (weaker on tiny interior plots). → Edges are
  a strong registration target; small interior plots are where confidence should drop.

## 4. The method: chamfer edge-registration + a self-estimated drift field

- **Per-plot registration** (`solution/align.py`): rasterise the rigid outline, build an
  edge map (image Sobel gradient ∪ boundary hints), distance-transform it, and find the
  translation minimising mean outline→edge distance. The whole cost surface is one FFT
  cross-correlation, so it scales to ~2,500 plots/village in ~70 s. A rigid outline can't
  fold onto one edge, so the minimum is well-localised.
- **Validation gate:** on Vadner this recovered the truths immediately (median IoU
  0.58→0.85). On dense Malatavadi the raw match **failed** (0.51→0.02) — the small outline
  locked onto the wrong neighbouring field. That failure is what motivated the next piece.
- **Drift field** (`solution/field.py`): estimate the village drift *from the plots
  themselves* (no truth) — take the confident registrations and, per plot, predict a local
  drift as the distance-weighted average of confident neighbours (global robust median as
  fallback). A second pass re-solves each cached cost surface with a penalty pulling it
  toward that local prior.

## 5. Two bugs the measurements caught (not guesses)

1. **Prior too strong.** A fixed penalty dragged *confident, correct* plots onto the global
   offset (every plot snapped to the same shift). Fix: make the prior pull **adaptive** —
   ~0 where the data minimum is sharp (data wins), strong only where it's ambiguous.
2. **Confidence measured in pixels.** Thresholds tuned on Vadner (1.2 m/px) silently broke
   on Malatavadi (0.6 m/px): the *same* metre-accuracy looked twice as bad in pixels, so
   confidence there became noise and flagged the good plot while keeping a bad one. Fix:
   **measure cost/contrast in metres**, making the confidence transfer across villages.

## 6. Confidence and restraint, by design

Confidence is dominated by **edge-fit** (does the outline actually sit on real edges?),
then how **distinct** that match is, then whether it **agrees with the coherent drift**,
gated by whether there were edges at all. Poor-fit corrections are scored *low on purpose*
— an honest low number calibrates better than a flattering one. Restraint: a dead-zone
keeps plots that are already aligned exactly where they are, and ambiguous plots are
flagged (kept official) rather than moved.

## 7. Result and discipline

Final self-scores (public truths, see [README.md](README.md)) show both villages improve
over the official position with confidence that is monotonic in accuracy across two
different pixel scales. I deliberately **stopped tuning** on the 9 public truths once the
method was principled and calibrated — the contract grades the hidden set and the thinking,
not this sample. The honest weak spot is thin/elongated parcels (translation is
underdetermined along the long axis); those correctly receive low confidence.
