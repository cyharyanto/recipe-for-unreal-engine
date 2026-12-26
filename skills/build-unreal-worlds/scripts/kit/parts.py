"""Building blocks for finished surfaces: noise, stones, timber, blocks, tubes and turned parts. Vertex colour meaning, shared with the materials:
R = this piece's own tint (0.5 neutral), G = dirt / age, B = lichen or moss, A = polish from use."""

import math

import numpy as np
import trimesh

from kit.mesh import WORLD, box_solid, face_outward, sleeve_faces

SEED = WORLD["seed"]


def noise(p, size, seed=0, n=14):
    """Smooth noise in about -1..1; size is the feature size in metres."""
    r = np.random.default_rng(abs(int(seed)))
    p = np.asarray(p, float)
    d = p.shape[-1]
    k = r.normal(size=(n, d))
    k /= np.linalg.norm(k, axis=1, keepdims=True)
    k *= 2 * np.pi / (size * r.uniform(0.7, 1.9, (n, 1)))
    return np.sin(p @ k.T + r.uniform(0, 6.283, n)).sum(-1) / math.sqrt(n / 2) * 0.7


def fbm(p, size, seed=0, oct=3):
    return sum(noise(p, size / 2.1**i, seed + i) * 0.55**i for i in range(oct))


def normals(V, F):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    N = np.stack([np.bincount(F.ravel(), np.repeat(n[:, i], 3), len(V)) for i in range(3)], 1)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def col(n, r=0.5, g=0.0, b=0.0, a=0.0):
    return np.stack([np.broadcast_to(np.asarray(q, float), (n,)) for q in (r, g, b, a)], 1)


def batch(m, mat, V, F, uv, C):
    """V [pieces, verts, 3], all with the same triangles F."""
    s, k, _ = V.shape
    FF = (F[None] + (np.arange(s) * k)[:, None, None]).reshape(-1, 3)
    V = V.reshape(-1, 3)
    m.tris(mat, V, FF, uv=uv.reshape(-1, 2), col=C.reshape(-1, 4), nrm=normals(V, FF))


_ico = {}


def rocks(m, mat, cen, size, rot, rng, sub=3, soft=46, rough=0.05, tint=None, moss=None):
    """Angular field stones: a sphere pushed onto a random set of split faces. cen [n,3], size [n,3] full extents, rot [n,3,3]."""
    if sub not in _ico:
        t = trimesh.creation.icosphere(sub, 1.0)
        _ico[sub] = (np.array(t.vertices), np.array(t.faces))
    U, F = _ico[sub]
    n = len(cen)
    k = 7
    P = rng.normal(size=(n, k, 3))
    P /= np.linalg.norm(P, axis=2, keepdims=True)
    dist = rng.uniform(0.74, 1.1, (n, k))
    box = np.r_[np.eye(3), -np.eye(3)]
    A = np.concatenate([np.broadcast_to(box, (n, 6, 3)) + rng.normal(0, 0.17, (n, 6, 3)), P], 1)
    dd = np.concatenate([rng.uniform(0.84, 1.0, (n, 6)), dist], 1)
    q = np.einsum("nij,vj->nvi", A, U) / dd[:, None, :]
    r = 1 / (np.maximum(q, 1e-3) ** soft).sum(2) ** (1 / soft)
    r = np.minimum(r, 1.35)
    L = U[None] * r[..., None]
    sh = rng.uniform(0, 50, (n, 1, 3))
    s = size[:, None] / 2
    W = L * s
    W = (
        W
        + U[None]
        * ((fbm(W + sh, 0.11, 5, 2) + 0.55 * np.abs(noise(W + sh, 0.045, 6)) - 0.3) * rough * s.min(2, keepdims=True)[..., 0])[..., None]
    )
    V = np.einsum("nij,nvj->nvi", rot, W) + cen[:, None]
    sh2 = rng.uniform(0, 7, (n, 1, 2))
    up = np.einsum("nij,vj->nvi", rot, U)[..., 2]
    t = rng.uniform(0.15, 0.85, n) if tint is None else tint
    C = np.zeros((n, len(U), 4))
    C[..., 0] = t[:, None]
    C[..., 1] = np.clip(0.25 - up * 0.3 + 0.12 * noise(V, 0.2, 9), 0, 1)
    C[..., 2] = np.clip((moss[:, None] if moss is not None else 0.35) * (0.55 + 0.6 * up) + 0.35 * noise(V, 0.09, 11), 0, 1)
    # texture from the side each facet faces: every stone gets three copies of its points, one per side, so nothing smears between sides
    v = len(U)
    N = normals(V.reshape(-1, 3), (F[None] + (np.arange(n) * v)[:, None, None]).reshape(-1, 3)).reshape(n, v, 3)
    fn = np.cross(V[:, F[:, 1]] - V[:, F[:, 0]], V[:, F[:, 2]] - V[:, F[:, 0]])
    ax = np.abs(fn).argmax(2)
    uvs = np.concatenate([V[..., [1, 2]], V[..., [0, 2]], V[..., [0, 1]]], 1) + sh2
    G = F[None] + ax[..., None] * v + (np.arange(n) * 3 * v)[:, None, None]
    used, inv = np.unique(G, return_inverse=True)
    T3 = lambda q: np.concatenate([q] * 3, 1).reshape(-1, q.shape[-1])[used]
    m.tris(mat, T3(V), inv.reshape(-1, 3), uv=uvs.reshape(-1, 2)[used], col=T3(C), nrm=T3(N))


