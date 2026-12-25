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


def bounds(tris):
    return tris.min((0, 1)), tris.max((0, 1))
