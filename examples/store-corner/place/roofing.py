"""What keeps the rain off and leads it away: corrugated iron, gutters and downpipes."""

import math

import numpy as np
import trimesh

from kit.mesh import face_outward, grid_faces, sleeve_faces
from kit.parts import bent, col, noise, normals, tube


def corrugated_iron(m, mat, o, across, down, wid, length, pitch=0.0762, amp=0.0088, seed=0, nd=10, sag=0.0):
    """Corrugated iron laid in sheets; o is a top corner, across and down are unit vectors."""
    r = np.random.default_rng(seed)
    across, down = np.array(across, float), np.array(down, float)
    up = np.cross(across, down)
    up = up if up[2] > 0 else -up
    x = 0.0
    k = 0
    while x < wid - 0.01:
        w = min(0.61, wid - x)
        lap = 0.038
        na = max(4, int((w + lap) / pitch * 12))
        a = np.linspace(x, min(x + w + lap, wid), na)
        b = np.linspace(0, length, nd + 1)
        A, B = np.meshgrid(a, b, indexing="ij")
        z = (
            amp * np.cos(2 * np.pi * A / pitch)
            + 0.0014 * (k % 2)
            + sag * np.sin(np.pi * B / length)
            + 0.0025 * noise(np.stack([A, B], -1), 0.7, seed + k)
        )
        P = np.asarray(o, float) + A[..., None] * across + B[..., None] * down + z[..., None] * up
        f = grid_faces(na, nd + 1)
        X = P.reshape(-1, 3)
        f, N = face_outward(f, normals(X, f), up)
        tn = r.uniform(0.25, 0.75)
        val = np.clip(-np.cos(2 * np.pi * A / pitch), 0, 1).ravel()
        bb = (B / length).ravel()
        g = np.clip(0.2 + 0.35 * val + 0.25 * noise(X, 0.5, 91), 0, 1)
        rust = np.clip(
            0.28 + 0.3 * noise(X, 0.55, 92) + 0.28 * val + 0.3 * np.exp(-(((1 - bb) / 0.06) ** 2)) + 0.22 * np.exp(-((bb / 0.05) ** 2)),
            0,
            1,
        )
        uv = np.c_[A.ravel(), B.ravel()] + r.uniform(0, 5, 2)
        m.tris(mat, X, f, uv=uv, col=col(len(X), tn, g, rust), nrm=N)
        m.tris(mat + "Under", X - up * 0.0016, f[:, ::-1], uv=uv, col=col(len(X), tn, 0.5, 0.2), nrm=-N)
        x += w
        k += 1
        for by in np.linspace(0.12, length - 0.12, max(2, int(length / 0.75) + 1)):  # nail heads on the crests
            for ax in np.arange(math.ceil((x - w) / pitch) * pitch + pitch, x - 0.02, pitch * 3):
                c = np.asarray(o, float) + across * ax + down * by + up * (amp + 0.003)
                s = trimesh.creation.icosphere(1, 0.008)
                s.apply_scale([1, 1, 0.6])
                s.apply_translation(c)
                m.tris(mat, s.vertices, s.faces, col=col(len(s.vertices), 0.3, 0.6, 0.9))


def gutter(m, a, b, rng, r=0.058, mat="PaintRed"):
    """A half-round gutter from a to b. rng bends its brackets a little."""
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    L = np.linalg.norm(d)
    d /= L
    s = np.cross(d, [0, 0, 1])
    n = int(L / 0.3) + 2
    for gt in np.arange(0.25, L, 0.85):  # strap brackets, each bent round by hand
        aa = np.linspace(-0.15, math.pi + 0.15, 9) + rng.normal(0, 0.03)
        c0 = a + d * gt
        tube(
            m,
            "BlackIron",
            [c0 + s * math.cos(v) * (r + 0.004) - np.array([0, 0, 1]) * math.sin(v) * (r + 0.004) for v in aa],
            0.0045,
            6,
        )
    an = np.linspace(-0.05, math.pi + 0.05, 12)
    sec = np.r_[np.c_[np.cos(an) * r, -np.sin(an) * r], np.c_[np.cos(an[::-1]) * (r - 0.003), -np.sin(an[::-1]) * (r - 0.003)]]
    k = len(sec)
    t = np.linspace(0, L, n)
    V = (
        a
        + t[:, None, None] * d
        + sec[None, :, :1] * s
        + (sec[None, :, 1:] + (0.006 * noise(np.c_[t, t * 0], 1.7, 8))[:, None, None]) * [0, 0, 1]
    ).reshape(-1, 3)
    f = sleeve_faces(n, k)
    side = np.tile(np.r_[np.ones(12), -np.ones(12)], n)  # the outside of the bowl, then its inside
    f, N = face_outward(f, normals(V, f), (V - np.repeat(a + t[:, None] * d, k, 0)) * side[:, None])
    m.tris(mat, V, f, uv=np.c_[np.repeat(t, k), np.tile(np.arange(k) * 0.02, n)], col=col(len(V), 0.5, 0.4, 0.1), nrm=N)


def downpipe(m, pts, bottom, R=0.036):
    """Round downpipe hung from a gutter outlet. bottom is the underside of the gutter; the outlet must reach up into it."""
    assert pts[0][2] > bottom, "downpipe does not reach its gutter"
    P = bent(pts)
    tube(m, "PaintRed", P, R, 18, g=0.4)
    top = np.array(pts[0], float)
    tube(m, "PaintRed", [top, top - [0, 0, 0.035], top - [0, 0, 0.07]], R + 0.009, 18, g=0.4)  # outlet
    for a, b in ((pts[1], pts[2]), (pts[2], pts[1])):  # socket collars where the swan-neck joins
        a, b = np.array(a, float), np.array(b, float)
        u = (b - a) / np.linalg.norm(b - a)
        c = a + u * min(0.075, np.linalg.norm(b - a) * 0.4)
        tube(m, "PaintRed", [c, c + u * 0.012, c + u * 0.024], R + 0.005, 18, g=0.5)
