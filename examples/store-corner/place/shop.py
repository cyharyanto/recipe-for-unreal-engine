"""The complete building: rendered masonry shop with a verandah. Every visible part is a separate, buildable piece."""

import json, os, shapely.geometry as sg
from kit.parts import *
from layout import *
import greybox as gb

q = SHOP
F, T = q["deck"], q["t"]
RV = D("reveal_depth")
rng = np.random.default_rng(SEED + 7)
VR = q["xd"] - 0.06
POST = D("verandah_post")
WZ = F + D("verandah_wallplate")
BZ = F + D("verandah_eave")


def stain_front(V, N):
    """Dirt where rain splashes and runs; lichen where the parapet stays damp."""
    x, y, z = V.T
    g = 0.2 + 0.2 * noise(V, 1.1, 81) + 0.14 * noise(V, 0.33, 84)
    base = np.where(x > q["xf"] - 0.05, F, ground(x, y))
    g += np.clip(1 - (z - base) / 0.42, 0, 1) * 0.85 * (0.75 + 0.4 * noise(V, 0.25, 82))
    run = np.clip(noise(np.c_[y * 1.0, x * 1.0], 0.16, 83) * 0.6 + 0.5, 0, 1)
    for n, a, b, c, d in front_openings():
        if n != "door":
            for e in (a - 0.03, b + 0.03):
                g += np.exp(-(((y - e) / 0.05) ** 2)) * np.clip(1 - (c - z) / 1.0, 0, 1) * (z < c - 0.02) * 0.55
            g += ((y > a) & (y < b) & (z < c)) * np.clip(1 - (c - z) / 0.55, 0, 1) * run * 0.4
    top = q["ridge"] + D("shop_parapet_rise") - np.abs(y - q["ym"]) * q["pitch"]
    dt = top - z
    front = N[:, 0] > 0.5
    g += np.clip(1 - dt / 1.2, 0, 1) * run * 0.8 * front
    g += np.clip(1 - np.abs(z - WZ - 0.03) / 0.22, 0, 1) * (z > WZ) * 0.3 * front
    b = np.clip(1.05 - dt / 0.7, 0, 1) * (0.65 + 0.4 * run) * (N[:, 0] > -0.5) + np.clip(1 - (z - ground(x, y)) / 0.25, 0, 1) * 0.5
    return g, b


def stain_side(V, N):
    x, y, z = V.T
    h = z - ground(x, y)
    r = np.clip(noise(np.c_[x, y], 0.22, 85) * 0.6 + 0.5, 0, 1)
    g = (
        0.2
        + 0.2 * noise(V, 1.3, 86)
        + 0.14 * noise(V, 0.35, 88)
        + np.clip(1 - h / 0.5, 0, 1) * 0.6 * (0.7 + 0.4 * noise(V, 0.3, 87))
        + np.clip(1 - (q["eave"] - z) / 0.8, 0, 1) * r * 0.45
    )
    return g, np.clip(1 - h / 0.35, 0, 1) * 0.75


def extr(poly, axis, a, b, holes=()):
    t = Mesh("t")
    t.slab("s", poly, axis, a, b, holes)
    p, n, u, c, f = t.parts["s"][0]
    T_ = trimesh.Trimesh(p, f, process=False)
    T_.merge_vertices(merge_norm=True, merge_tex=True)
    return T_


def openrect(a, b, c, d):
    return rect(a, b, c, d)