def yaw(a):
    c, s, o, z = np.cos(a), np.sin(a), np.ones_like(a), np.zeros_like(a)
    return np.stack([np.stack([c, -s, z], -1), np.stack([s, c, z], -1), np.stack([z, z, o], -1)], -2)


def tiltrot(rng, n, sd):
    r = trimesh.transformations.euler_matrix
    return np.array([r(*rng.normal(0, sd, 3))[:3, :3] for _ in range(n)])


def beam_outline(w, h, bevel, steps):
    """The cross-section of a beam with bevelled edges. steps: points along each side, so that a split surface has something to move."""
    x, y, c = w / 2, h / 2, bevel
    corners = [(-x + c, -y), (x - c, -y), (x, -y + c), (x, y - c), (x - c, y), (-x + c, y), (-x, y - c), (-x, -y + c)]
    points = []
    for p0, p1 in zip(corners[::2], corners[1::2]):
        p0, p1 = np.array(p0), np.array(p1)
        points += [p0 + (p1 - p0) * i / steps for i in range(steps)] + [p1]
    return np.array(points)


def split_grain(sections, outward, along, rough, seed, rng):
    """Turns smooth cross-sections into riven wood: a little out of square, grooved along the grain, and cracked."""
    n, k = sections.shape[:2]
    L = along[-1]
    skew = rng.normal(0, 0.09, 2)
    sections[..., 0] += sections[..., 1] * skew[0]
    sections[..., 1] += sections[..., 0] * skew[1]
    groove = rng.normal(0, rough * 0.3, k)
    cracks = np.zeros((n, k))
    for _ in range(rng.integers(4, 9)):
        middle = rng.uniform(0, L)
        half = rng.uniform(0.15, 0.7) * max(L * 0.5, 0.5)
        cracks[:, rng.integers(0, k)] -= rng.uniform(0.6, 1.7) * rough * np.clip(1 - np.abs(along - middle) / half, 0, 1) ** 0.5
    depth = groove[None] * (0.6 + 0.5 * noise(np.c_[along, along * 0], 0.8, seed + 5))[:, None] + cracks
    return sections + outward * depth[..., None]


def around_beam(outline, start, rng):
    """Where each point of the outline lies across the texture. It stays inside one plank of it: a post is one piece of wood.
    start: where the texture begins."""
    step = np.diff(np.vstack([outline, outline[:1]]), axis=0)
    sign = np.where(np.abs(step[:, 0]) >= np.abs(step[:, 1]), np.sign(step[:, 0]), np.sign(step[:, 1]))
    across = np.r_[0, np.cumsum(np.linalg.norm(step, axis=1) * sign)]
    across -= across.min()
    across *= min(1.0, 0.26 / max(across.max(), 1e-6))
    plank = rng.integers(0, 5) * 0.3 + 0.015
    return across + (plank + rng.uniform(0, max(0.27 - across.max(), 0)) - start)


