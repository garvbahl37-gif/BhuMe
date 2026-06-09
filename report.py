#!/usr/bin/env python3
"""Self-score existing predictions.geojson files against the example truths.

    uv run report.py            # both bundled villages
    uv run report.py <dir> ...  # specific village dirs

Reads predictions already written by run.py (does not recompute them), so it's a quick
way to re-print the scorecards. See run.py --score to compute and score in one step.
"""
from __future__ import annotations

import _projenv  # noqa: F401

import sys
from pathlib import Path

from bhume import load, score
from bhume.io import read_predictions

VILLAGES = [
    "data/34855_vadnerbhairav_chandavad_nashik",
    "data/12429_malatavadi_chandgad_kolhapur",
]


def main(argv):
    for d in (argv or VILLAGES):
        village = load(d)
        pred_path = Path(d) / "predictions.geojson"
        if not pred_path.exists():
            print(f"[{village.slug}] no predictions.geojson — run: uv run run.py {d}")
            continue
        preds = read_predictions(pred_path)
        if village.example_truths is None:
            print(f"[{village.slug}] no example_truths to score against")
            continue
        print(score(preds, village))
        print()


if __name__ == "__main__":
    main(sys.argv[1:])