def corr(m, mat, o, across, down, wid, length, pitch=0.0762, amp=0.0088, seed=0, nd=10, sag=0.0):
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
        nb = nd + 1
        i, j = np.meshgrid(range(na - 1), range(nd), indexing="ij")
        p = (i * nb + j).ravel()
        f = np.r_[np.c_[p, p + nb, p + nb + 1], np.c_[p, p + nb + 1, p + 1]]
        X = P.reshape(-1, 3)
        N = normals(X, f)
        if (N @ up).mean() < 0:
            f = f[:, ::-1]
            N = -N
        tn = r.uniform(0.25, 0.75)
        val = np.clip(-np.cos(2 * np.pi * A / pitch), 0, 1).ravel()
        bb = (B / length).ravel()
        g = np.clip(0.2 + 0.35 * val + 0.25 * noise(X, 0.5, 91), 0, 1)
        rust = np.clip(
            0.28
            + 0.3 * noise(X * [1, 1, 1], 0.55, 92)
            + 0.28 * val
            + 0.3 * np.exp(-(((1 - bb) / 0.06) ** 2))
            + 0.22 * np.exp(-((bb / 0.05) ** 2)),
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


def window(m, fr, a, b, c, d, curtain=0.0):
    """Six-over-six box sash. fr maps (across, out, up) to the world, with out = 0 on the wall face."""
    W, H = b - a, d - c
    w = lambda p: fr(np.asarray(p, float))
    o = -RV
    bar = D("glazing_bar")
    P = "PaintRed"
    mid = (c + d) / 2
    k = dict(seg=0.3, rough=0.0007, bev=0.003, dirt=0.3)

    def bm(p, r, wd, dp, up, **kw):
        beam(m, kw.pop("mat", P), w(p), w(r), wd, dp, up=fr(np.array(up, float), True), **{**k, **kw})

    for x in (a + 0.03, b - 0.03):
        bm((x, o + 0.02, c), (x, o + 0.02, d), 0.11, 0.06, (1, 0, 0))
    bm((a, o + 0.02, d - 0.03), (b, o + 0.02, d - 0.03), 0.11, 0.06, (0, 0, 1))
    bm(
        (a - 0.06, -0.045, c - 0.035),
        (b + 0.06, -0.045, c - 0.035),
        0.15 + 0.06,
        0.07,
        (0, 0, 1),
        mat="Sill",
        rough=0.002,
        bev=0.008,
        moss=0.3,
    )
    for lo, hi, y in ((c + 0.02, mid + 0.02, o - 0.045), (mid - 0.02, d - 0.06, o - 0.005)):
        s = 0.046
        x0, x1 = a + 0.06, b - 0.06
        for x in (x0 + s / 2, x1 - s / 2):
            bm((x, y, lo), (x, y, hi), 0.038, s, (1, 0, 0))
        for z, hh in ((lo + (0.075 if lo < c + 0.1 else 0.036) / 2, 0.075 if lo < c + 0.1 else 0.036), (hi - s / 2, s)):
            bm((x0, y, z), (x1, y, z), 0.038, hh, (0, 0, 1))
        xs = np.linspace(x0 + s, x1 - s, 4)
        zs = np.linspace(lo + (0.075 if lo < c + 0.1 else 0.036), hi - s, 3)
        for x in xs[1:-1]:
            bm((x, y, zs[0]), (x, y, zs[-1]), 0.03, bar, (1, 0, 0), bev=0.006)
        bm((x0 + s, y, zs[1]), (x1 - s, y, zs[1]), 0.03, bar, (0, 0, 1), bev=0.006)
        for i in range(3):
            for j in range(2):  # each pane sits at its own slight angle, so reflections break from pane to pane
                n = 7
                U, Z = np.meshgrid(np.linspace(xs[i], xs[i + 1], n), np.linspace(zs[j], zs[j + 1], n), indexing="ij")
                tl = rng.normal(0, 0.0045, 2)
                Y = y + (U - U.mean()) * tl[0] + (Z - Z.mean()) * tl[1] + 0.0005 * noise(np.stack([U, Z], -1), 0.16, 95 + i * 2 + j)
                V = fr(np.stack([U, Y, Z], -1).reshape(-1, 3))
                p = np.array([(r_ * n + s_) for r_ in range(n - 1) for s_ in range(n - 1)])
                f = np.r_[np.c_[p, p + n, p + n + 1], np.c_[p, p + n + 1, p + 1]]
                N = normals(V, f)
                out = fr(np.array([0, 1.0, 0]), True)
                if (N @ out).mean() < 0:
                    f = f[:, ::-1]
                    N = -N
                rel = (Z.ravel() - c) / H
                cur = curtain * (rel < 0.52) * (np.abs((U.ravel() - (a + b) / 2) / W) > 0.03)
                m.tris(
                    "Glass",
                    V,
                    f,
                    uv=np.c_[U.ravel(), Z.ravel()],
                    col=col(len(V), rng.uniform(0.3, 0.7), cur, 0.4),
                    nrm=N,
                )


def fr_front(p, vec=False):
    p = np.atleast_2d(p)
    r = np.c_[p[:, 1] + (0 if vec else q["xf"]), p[:, 0], p[:, 2]]
    return r if len(r) > 1 else r[0]


def fr_side(p, vec=False):
    p = np.atleast_2d(p)
    r = np.c_[p[:, 0], p[:, 1] + (0 if vec else q["y1"]), p[:, 2]]
    return r if len(r) > 1 else r[0]


def walls(m):
    pr = D("shop_parapet_rise")
    lo = -0.6
    y0, y1, ym = q["y0"], q["y1"], q["ym"]
    cop = lambda y: q["ridge"] + pr - abs(y - ym) * q["pitch"]
    H = [openrect(a, b, c, d) for _, a, b, c, d in front_openings()]
    skin(
        m,
        "Render",
        extr([(y0, lo), (y1, lo), (y1, cop(y1)), (ym, cop(ym)), (y0, cop(y0))], "x", q["xf"] - T, q["xf"], H),
        0.075,
        0.0045,
        stain_front,
        1,
    )
    side = [openrect(a, b, c, d) for _, a, b, c, d in side_openings()]
    skin(m, "Render", extr(rect(q["xb"], q["xf"] - T, lo, q["eave"]), "y", y1 - T, y1, side), 0.09, 0.005, stain_side, 1)
    skin(m, "Render", extr(rect(q["xb"], q["xf"] - T, lo, q["eave"]), "y", y0, y0 + T), 0.16, 0.005, stain_side, 1)
    skin(
        m,
        "Render",
        extr(
            [(y0 + T, lo), (y1 - T, lo), (y1 - T, q["eave"]), (ym, q["ridge"] - 0.05), (y0 + T, q["eave"])],
            "x",
            q["xb"],
            q["xb"] + T,
        ),
        0.25,
        0.004,
        stain_side,
        1,
    )
    # raised quoins, long and short, turning the street corner
    for ys, sgn in ((y1, 1), (y0, -1)):
        z = F - 0.02
        i = 0
        while z + 0.3 < cop(y1) - 0.04:
            a, b = (0.44, 0.27) if i % 2 else (0.27, 0.44)
            block(
                m,
                "Render",
                (q["xf"] - 0.02, q["xf"] + 0.016),
                (ys + sgn * 0.016, ys - sgn * a),
                (z + 0.006, z + 0.294),
                0.1,
                0.0015,
                paint=stain_front,
                seed=i,
                tint=rng.uniform(0.4, 0.6),
            )
            block(
                m,
                "Render",
                (q["xf"] + 0.016, q["xf"] - b),
                (ys + sgn * 0.016, ys - sgn * 0.02),
                (z + 0.006, z + 0.294),
                0.1,
                0.0015,
                paint=stain_front,
                seed=i,
                tint=rng.uniform(0.4, 0.6),
            )
            z += 0.3
            i += 1
    for s in (1, -1):  # parapet coping in lengths, following the rake
        L = (y1 - y0) / 2 / math.cos(math.atan(q["pitch"])) + 0.05
        n = 6
        e = np.array([0, s * 1.0, -q["pitch"]])
        e /= np.linalg.norm(e)
        o = np.array([q["xf"] - T / 2, ym, cop(ym) + 0.03])
        for i in range(n):
            beam(
                m,
                "Coping",
                o + e * (L * i / n + 0.003),
                o + e * (L * (i + 1) / n - 0.003),
                T + 0.11,
                0.075,
                i,
                rough=0.003,
                bev=0.012,
                up=(0, s * q["pitch"], 1),
                dirt=0.55,
                moss=0.85,
                seg=0.08,
            )
    beam(
        m,
        "Coping",
        (q["xf"] - T - 0.06, ym, cop(ym) + 0.1),
        (q["xf"] + 0.06, ym, cop(ym) + 0.1),
        0.3,
        0.13,
        77,
        rough=0.003,
        bev=0.02,
        dirt=0.6,
        moss=0.8,
    )
    x0, x1, a, b = q["xb"] + 0.9, q["xb"] + 1.45, ym - 1.6, ym - 0.75
    tz = q["ridge"] + 0.8
    block(
        m,
        "Render",
        (x0, x1),
        (a, b),
        (q["eave"], tz),
        0.12,
        0.006,
        paint=lambda V, N: (0.3 + np.clip(1 - (tz - V[:, 2]) / 0.8, 0, 1) * 0.5, np.clip(0.8 - (tz - V[:, 2]), 0, 1)),
    )
    for h, o in ((0.0, 0.05), (0.08, 0.09), (0.16, 0.04)):
        block(
            m,
            "Render",
            (x0 - o, x1 + o),
            (a - o, b + o),
            (tz + h, tz + h + 0.08),
            0.15,
            0.003,
            paint=lambda V, N: (np.full(len(V), 0.7), np.full(len(V), 0.6)),
        )
    for y in (a + 0.22, b - 0.22):
        t = np.linspace(0, 1, 6)
        tube(m, "Terracotta", np.c_[np.full(6, (x0 + x1) / 2), np.full(6, y), tz + 0.2 + t * 0.42], 0.1, 18, g=0.5, b=0.3)


def doors(m):
    n, a, b, c, d = front_openings()[0]
    o = q["xf"] - RV
    P = "PaintRed"
    dh = c + D("door_height")
    k = dict(rough=0.0008, bev=0.003, dirt=0.3, seg=0.3)
    block(
        m,
        "Sill",
        (q["xf"] - T, q["xf"] + 0.05),
        (a - 0.02, b + 0.02),
        (c - 0.1, c + 0.025),
        0.1,
        0.003,
        paint=lambda V, N: (0.4 + 0 * V[:, 0], 0.1 + 0 * V[:, 0]),
    )
    for y in (a + 0.035, b - 0.035):
        beam(m, P, (o, y, c + 0.02), (o, y, d), 0.1, 0.07, up=(0, 1, 0), **k)
    for z in (d - 0.035, dh + 0.03):
        beam(m, P, (o, a, z), (o, b, z), 0.1, 0.07, **k)
    win = [(a + 0.07, b - 0.07, dh + 0.065, d - 0.07)]
    for y0, y1, z0, z1 in win:
        V = np.array([(o - 0.01, y0, z0), (o - 0.01, y1, z0), (o - 0.012, y1, z1), (o - 0.012, y0, z1)])
        m.tris("Glass", V, [(0, 1, 2), (0, 2, 3)], uv=V[:, 1:], col=col(4, 0.5, 0, 0.4))
        beam(m, P, (o, (y0 + y1) / 2, z0), (o, (y0 + y1) / 2, z1), 0.03, 0.022, up=(0, 1, 0), **k)
    # the door stands ajar, hinged on the west jamb and swinging inwards
    ang = math.radians(27)
    w0 = b - a - 0.15
    h0 = dh - c - 0.03
    R_ = np.array([[math.cos(ang), -math.sin(ang), 0], [math.sin(ang), math.cos(ang), 0], [0, 0, 1]])
    hinge = np.array([o - 0.02, a + 0.075, c + 0.035])

    def dp(u, t, z):
        return hinge + np.array([-math.sin(ang) * u + math.cos(ang) * t, math.cos(ang) * u + math.sin(ang) * t, z])

    upv = dp(1, 0, 0) - dp(0, 0, 0)
    for u in (0.055, w0 / 2, w0 - 0.055):
        beam(m, P, dp(u, 0, 0), dp(u, 0, h0), 0.044, 0.11, up=upv, **k)
    for z, hh in ((0.12, 0.24), (0.98, 0.18), (h0 - 0.06, 0.12)):
        beam(m, P, dp(0.02, 0, z), dp(w0 - 0.02, 0, z), 0.043, hh, **k)
    for u0, u1 in ((0.1, w0 / 2 - 0.05), (w0 / 2 + 0.05, w0 - 0.1)):
        for z0, z1 in ((0.22, 0.92), (1.05, h0 - 0.1)):
            beam(m, P, dp((u0 + u1) / 2, 0, z0), dp((u0 + u1) / 2, 0, z1), 0.014, u1 - u0 + 0.03, up=upv, **k)
    for u, t, r in ((w0 - 0.06, 0.045, 0.028), (w0 - 0.06, 0.026, 0.034)):
        s = trimesh.creation.icosphere(3, r)
        s.apply_scale([1, 1, 1] if r < 0.03 else [0.4, 1, 1])
        s.apply_translation(dp(u, t, 1.0))
        m.tris("Brass", s.vertices, s.faces, nrm=s.vertex_normals)
    # what you glimpse behind it: a bare dark passage
    x0, x1, y0, y1 = q["xf"] - T - 1.9, q["xf"] - T + 0.02, a - 0.5, b + 0.5
    z1 = d + 0.1
    for bx in (
        ((x0 - 0.05, x0), (y0, y1), (c, z1)),
        ((x0, x1), (y0 - 0.05, y0), (c, z1)),
        ((x0, x1), (y1, y1 + 0.05), (c, z1)),
        ((x0, x1), (y0, y1), (z1, z1 + 0.05)),
    ):
        m.box("Inside", *bx)
    for i, y in enumerate(np.arange(y0, y1, 0.14)):
        beam(m, "Deck", (x0, y + 0.07, c - 0.005), (x1, y + 0.07, c - 0.005), 0.137, 0.03, i, dirt=0.6)
    n, a, b, c, d = front_openings()[3]
    o = q["xf"] - RV + 0.04
    nb = 6
    bw = (b - a - 0.12) / nb  # loft door: ledged boards, strap hinges
    for y in (a + 0.03, b - 0.03):
        beam(m, P, (o, y, c), (o, y, d), 0.1, 0.06, up=(0, 1, 0), **k)
    beam(m, P, (o, a, d - 0.03), (o, b, d - 0.03), 0.1, 0.06, **k)
    for i in range(nb):
        beam(
            m,
            P,
            (o - 0.01, a + 0.06 + bw * (i + 0.5), c + 0.02),
            (o - 0.01, a + 0.06 + bw * (i + 0.5), d - 0.06),
            0.03,
            bw - 0.005,
            200 + i,
            up=(0, 1, 0),
            rough=0.0015,
            dirt=0.35,
        )
    for z in (c + 0.3, d - 0.38):
        beam(m, "BlackIron", (o + 0.01, a + 0.07, z), (o + 0.01, b - 0.25, z), 0.008, 0.04, bev=0.002)
    beam(
        m,
        "Sill",
        (q["xf"] + 0.02 - 0.12, a - 0.06, c - 0.04),
        (q["xf"] + 0.02 - 0.12, b + 0.06, c - 0.04),
        0.32,
        0.08,
        rough=0.002,
        bev=0.008,
        dirt=0.5,
        moss=0.5,
    )
    zt = d + 0.3
    beam(
        m,
        "GreyWood",
        (q["xf"] - 0.3, q["ym"], zt),
        (q["xf"] + 0.72, q["ym"], zt),
        0.13,
        0.16,
        5,
        rough=0.003,
        bev=0.008,
        dirt=0.3,
        moss=0.3,
        ends=0.01,
    )
    x = q["xf"] + 0.6
    tube(m, "BlackIron", [(x, q["ym"], zt - 0.08), (x, q["ym"], zt - 0.16)], 0.009, 8)
    a_ = np.linspace(-1.2, 3.6, 18)
    tube(m, "BlackIron", np.c_[x + 0.045 * np.cos(a_), np.full(18, q["ym"]), zt - 0.21 + 0.045 * np.sin(a_)], 0.009, 8)


def verandah(m):
    y0, y1 = q["y0"], q["y1"]
    n = int(round((y1 - y0) / 0.142))
    w = (y1 - y0) / n
    P = "PaintRed"
    C = "PaintCream"
    for i in range(n):
        y = y0 + w * (i + 0.5)
        with m.piece("verandah deck"):
            beam(
                m,
                "Deck",
                (q["xf"] + 0.005, y, F - 0.016 + rng.normal(0, 0.0016)),
                (q["xd"] + 0.03 + rng.normal(0, 0.004), y, F - 0.016 + rng.normal(0, 0.002)),
                w - rng.uniform(0.004, 0.009),
                0.032,
                i,
                rough=0.0016,
                bev=0.004,
                dirt=0.35,
                polish=0.5 if abs(y - q["ym"]) < 0.7 else 0.15,
                moss=0.12,
            )
    for x in (q["xf"] + 0.1, (q["xf"] + q["xd"]) / 2, q["xd"] - 0.06):
        beam(m, "GreyWood", (x, y0, F - 0.09), (x, y1, F - 0.09), 0.07, 0.115, 3, dirt=0.5, moss=0.25)
    for y in np.linspace(y0 + 0.08, y1 - 0.08, 6):
        g = float(surface(q["xd"] - 0.06, y))
        s = Mesh("x")
        if F - 0.15 - g > 0.03:
            block(
                m,
                "ChannelStone",
                (q["xd"] - 0.16, q["xd"] + 0.01),
                (y - 0.1, y + 0.1),
                (g - 0.15, F - 0.147),
                0.08,
                0.006,
                paint=lambda V, N: (0.5 + 0 * V[:, 0], 0.5 + 0 * V[:, 0]),
            )
    nb = int((y1 - y0) / 0.15)  # vertical slatted skirt, open to the dark below
    for i in range(nb):
        y = y0 + (i + 0.5) * (y1 - y0) / nb
        g = float(surface(q["xd"] - 0.09, y)) + 0.025
        if F - 0.15 - g > 0.06 and abs(y - q["ym"]) > 0.8:
            beam(
                m,
                "GreyWood",
                (q["xd"] - 0.012, y, g + rng.uniform(0, 0.02)),
                (q["xd"] - 0.012, y, F - 0.04),
                0.016,
                0.118,
                300 + i,
                up=(0, 1, 0),
                rough=0.002,
                dirt=0.6,
                moss=0.35,
            )
    m.box("Dark", (q["xf"] + 0.01, q["xd"] - 0.2), (y0 + 0.03, y1 - 0.03), (-0.6, F - 0.16))
    ys = np.linspace(y0 + POST / 2 + 0.03, y1 - POST / 2 - 0.03, 5)
    ys = np.delete(ys, 2)
    x = VR - POST / 2
    top = BZ
    for i, y in enumerate(ys):
        lean = rng.normal(0, 0.004, 2)
        with m.piece(f"verandah post {i}"):
            beam(
                m,
                C,
                (x, y, F),
                (x + lean[0], y + lean[1], top),
                POST,
                POST,
                i,
                rough=0.0009,
                bev=0.005,
                chamfer=(0.42, 0.5, 0.024),
                up=(1, 0, 0),
                dirt=0.38,
                seg=0.06,
            )
        block(
            m,
            C,
            (x - POST / 2 - 0.02, x + POST / 2 + 0.02),
            (y - POST / 2 - 0.02, y + POST / 2 + 0.02),
            (F, F + 0.16),
            0.06,
            0.0008,
            paint=lambda V, N: (np.clip(0.9 - (V[:, 2] - F) * 3, 0, 1), 0 * V[:, 0]),
        )
        block(
            m,
            C,
            (x - POST / 2 - 0.016, x + POST / 2 + 0.016),
            (y - POST / 2 - 0.016, y + POST / 2 + 0.016),
            (top - 0.075, top - 0.04),
            0.06,
        )
    bx = x
    with m.piece("verandah beam"):
        beam(
            m,
            P,
            (bx, y0 - 0.02, BZ + 0.085),
            (bx, y1 + 0.02, BZ + 0.085),
            0.09,
            0.17,
            9,
            rough=0.0009,
            dirt=0.35,
            seg=0.3,
        )
    rake = np.array([D("verandah_depth") + 0.16, 0, -(WZ - BZ - 0.17)])
    Lr = np.linalg.norm(rake)
    dn = rake / Lr
    upn = np.array([-dn[2], 0, dn[0]])
    for y in np.linspace(y0 + 0.04, y1 - 0.04, 12):
        a = np.array([q["xf"] + 0.01, y, WZ - 0.06])
        with m.piece("verandah rafters"):
            beam(m, C, a, a + dn * (Lr - 0.02), 0.045, 0.095, 20, up=upn, dirt=0.3, seg=0.4)
    for t in np.linspace(0.05, 0.97, 5):
        a = np.array([q["xf"], 0, WZ - 0.06]) + dn * Lr * t + upn * 0.06
        beam(m, C, (a[0], y0 - 0.06, a[2]), (a[0], y1 + 0.06, a[2]), 0.07, 0.03, 21, up=upn, dirt=0.3, seg=0.5)
    beam(m, C, (q["xf"] + 0.025, y0, WZ - 0.06), (q["xf"] + 0.025, y1, WZ - 0.06), 0.05, 0.12, 22, dirt=0.3)
    o = np.array([q["xf"] + 0.005, y0 - 0.1, WZ - 0.06]) + upn * 0.086
    corr(m, "Iron", o, (0, 1, 0), dn, y1 - y0 + 0.2, Lr + 0.06, seed=3, sag=-0.006)
    beam(
        m,
        "Iron",
        (q["xf"] + 0.03, y0 - 0.1, WZ + 0.06),
        (q["xf"] + 0.03, y1 + 0.1, WZ + 0.06),
        0.012,
        0.13,
        dirt=0.5,
        moss=0.4,
        up=(-0.4, 0, 1),
    )
    for y, s in ((y0 - 0.085, -1), (y1 + 0.085, 1)):
        a = np.array([q["xf"], y, WZ - 0.02])
        beam(m, P, a, a + dn * (Lr + 0.02), 0.024, 0.17, 23, up=upn, dirt=0.35)
    ex = q["xf"] + dn[0] * Lr + 0.06
    ez = WZ + dn[2] * Lr - 0.02
    with m.piece("verandah gutter"):
        gutter(m, (ex, y0 - 0.12, ez), (ex, y1 + 0.12, ez))
    yy = y1 + 0.02
    dx = bx + POST / 2 + 0.045
    g0 = float(surface(dx, yy))
    with m.piece("verandah downpipe"):
        downpipe(
            m,
            [
                (ex, yy, ez - 0.03),
                (ex, yy, ez - 0.15),
                (dx, yy, ez - 0.36),
                (dx, yy, g0 + 0.17),
                (dx + 0.09, yy, g0 + 0.09),
            ],
            ez - 0.058,
        )
    for z in (F + 0.5, F + 1.7):
        with m.piece("verandah downpipe straps"):
            beam(m, "PaintRed", (dx - 0.006, yy - 0.09, z), (dx - 0.006, yy + 0.05, z), 0.1, 0.025, dirt=0.4)
    for z in (F + 0.5, F + 0.95):
        beam(m, C, (q["xf"], y0 + 0.05, z - 0.035), (x, y0 + 0.05, z - 0.035), 0.05, 0.07, 31, dirt=0.35)
    for xx in np.arange(q["xf"] + 0.12, x - 0.06, 0.115):
        beam(
            m,
            C,
            (xx, y0 + 0.05, F + 0.02),
            (xx, y0 + 0.05, F + 0.92),
            0.022,
            0.045,
            32,
            up=(1, 0, 0),
            dirt=0.35,
            seg=0.4,
        )
    for i, (x0, x1, h) in enumerate(gb.steps()):
        pass
    for x0, x1, h in gb.steps():
        with m.piece("door steps"):
            block(
                m,
                "ChannelStone",
                (x0 - 0.03, x1),
                (q["ym"] - 0.78, q["ym"] + 0.78),
                (float(surface(x1, q["ym"])) - 0.2, h),
                0.05,
                0.009,
                paint=lambda V, N: (0.3 + 0.2 * noise(V, 0.3, 5), 0.25 + 0.2 * noise(V, 0.2, 6)),
                seed=4,
            )
    sb = (y0 + 1.35, y1 - 1.35)
    zc = BZ + 0.46
    with m.piece("sign"):
        block(
            m, "Sign", (VR + 0.015, VR + 0.042), sb, (zc - 0.2, zc + 0.2), 0.2, 0.0015
        )  # the board stands on the beam, in front of the gutter line
    with m.piece("sign brackets"):  # battens up the back of the board, bolted to the face of the beam
        for y in np.linspace(sb[0] + 0.35, sb[1] - 0.35, 3):
            beam(m, "GreyWood", (VR + 0.0015, y, BZ + 0.04), (VR + 0.0015, y, zc + 0.12), 0.05, 0.03, 45, up=(1, 0, 0), dirt=0.4)
    V = m.parts.pop("Sign")
    m.parts["Sign"] = [(p, n, np.c_[(sb[1] - p[:, 1]) / (sb[1] - sb[0]), (zc + 0.2 - p[:, 2]) / 0.4], c, f) for p, n, u, c, f in V]


def gutter(m, a, b, r=0.058, mat="PaintRed"):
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
    i, j = np.meshgrid(range(n - 1), range(k), indexing="ij")
    p, w = (i * k + j).ravel(), (i * k + (j + 1) % k).ravel()
    f = np.r_[np.c_[p, w, w + k], np.c_[p, w + k, p + k]]
    N = normals(V, f)
    mid = np.tile(np.r_[np.ones(12), -np.ones(12)], n)
    rad = V - np.repeat(a + t[:, None] * d, k, 0)
    if ((N * rad).sum(1) * mid).mean() < 0:
        f = f[:, ::-1]
        N = -N
    m.tris(mat, V, f, uv=np.c_[np.repeat(t, k), np.tile(np.arange(k) * 0.02, n)], col=col(len(V), 0.5, 0.4, 0.1), nrm=N)


def roof(m):
    ov = 0.3
    y0, y1, ym = q["y0"], q["y1"], q["ym"]
    xa, xb = q["xb"] - 0.22, q["xf"] - T + 0.03
    th = math.atan(q["pitch"])
    L = ((y1 - y0) / 2 + ov) / math.cos(th)
    for s, yo in ((1, y1), (-1, y0)):
        dn = np.array([0, s * math.cos(th), -math.sin(th)])
        up = np.array([0, s * math.sin(th), math.cos(th)])
        corr(m, "Iron", np.array([xa, ym, q["ridge"]]) + up * 0.03, (1, 0, 0), dn, xb - xa, L, seed=11 + s, nd=14)
        e = np.array([0, yo + s * ov, q["eave"] - ov * q["pitch"]])
        with m.piece(f"eaves gutter {s:+d}"):
            gutter(m, (xa, e[1] + s * 0.045, e[2] - 0.005), (xb + T + 0.02, e[1] + s * 0.045, e[2] - 0.005))
        with m.piece(f"eaves fascia {s:+d}"):
            beam(
                m,
                "PaintRed",
                (xa, e[1] - s * 0.02, e[2] - 0.07),
                (xb, e[1] - s * 0.02, e[2] - 0.07),
                0.025,
                0.16,
                40,
                dirt=0.35,
                seg=0.4,
            )
        so = q["eave"] - ov * q["pitch"] - 0.03
        m.box(
            "PaintCream",
            (xa, xb),
            sorted((yo - s * 0.01, e[1] - s * 0.02)),
            (so - 0.1, so - 0.085),
            col=col(8, 0.5, 0.45),
        )
        a = np.array([xb + 0.035, ym, q["ridge"]]) + up * 0.05
        beam(m, "Lead", a, a + dn * L, 0.09, 0.01, 41, up=up, dirt=0.4)
        yy = e[1] + s * 0.045
        w = yo + s * 0.05
        if s > 0:
            gx = q["xb"] + 0.35
            gz = float(ground(gx, w))
            with m.piece("eaves downpipe"):
                downpipe(
                    m,
                    [(gx, yy, e[2] - 0.03), (gx, yy, e[2] - 0.14), (gx, w, e[2] - 0.36), (gx, w, gz + 0.1)],
                    e[2] - 0.063,
                )
    t = np.linspace(xa, xb, 20)
    an = np.linspace(-1, 1, 9)
    for s in (1, -1):
        dn = np.array([0, s * math.cos(th), -math.sin(th)])
        up = np.array([0, s * math.sin(th), math.cos(th)])
        a = np.array([0, ym, q["ridge"]]) + up * 0.046 + dn * 0.085
        beam(m, "Iron", a + [xa, 0, 0], a + [xb, 0, 0], 0.17, 0.006, 42, up=up, dirt=0.4, moss=0.35)
    tube(m, "Iron", np.c_[t, np.full(20, ym), np.full(20, q["ridge"] + 0.062)], 0.024, 10, g=0.4, b=0.4)


def lamp(m, gl):
    """Oil lantern hung from a scrolled wall bracket, facing the upper street. Panes go in their own see-through mesh."""
    x, z, y, I = -4.9, F + 2.35, q["y1"], "BlackIron"
    o = lambda dx, dy, dz: np.array([x + dx, y + dy, z + dz])
    reach = 0.24
    beam(m, I, o(0, 0.006, -0.2), o(0, 0.006, 0.24), 0.045, 0.012, up=(0, 1, 0), bev=0.003)
    for dz in (-0.16, 0.2):
        lathe(m, I, o(0, 0.012, dz), [(0, -0.009), (0.009, -0.007), (0.009, 0.007), (0, 0.009)], 12)  # bolt heads
    tube(m, I, [o(0, t, 0.17) for t in np.linspace(0.006, reach + 0.05, 9)], 0.0095, 12)
    lathe(
        m,
        I,
        o(0, reach + 0.055, 0.17),
        [(0.016 * math.sin(p), -0.016 * math.cos(p)) for p in np.linspace(0, math.pi, 12)],
        16,
        b=0.6,
    )  # ball end of the arm
    a = np.linspace(0, 1, 26)
    tube(m, I, [o(0, 0.012 + (reach - 0.03) * t, -0.13 + 0.29 * t**2.2) for t in a], 0.0075, 12)
    v = np.linspace(0, 2.4 * math.pi, 34)
    r = 0.034 * (1 - v / v[-1] * 0.72)
    tube(m, I, [o(0, 0.047 + rr * math.cos(p + 2.2), 0.115 + rr * math.sin(p + 2.2)) for p, rr in zip(v, r)], 0.0045, 9)
    v = np.linspace(0, 2 * math.pi, 22)
    tube(m, I, [o(0.017 * math.cos(p), reach, 0.148 + 0.017 * math.sin(p)) for p in v], 0.0035, 8)
    c = o(0, reach, -0.045)
    e = lambda r, h: np.array([c + [r * sx, r * sy, h] for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))])
    lo, hi, ev, vt = e(0.066, -0.27), e(0.1, -0.02), e(0.122, -0.012), e(0.04, 0.072)
    k = dict(bev=0.0025, rough=0.0006, seg=0.05)
    for i in range(4):
        j = (i + 1) % 4
        out = (lo[i] + lo[j]) / 2 - (c + [0, 0, -0.27])
        out /= np.linalg.norm(out)
        beam(m, I, lo[i], hi[i], 0.012, 0.012, up=out, **k)
        beam(m, I, lo[i], lo[j], 0.016, 0.02, **k)
        beam(m, I, hi[i], hi[j], 0.014, 0.018, **k)
        beam(m, I, ev[i], ev[j], 0.008, 0.012, **k)
        A, B = lo[i] * 0.36 + hi[i] * 0.64, lo[j] * 0.36 + hi[j] * 0.64
        beam(m, I, A, B, 0.006, 0.007, up=out, **k)
        beam(m, I, (A + B) / 2, (hi[i] + hi[j]) / 2, 0.006, 0.007, up=out, **k)  # glazing bars
        roofq = np.array([ev[i], ev[j], vt[j], vt[i]])
        m.tris(I, roofq, [(0, 1, 2), (0, 2, 3)], col=col(4, 0.5, 0.45, 0.75))
        m.tris(I, roofq - [0, 0, 0.003], [(0, 2, 1), (0, 3, 2)], col=col(4, 0.4, 0.5, 0.1))
        beam(m, I, ev[i], vt[i], 0.008, 0.008, **k)  # hipped cap with rolled seams
        s_ = -out * 0.003
        gl.tris(
            "LampGlass",
            np.array([lo[i], lo[j], hi[j], hi[i]]) + s_,
            [(0, 1, 2), (0, 2, 3)],
            uv=[(0, 0), (1, 0), (1, 1), (0, 1)],
            col=col(4, 0.5, 0.3),
        )
    m.box(
        I,
        (c[0] - 0.066, c[0] + 0.066),
        (c[1] - 0.066, c[1] + 0.066),
        (c[2] - 0.282, c[2] - 0.272),
        col=col(8, 0.5, 0.5),
    )
    lathe(
        m,
        I,
        c,
        [
            (0.038, 0.066),
            (0.038, 0.105),
            (0.056, 0.108),
            (0.052, 0.118),
            (0.026, 0.137),
            (0.012, 0.143),
            (0.007, 0.15),
            (0, 0.152),
        ],
        g=0.45,
        b=0.7,
    )  # smoke vent and its rain cap
    v = np.linspace(0, 2 * math.pi, 22)
    tube(m, I, [c + [0, 0.016 * math.cos(p), 0.165 + 0.016 * math.sin(p)] for p in v], 0.0035, 8)
    lathe(
        m,
        "Brass",
        c,
        [
            (0, -0.27),
            (0.036, -0.27),
            (0.041, -0.255),
            (0.041, -0.232),
            (0.03, -0.218),
            (0.014, -0.212),
            (0.014, -0.196),
            (0.021, -0.192),
            (0.021, -0.184),
            (0, -0.184),
        ],
    )  # oil reservoir and burner
    gl.tris(
        "LampGlass",
        *(lambda t: (t.vertices + c, t.faces))(
            trimesh.creation.revolve(
                np.array([(0.018, -0.184), (0.029, -0.155), (0.027, -0.13), (0.016, -0.095), (0.015, -0.05)]),
                sections=20,
            )
        ),
        uv=None,
        col=None,
    )  # chimney


GLASS = Mesh("CN_LampGlass")


def shop():
    m = Mesh("CN_Shop")
    with m.piece("shop walls"):
        walls(m)
    doors(m)
    verandah(m)
    roof(m)
    with m.piece("lantern"), GLASS.piece("lantern glass"):
        lamp(m, GLASS)
    for n, a, b, c, d in front_openings()[1:3]:
        with m.piece(f"window {n}"):
            window(m, fr_front, a, b, c, d, 0.8 if n == "win_w" else 0.0)
    for n, a, b, c, d in side_openings():
        with m.piece(f"window {n}"):
            window(m, fr_side, a, b, c, d, 0.9)
    return m


if __name__ == "__main__":
    i = shop().write()
    g = GLASS.write()
    json.dump([i, g], open(os.path.join(OUT, "manifest_shop.json"), "w"))
    print(i)
