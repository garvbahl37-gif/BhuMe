# 5-minute video script (screen recording)

The brief: walk through your **approach**, not a polished demo — what you tried, what the
data told you, where it broke, what you'd do next. Share your screen with the repo + the
sample overlays open. Suggested timing below (~5 min).

> **You do NOT need to run the code live** (a real run is ~70-110s/village). Show the
> already-captured scorecards in [`sample_scorecards.txt`](sample_scorecards.txt) and the
> overlay PNGs in this folder. If you want a terminal on screen, pre-run before recording
> and show the finished output.

---

### 0:00–0:40 — The problem (show CONTRACT.md / the assessment page)
"The official cadastre outlines are the right shape but sit a few metres off the real
fields. For each plot I return a better boundary plus a confidence, and flag the ones I
can't place. It's graded on IoU vs hidden truth, on whether my confidence tracks accuracy,
and on restraint — not moving plots that are already correct."

### 0:40–1:40 — Let the data choose the method (show explore.py output + an overlay)
"Before writing any correction I measured the official→truth shift for every public truth.
Three things decided the whole design:
- the error is a per-plot translation of 4–19 m — coherent across the village but varying
  locally;
- after the optimal *translation* the IoU jumps to ~0.8–1.0 and the areas match — so the
  shape is right, I only need to move it, not reshape it;
- and when I overlaid the data, the truth wraps the visible field and the boundary-hint
  raster traces real edges. So: align the outline to image edges by translation."

### 1:40–3:00 — The method (show solution/align.py + pipeline.py)
"For each plot I slide its rigid outline over an edge map — image gradient plus the boundary
hints — and pick the translation that minimises the mean outline-to-edge distance. The whole
cost surface is one FFT, so it's ~70 s for 2,500 plots.
On the big, clear village this nailed it. On the dense village it failed — the small outline
locked onto the wrong neighbouring field. So I estimate the village's drift **from the plots
themselves**: confident registrations vote for a smooth local drift, and a second pass pulls
ambiguous plots toward it — but only ambiguous ones; a plot with a sharp edge match keeps
its own answer."

### 3:00–4:00 — Confidence, restraint, and a bug worth showing (show the scorecards)
"Confidence is dominated by how tightly the corrected outline actually sits on edges, then
how distinct that match is, then whether it agrees with the neighbourhood drift.
One bug worth showing: I first measured edge-fit in pixels, and the thresholds I tuned on
the 1.2 m/px village silently broke on the 0.6 m/px one — same accuracy, twice the pixel
distance. Switching to metres made confidence transfer across both villages. That's why the
calibration is strong on both despite the 2× resolution difference."

### 4:00–4:45 — Results (show run.py --score output + overlays)
"Vadnerbhairav: median IoU 0.61→0.89, confidence-vs-accuracy Spearman 0.83. Malatavadi:
0.51→0.72, perfectly ordered on the sample. I deliberately stopped tuning on the nine public
truths — the grade is the hidden set and the thinking, not this sample."

### 4:45–5:00 — What's next
"Sub-pixel and small-rotation refinement for the last few percent; thin elongated parcels
are the honest weak spot — translation is underdetermined along their long axis, so they get
low confidence today; and detecting genuine area discrepancies for a scale correction, not
just a move."
