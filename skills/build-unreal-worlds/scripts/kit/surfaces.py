"""Points on surfaces, for the checks. A surface is an array of triangles [n, 3 corners, xyz] in metres."""

import numpy as np


def triangle_areas(tris):
    return np.linalg.norm(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]), axis=1) / 2


def scatter_points(tris, count):
    """So many points at random on each triangle, and its corners. Returns the points, and for each the number of its triangle.
    The same surface gives the same points."""
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    on = np.repeat(np.arange(len(tris)), count)
    u, v = np.random.default_rng(1).random((2, len(on)))
    outside = u + v > 1
    u[outside], v[outside] = 1 - u[outside], 1 - v[outside]
    inner = a[on] + u[:, None] * (b - a)[on] + v[:, None] * (c - a)[on]
    every = np.arange(len(tris))
    return np.r_[inner, a, b, c], np.r_[on, every, every, every]


def pieces_in_box(tris, lo, hi, longest):
    """The part of a surface that reaches into a box, cut into triangles whose sides are no longer than `longest`. Without the cut,
    a box of a few centimetres on a field of two triangles would ask for points on the whole field."""
    done = []
    while len(tris):
        tris = tris[((tris.max(1) >= lo) & (tris.min(1) <= hi)).all(1)]
        sides = np.linalg.norm(tris - np.roll(tris, 1, axis=1), axis=2).max(1)
        done.append(tris[sides <= longest])
        a, b, c = tris[sides > longest].transpose(1, 0, 2)
        ab, bc, ca = (a + b) / 2, (b + c) / 2, (c + a) / 2
        tris = np.concatenate([np.stack(t, 1) for t in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])
    return np.concatenate(done) if done else tris


def bounds(tris):
    return tris.min((0, 1)), tris.max((0, 1))