def beam(
    m,
    mat,
    a,
    b,
    w,
    h,
    seed=0,
    rough=0.0015,
    bev=0.004,
    wob=0.0,
    up=(0, 0, 1),
    tint=None,
    dirt=0.2,
    moss=0.0,
    seg=0.16,
    taper=1.0,
    ends=0.0,
    chamfer=None,
    polish=0.0,
):
    """A length of timber from a to b, w wide and h deep, grain along its length. rough: split surface, wob: bend, ends: raggedness.
    chamfer: (distance from a, distance from b, size) between which the edges are cut off."""
    rng = np.random.default_rng(abs(hash((seed, round(float(a[0]), 3), round(float(a[1]), 3), round(float(b[2]), 3)))) % 2**32)
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    L = np.linalg.norm(d)
    d /= L
    up = np.asarray(up, float)
    up = up if abs(up @ d) < 0.95 else np.array([1.0, 0, 0])
    s = np.cross(up, d)
    s /= np.linalg.norm(s)
    u = np.cross(d, s)
    n = max(2, int(L / seg) + 1)
    t = np.linspace(0, 1, n)
    bev = min(bev, w * 0.3, h * 0.3)
    split = rough > 0.004
    steps = 9 if split else 3 if rough > 0.003 else 1
    outline = beam_outline(w, h, bev, steps)
    k = len(outline)
    cut = beam_outline(w, h, chamfer[2], steps) if chamfer else None
    R = np.array([(cut if chamfer and chamfer[0] < ti * L < L - chamfer[1] else outline) * (1 + (taper - 1) * ti) for ti in t])
    bend = np.stack([noise(np.c_[t * L, np.full(n, v)], max(L * 0.7, 0.8), seed + 3) for v in (0.0, 9.0)], 1) * wob
    al = np.repeat((t * L)[:, None], k, 1)
    if ends:
        al[0] += rng.uniform(0, ends, k)
        al[-1] -= rng.uniform(0, ends, k)
    sh = rng.uniform(0, 40, 3)
    grain = np.stack([al * 0.16, R[..., 0], R[..., 1]], -1) + sh
    outward = R / np.maximum(np.linalg.norm(R, axis=2, keepdims=True), 1e-9)
    R = R + outward * (fbm(grain, 0.05, 21, 2) * rough * (0.45 if split else 1))[..., None] + bend[:, None]
    if split:
        R = split_grain(R, outward, t * L, rough, seed, rng)
    V = a + al[..., None] * d + R[..., :1] * s + R[..., 1:] * u
    across = around_beam(outline, sh[1], rng)
    V = np.concatenate([V, V[:, :1]], 1)  # the first line of points once more, where the texture begins again
    uv = np.stack([np.repeat(al[:, :1], k + 1, 1) + sh[0], np.broadcast_to(across, (n, k + 1)) + sh[1]], -1)
    F = sleeve_faces(n, k + 1, closed=False)
    tint = rng.uniform(0.25, 0.75) if tint is None else tint
    X = V.reshape(-1, 3)
    dirty = np.clip(dirt + 0.25 * noise(X, 0.3, 31), 0, 1)
    mossy = np.clip(moss * (0.6 + 0.5 * noise(X, 0.12, 33)), 0, 1)
    F, N = face_outward(F, normals(X, F), (R[..., :1] * s + R[..., 1:] * u)[:, [*range(k), 0]].reshape(-1, 3))
    N = N.reshape(n, k + 1, 3)
    seam = N[:, 0] + N[:, -1]
    N[:, 0] = N[:, -1] = seam / np.maximum(np.linalg.norm(seam, axis=1, keepdims=True), 1e-9)
    m.tris(mat, X, F, uv=uv.reshape(-1, 2), col=col(len(X), tint, dirty, mossy, polish), nrm=N.reshape(-1, 3))
    for e, way in ((0, -d), (n - 1, d)):
        E = np.vstack([V[e, :k], V[e, :k].mean(0)])
        f = np.array([(j, (j + 1) % k, k) for j in range(k)])
        if np.cross(E[1] - E[0], E[k] - E[0]) @ way < 0:
            f = f[:, ::-1]
        m.tris(
            mat,
            E,
            f,
            uv=np.vstack([R[e][:, ::-1], [0, 0]]) * 0.5 + sh[:2],
            col=col(k + 1, tint, min(dirt + 0.25, 1), moss),
            nrm=np.tile(way, (k + 1, 1)),  # a sawn end is one face; shaded flat, its triangles showed as a star
        )


