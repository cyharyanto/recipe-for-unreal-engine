#!/usr/bin/env python3
# /// script
# dependencies = ["numpy==2.5.5", "scipy==1.18.1"]
# ///
"""Checks that visible parts really meet: a pipe its gutter, a rail its two posts, a lantern its wall.

A generator names its parts with Mesh.piece(). A world lists what must meet what in joins.json:

  {"piece": "verandah downpipe", "meets": "verandah gutter"}
  {"piece": "* rail *", "meets": "* post *", "at_least": 2}

  uv run joins.py PROJECT/Source_Assets/gen joins.json

Names may hold * and ?. Every part that fits "piece" has to come within the tolerance of at least that many parts that
fit "meets". The tolerance is 10 mm: wide enough for how the surfaces are sampled, and narrower than a gap anyone sees
in passing. When an intent.json beside the rules names another viewer, everything is measured in that viewer's size.
"""

import fnmatch
import glob
import json
import os
import pathlib
import sys

import numpy as np
from scipy.spatial import cKDTree

from intent import NOTICED, Intent
from kit.surfaces import bounds, pieces_in_box, scatter_points, triangle_areas

TOLERANCE = NOTICED
REACH = 0.05  # metres: a gap is measured up to here
SPACING = 0.003
MOST_POINTS = 400_000


def load_pieces(folder, files="*.pieces.npz"):
    """{piece name: triangles [n, 3, 3]} from everything the generators wrote, or from some of the files."""
    pieces = {}
    for file in sorted(glob.glob(os.path.join(folder, files))):
        with np.load(file) as z:
            for key in z.files:
                pieces.setdefault(key.split("|", 1)[1], []).append(z[key])
    return {name: np.concatenate(t) for name, t in pieces.items()}


def sample_surface(tris, lo, hi):
    """Points spread over the part of a surface that lies inside a box."""
    tris = pieces_in_box(tris.astype(float), lo, hi, longest=max(np.max(hi - lo), 0.1))
    if not len(tris):
        return np.empty((0, 3))
    count = np.ceil(triangle_areas(tris) / SPACING**2)
    count = np.ceil(count * min(1.0, MOST_POINTS / count.sum())).astype(int)
    p, _ = scatter_points(tris, count)
    return p[((p >= lo) & (p <= hi)).all(1)]


def measure_gap(one, other, reach=REACH):
    """Distance between two surfaces in metres, or infinity when it is more than the reach."""
    (lo1, hi1), (lo2, hi2) = bounds(one), bounds(other)
    lo, hi = np.maximum(lo1, lo2) - reach, np.minimum(hi1, hi2) + reach
    if (lo > hi).any():
        return np.inf
    p, q = sample_surface(one, lo, hi), sample_surface(other, lo, hi)
    if not len(p) or not len(q):
        return np.inf
    return float(cKDTree(q).query(p, distance_upper_bound=reach, workers=-1)[0].min())


def find_broken_joins(pieces, joins, scale=1.0):
    """One line per broken join. A rule that fits no part is broken too, because it checks nothing. scale: of the viewer."""
    pieces = {name: tris / scale for name, tris in pieces.items()}
    broken = []
    for rule in joins:
        ones, others = fnmatch.filter(pieces, rule["piece"]), fnmatch.filter(pieces, rule["meets"])
        if not ones or not others:
            broken.append(f"no part is called {rule['piece'] if not ones else rule['meets']!r}")
        for name in ones:
            gaps = sorted(measure_gap(pieces[name], pieces[o]) for o in others if o != name)
            need = rule.get("at_least", 1)
            if sum(gap <= TOLERANCE for gap in gaps) < need:
                worst = gaps[need - 1] if len(gaps) >= need else np.inf
                size = f"{worst * scale * 1000:.3g} mm away" if np.isfinite(worst) else f"more than {REACH * scale * 1000:.3g} mm away"
                broken.append(f"{name} does not meet {rule['meets']}: {size}")
    return broken


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    folder, rules = sys.argv[1:3]
    parts, joins = load_pieces(folder), json.load(open(rules, encoding="utf-8"))["joins"]
    faults = find_broken_joins(parts, joins, Intent.read(pathlib.Path(rules).parent).viewer.scale)
    print("\n".join("FAIL " + f for f in faults) or f"pass {len(joins)} kinds of join hold across {len(parts)} parts")
    sys.exit(bool(faults))
