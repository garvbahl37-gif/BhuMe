# BhuMe Boundary Take-Home — solution

**Problem.** Maharashtra's official cadastre outlines have the right *shape* but sit a few
metres off the real fields (an artefact of georeferencing old paper maps). For each plot,
return a better on-the-ground boundary **plus an honest confidence**, and **flag** the plots
that can't be confidently placed.

**Approach in one line.** The shape is right, so correct it by **translation**: slide each
plot's rigid outline onto the field edges visible in the satellite image (chamfer edge
registration), regularised by a **drift field estimated from the village itself**, with a
confidence that reflects how well the outline actually lands on real edges.

> My code is in [`solution/`](solution/). The `bhume/` package, `CONTRACT.md` and
> `quickstart.py` are the provided starter kit, unchanged except where noted.

---

## How to run

```bash
uv sync                       # installs deps incl. scikit-image (Python 3.12)
# download the two bundles into data/ (see "Get the data" below), then:
uv run run.py --all --score   # writes data/<village>/predictions.geojson and self-scores
uv run run.py data/<village_slug>   # run a single (incl. unseen) village
uv run report.py              # re-print scorecards from existing predictions
```

`run.py` works on **any** village folder containing `input.geojson` + `imagery.tif`
(+ optional `boundaries.tif`); it does **not** need `example_truths.geojson` — that is only
used by `--score`. So the same command runs on the hidden villages.

### Get the data
Download both bundles from the assessment's **Get started** page and unzip into `data/`:
`data/34855_vadnerbhairav_chandavad_nashik/` and `data/12429_malatavadi_chandgad_kolhapur/`,
each with `input.geojson`, `imagery.tif`, `boundaries.tif`, `example_truths.geojson`. The
large rasters are git-ignored; the vector files and my `predictions.geojson` are committed.

---

## Results (self-scored on the public example truths)

| Village | Plots | Corrected / Flagged | Median IoU: official → predicted | Median centroid err | Calibration (Spearman conf↔IoU) |
|---|---:|---:|---:|---:|---:|
| Vadnerbhairav (Nashik), ~1.2 m/px | 2,457 | 6 / 0 | **0.61 → 0.89** (+0.23) | 4.1 m | **0.83** |
| Malatavadi (Kolhapur), ~0.6 m/px | 2,508 | 3 / 0 | **0.51 → 0.72** (+0.20) | 5.8 m | **1.00** (n=3) |

> The public truths are a handful per village, so these are a **directional check, not a
> grade** (the kit says as much). The point they demonstrate: the method **improves over the
> official position** and its **confidence tracks accuracy on both villages despite a 2×
> difference in pixel size** — i.e. it generalises without per-village hand-tuning. I
> deliberately stopped tuning on these 9 points to avoid overfitting.

Sample overlays — **red = official, green = hand-aligned truth, yellow = my prediction**:

| Vadnerbhairav #1710 (clear fields) | Malatavadi #1966 (dense parcels) |
|---|---|
| ![](docs/vadner_1710_corrected.png) | ![](docs/malatavadi_1966_corrected.png) |

The yellow prediction lands on the visible field where the red official sat metres off. The
edge target the registration uses (image gradient ∪ boundary hints, shown in cyan) is in
[`docs/vadner_1710_edge_target.png`](docs/vadner_1710_edge_target.png).

---

## Method

The pipeline (`solution/pipeline.py`) is two passes over the whole village.

**1. Per-plot edge registration** (`solution/align.py`).
Build an edge map from the imagery (Sobel gradient) unioned with the boundary hints, take
its distance transform, and find the translation of the plot's rasterised outline that
minimises the **mean outline-to-edge distance** (chamfer cost). The entire cost surface is
one FFT cross-correlation of the outline indicator with the distance transform — cheap
enough for ~2,500 plots in ~70 s. Because the outline is rigid, it cannot collapse onto a
single edge, so the minimum is well localised.

**2. Self-estimated drift field** (`solution/field.py`).
The error is "coherent but spatially varying", so I estimate the drift **from the plots
themselves** (no truth): take the confident pass-1 registrations and, for each plot, predict
a local drift as the distance-weighted average of confident neighbours, falling back to a
global robust median where neighbours are sparse. Pass 2 re-solves each cached cost surface
with a penalty pulling it toward that local prior. The pull is **adaptive**: ≈0 where the
plot's own edge match is sharp (data wins), strong where it's ambiguous (the coherent drift
wins). This is what rescues the dense village, where a small outline otherwise locks onto
the wrong neighbouring field.

**3. Confidence and restraint.**
Confidence is dominated by **edge-fit** (does the corrected outline actually sit on real
edges, in metres so it transfers across pixel scales?), then how **distinct** that match is
(`contrast`), then whether it **agrees with the neighbourhood drift**, gated by whether
there were edges to align to at all. A plot is **flagged** (kept at the official position)
when confidence is low or there are no usable edges, and a dead-zone leaves
already-aligned plots untouched — both serving the *restraint* metric. Poor-fit corrections
get deliberately low confidence: an honest low number calibrates better than a flattering
one.

### Files
```
solution/geo.py        CRS/raster helpers that bypass the mislabeled imagery CRS (EPSG:3857)
solution/align.py      chamfer registration + cached, re-solvable cost surface
solution/field.py      drift field from the plots themselves
solution/pipeline.py   two-pass orchestration, confidence, flagging  ← the method
run.py / report.py     CLI: run+score / re-score
explore.py, viz*.py    the analysis that drove the design (error characterisation, overlays)
_projenv.py            pins PROJ data (defends against a broken system PROJ_LIB)
```

## What I'd do next
- **Sub-pixel + tiny rotation** refinement around the chamfer minimum for the last few % of
  IoU on large fields.
- **Thin/elongated parcels** are the honest weak spot — translation is underdetermined along
  the long axis (aperture problem); they correctly get low confidence today, but a
  shape-aware or along-edge constraint could place them.
- **Area discrepancies:** a minority of plots have drawn area disagreeing with the recorded
  7/12 area (+pot-kharaba); detecting those and proposing a scale correction (rather than
  only translation) is the natural extension.

## Notes on the starter kit
- Added `scikit-image` to `pyproject.toml` (used for the edge map and outline rasterisation).
- Added `_projenv.py` and a CRS-tolerant `solution/geo.py` because the bundled `imagery.tif`
  carries a degenerate `LOCAL_CS` tag; the kit's `bhume/geo.py` raises on it. The provided
  `score`/`load`/`write_predictions` are used unchanged.