def block(m, mat, x, y, z, size=0.12, amp=0.0, paint=None, seed=0, tint=0.5):
    """A solid block with an uneven surface; paint(V, N) returns (dirt, lichen)."""
    skin(m, mat, box_solid(x, y, z), size, amp, paint, seed, tint)


def skin(m, mat, t, size=0.12, amp=0.0, paint=None, seed=0, tint=0.5):
    """Subdivide any solid, push it slightly out of true, and stain it."""
    F0 = np.array(t.faces)
    V0 = np.array(t.vertices)
    n = np.cross(V0[F0[:, 1]] - V0[F0[:, 0]], V0[F0[:, 2]] - V0[F0[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    P = V0[F0].reshape(-1, 3)
    V, F, idx = trimesh.remesh.subdivide_to_size(P, np.arange(len(P)).reshape(-1, 3), size, max_iter=12, return_index=True)
    own = np.zeros(len(V), int)
    own[F.ravel()] = np.repeat(idx, 3)
    N = n[own]
    W = V + (np.stack([fbm(V, 0.9, seed + i, 3) for i in range(3)], 1) * amp if amp else 0)
    g, b = paint(V, N) if paint else (np.zeros(len(V)), np.zeros(len(V)))
    FN = np.cross(W[F[:, 1]] - W[F[:, 0]], W[F[:, 2]] - W[F[:, 0]])
    FN /= np.maximum(np.linalg.norm(FN, axis=1, keepdims=True), 1e-12)
    a = np.abs(N)
    u = np.where(
        (a[:, 2] > 0.9)[:, None],
        V[:, [1, 0]],
        np.where((a[:, 0] > a[:, 1])[:, None], np.c_[V[:, 1], -V[:, 2]], np.c_[V[:, 0], -V[:, 2]]),
    )
    m.tris(mat, W, F, uv=u, col=col(len(V), tint, np.clip(g, 0, 1), np.clip(b, 0, 1)), nrm=normals(W, F) if amp else N)


def tube(m, mat, pts, rad, k=14, tint=0.5, g=0.25, b=0.1):
    """A round bar or pipe of radius rad along points. Give it a path from bent() so that corners are real bends."""
    P = np.array(pts, float)
    n = len(P)
    t = np.gradient(P, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    ref = np.array([0.31, 0.17, 0.93])
    s = np.cross(t, ref)
    s /= np.linalg.norm(s, axis=1, keepdims=True)
    u = np.cross(t, s)
    a = np.linspace(0, 2 * np.pi, k, endpoint=False)
    V = (P[:, None] + rad * (np.cos(a)[None, :, None] * s[:, None] + np.sin(a)[None, :, None] * u[:, None])).reshape(-1, 3)
    f = sleeve_faces(n, k)
    f, N = face_outward(f, normals(V, f), V - np.repeat(P, k, 0))
    m.tris(
        mat,
        V,
        f,
        uv=np.c_[np.tile(a * rad, n), np.repeat(np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))], k)],
        col=col(len(V), tint, g, b),
        nrm=N,
    )


def bent(pts, r=0.07, n=9):
    """A pipe run through these points with every corner turned as a real bend of radius r, so sections always meet."""
    P = [np.array(p, float) for p in pts]
    o = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, w = a - b, c - b
        k = min(r, np.linalg.norm(u) * 0.48, np.linalg.norm(w) * 0.48)
        s, e = b + u / np.linalg.norm(u) * k, b + w / np.linalg.norm(w) * k
        o += [(1 - t) ** 2 * s + 2 * t * (1 - t) * b + t * t * e for t in np.linspace(0, 1, n)]
    o.append(P[-1])
    d = [o[0]]
    for q in o[1:]:
        L = np.linalg.norm(q - d[-1])
        if L > 1e-6:
            d += [d[-1] + (q - d[-1]) * t for t in np.linspace(0, 1, max(1, int(L / 0.12)) + 1)[1:]]
    return np.array(d)


def lathe(m, mat, c, prof, k=24, tint=0.5, g=0.3, b=0.1):
    """Turned part: prof is (radius, height) pairs above c."""
    t = trimesh.creation.revolve(np.array(prof, float), sections=k)
    V = t.vertices
    uv = np.c_[np.arctan2(V[:, 1], V[:, 0]) * 0.05, V[:, 2]]
    m.tris(mat, V + c, t.faces, uv=uv, col=col(len(V), tint, g, b), nrm=normals(V, t.faces))
