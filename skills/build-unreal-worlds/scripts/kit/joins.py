#!/usr/bin/env python3
# /// script
# dependencies = ["numpy", "scipy"]
# ///
"""Checks that visible parts really meet: a pipe its gutter, a rail its two posts, a lantern its wall.

A generator names its parts with Mesh.piece(). A world lists what must meet what in joins.json:

  {"piece": "verandah downpipe", "meets": "verandah gutter"}
  {"piece": "* rail *", "meets": "* post *", "at_least": 2}

  uv run joins.py PROJECT/Source_Assets/gen joins.json

Names may hold * and ?. Every part that fits "piece" has to come within the tolerance of at least that many parts that
fit "meets". The tolerance is 10 mm: wide enough for how the surfaces are sampled, and narrower than a gap anyone sees.
"""

import fnmatch
import glob
import json
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

TOLERANCE = 0.010
SPACING = 0.003
MOST_POINTS = 400_000


def load(folder, files="*.pieces.npz"):
    """{piece name: triangles [n, 3, 3]} from everything the generators wrote, or from some of the files."""
    pieces = {}
    for file in sorted(glob.glob(os.path.join(folder, files))):
        with np.load(file) as z:
            for key in z.files:
                pieces.setdefault(key.split("|", 1)[1], []).append(z[key])
    return {name: np.concatenate(t) for name, t in pieces.items()}


def box(tris):
    return tris.min((0, 1)), tris.max((0, 1))


def sample(tris, lo, hi):
    """Points spread over the part of a surface that lies inside a box."""
    tris = tris[((tris.max(1) >= lo) & (tris.min(1) <= hi)).all(1)].astype(float)
    if not len(tris):
        return np.empty((0, 3))
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    count = np.ceil(area / SPACING**2)
    count = np.ceil(count * min(1.0, MOST_POINTS / count.sum())).astype(int)
    i = np.repeat(np.arange(len(tris)), count)
    u, v = np.random.default_rng(1).random((2, len(i)))
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    p = np.r_[a[i] + u[:, None] * (b - a)[i] + v[:, None] * (c - a)[i], a, b, c]
    return p[((p >= lo) & (p <= hi)).all(1)]


def gap(one, other, reach=0.05):
    """Distance between two surfaces in metres, or infinity when it is more than the reach."""
    (lo1, hi1), (lo2, hi2) = box(one), box(other)
    lo, hi = np.maximum(lo1, lo2) - reach, np.minimum(hi1, hi2) + reach
    if (lo > hi).any():
        return np.inf
    p, q = sample(one, lo, hi), sample(other, lo, hi)
    if not len(p) or not len(q):
        return np.inf
    return float(cKDTree(q).query(p, distance_upper_bound=reach)[0].min())


def check(pieces, joins, tolerance=TOLERANCE):
    """One line per broken join. A rule that fits no part is broken too, because it checks nothing."""
    broken = []
    for rule in joins:
        ones, others = fnmatch.filter(pieces, rule["piece"]), fnmatch.filter(pieces, rule["meets"])
        if not ones or not others:
            broken.append(f"no part is called {rule['piece'] if not ones else rule['meets']!r}")
        for name in ones:
            gaps = sorted(gap(pieces[name], pieces[o]) for o in others if o != name)
            need = rule.get("at_least", 1)
            if sum(g <= tolerance for g in gaps) < need:
                worst = gaps[need - 1] if len(gaps) >= need else np.inf
                size = f"{worst * 1000:.0f} mm away" if np.isfinite(worst) else "more than 50 mm away"
                broken.append(f"{name} does not meet {rule['meets']}: {size}")
    return broken


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    folder, rules = sys.argv[1:3]
    parts, joins = load(folder), json.load(open(rules, encoding="utf-8"))["joins"]
    faults = check(parts, joins)
    print("\n".join("FAIL " + f for f in faults) or f"pass {len(joins)} kinds of join hold across {len(parts)} parts")
    sys.exit(bool(faults))
