"""Street stones, ground, dry-stone wall and fence."""

import json, shapely, shapely.geometry as sg, shapely.affinity as sa
from kit.parts import *
from layout import *
import greybox as gb

YLO, XLO = -10.5, -15.0  # how far the paving runs beyond the gates


def centre():
    a = np.linspace(0, math.pi / 2, 60)
    return np.r_[[(0, YLO)], np.c_[-R + R * np.cos(a), YB - R + R * np.sin(a)], [(XLO, YB)]]


def ring(P, n):
    L = P.exterior.length
    return np.array([P.exterior.interpolate(L * i / n).coords[0] for i in range(n)])


def pitchers(m, polys, rng, joint, mat="Bluestone", worn=0.0):
    """Turns plan outlines into worn stones that sit in the street surface."""
    n = 28
    O, keep = [], []
    for P in polys:
        r = rng.uniform(0.012, 0.03)
        Q = P.buffer(-joint * rng.uniform(0.35, 0.8) - r, join_style=2).buffer(r, quad_segs=4)
        if Q.geom_type == "MultiPolygon":
            Q = max(Q.geoms, key=lambda g: g.area)
        if Q.is_empty or Q.area < 0.008:
            continue
        O.append(ring(shapely.geometry.polygon.orient(Q), n))
    O = np.array(O)
    s = len(O)
    c = O.mean(1, keepdims=True)
    prof = [
        (1.0, -0.085),
        (1.0, -0.02),
        (0.975, -0.0085),
        (0.93, -0.0032),
        (0.84, -0.0008),
        (0.66, 0.0005),
        (0.42, 0.0012),
        (0.18, 0.0015),
    ]
    k = len(prof)
    V = np.zeros((s, n * k + 1, 3))
    q = np.zeros((s, n * k + 1))
    for i, (f, h) in enumerate(prof):
        V[:, i * n : (i + 1) * n, :2] = c + (O - c) * f
        V[:, i * n : (i + 1) * n, 2] = h
        q[:, i * n : (i + 1) * n] = f
    V[:, -1, :2] = c[:, 0]
    V[:, -1, 2] = 0.0015
    xy = V[..., :2]
    loc = xy - c
    side = q >= 0.999
    V[..., 2] += (
        surface(xy[..., 0], xy[..., 1])
        + rng.normal(0, 0.0055, (s, 1))
        + (loc * rng.normal(0, 0.022, (s, 1, 2))).sum(2)
        - 0.007 * np.exp(-(((np.abs(street(xy[..., 0], xy[..., 1])[1]) - 0.72) / 0.26) ** 2))
        - 0.012 * smooth((noise(xy, 2.6, 57) - 0.55) / 0.5)
    )
    sh = rng.uniform(0, 60, (s, 1, 2))
    rough = rng.uniform(0.0016, 0.0058, (s, 1)) * (1 - worn)
    nz = fbm(xy + sh, 0.075, 41, 3)
    V[..., 2] += np.where(side, 0, nz * rough)
    chip = np.clip(noise(xy + sh, 0.05, 47) - 0.55, 0, 1) * np.clip((q - 0.8) * 6, 0, 1)
    V[..., 2] -= chip * 0.012
    F = []
    for i in range(k - 1):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            F += [(a, b, b + n), (a, b + n, a + n)]
    e = (k - 1) * n
    F += [(e + j, e + (j + 1) % n, n * k) for j in range(n)]
    an = rng.uniform(0, 6.283, s)
    ca, sn = np.cos(an)[:, None], np.sin(an)[:, None]
    uv = np.stack([loc[..., 0] * ca - loc[..., 1] * sn, loc[..., 0] * sn + loc[..., 1] * ca], -1) + rng.uniform(0, 9, (s, 1, 2))
    uv[..., 0] += np.where(side, V[..., 2], 0)
    _, d = street(xy[..., 0], xy[..., 1])
    C = np.zeros((s, n * k + 1, 4))
    C[..., 0] = np.clip(
        rng.normal(0.5, 0.2, (s, 1)) + 0.16 * noise(xy[:, -1], 1.5, 58)[:, None] + np.where(rng.random((s, 1)) < 0.035, 0.45, 0),
        0.0,
        1.0,
    )
    edge = smooth((np.abs(d) - HALF * 0.62) / (HALF * 0.4))
    C[..., 1] = np.clip(np.clip((q - 0.82) * 3.2, 0, 1) * 0.75 + 0.25 * noise(xy, 0.5, 51) + chip * 0.3, 0, 1)
    C[..., 2] = np.clip(edge * 0.45 + 0.35 * noise(xy, 0.7, 53) - 0.12 + np.clip((q - 0.9) * 4, 0, 0.4) * edge, 0, 1)
    C[..., 3] = np.exp(-(((np.abs(d) - 0.72) / 0.28) ** 2)) * 0.8 * (1 - np.clip((q - 0.85) * 6, 0, 1))
    batch(m, mat, V, np.array(F), uv, C)
    return s


def street_mesh():
    m = Mesh("CN_Street", piece="street")
    rng = np.random.default_rng(SEED)
    line = sg.LineString(centre())
    road = line.buffer(HALF, cap_style=2)
    L0, W0, J = D("pitcher_length"), D("pitcher_width"), D("pitcher_joint")
    # Through the bend the courses fan round a point well inside the corner, as pavers lay a curve. A mitre joint looked wrong.
    B = 2.5
    px, py = -R - B, YB - R - B
    big = 40
    legA = sg.box(-big, -big, big, py)
    legB = sg.box(-big, -big, px, big)
    fan = road.difference(legA).difference(legB)

    def lay(region, along):  # courses run across the street; `along` is the direction of travel
        lo, hi = (YLO, YB + EDGE + 0.3) if along == "y" else (XLO, 2.4)
        out = []
        t = lo
        while t < hi:
            w = W0 * rng.uniform(0.8, 1.22)
            a, b = (-2.5, 2.5) if along == "y" else (YB - 2.5, YB + 2.5)
            u = a - rng.uniform(0, L0)
            lean = rng.normal(0, 0.006)
            while u < b:
                l = L0 * rng.choice([rng.uniform(0.55, 0.85), rng.uniform(0.85, 1.4)], p=[0.35, 0.65])
                j = rng.normal(0, 0.011, (4, 2))
                q = np.array([(u, t), (u + l, t), (u + l, t + w), (u, t + w)]) + j
                q[:, 1] += (q[:, 0] - a) * lean
                q = q if along == "y" else q[:, ::-1]
                P = sg.Polygon(q).intersection(region)
                if P.geom_type == "Polygon" and P.area > 0.014:
                    out.append(P)
                u += l
            t += w
        return out

    def lay_fan():
        out = []
        n = int(round((math.pi / 2) / (W0 * 1.03 / 3.6) / 2)) * 2
        cut = np.linspace(0, math.pi / 2, n + 1)
        cut[1:-1] += rng.normal(0, 0.0035, n - 1)

        def course(t0, t1, r0, r1):
            r = r0 - rng.uniform(0, L0)
            while r < r1:
                l = L0 * rng.choice([rng.uniform(0.72, 0.9), rng.uniform(0.9, 1.25)], p=[0.35, 0.65])
                a, b = max(r, r0), min(r + l, r1)
                if r1 - b < 0.11:
                    b = r1
                    l = 9
                if b - a > 0.09:
                    q = np.array(
                        [(px + rr * math.cos(t), py + rr * math.sin(t)) for rr, t in ((a, t0), (b, t0), (b, t1), (a, t1))]
                    ) + rng.normal(0, 0.006, (4, 2))
                    P = sg.Polygon(q).intersection(fan)
                    P = max(P.geoms, key=lambda g: g.area) if P.geom_type == "MultiPolygon" else P
                    if P.geom_type == "Polygon" and P.area > 0.012:
                        out.append(P)
                r += l

        for k in range(0, n, 2):  # every pair of courses becomes three once the fan has opened up
            t0, t1, t2 = cut[k : k + 3]
            rs = rng.uniform(4.55, 5.5)
            course(t0, t1, 2.4, rs)
            course(t1, t2, 2.4, rs)
            c = np.linspace(t0, t2, 4)
            c[1:3] += rng.normal(0, 0.002, 2)
            for u, v in zip(c[:-1], c[1:]):
                course(u, v, rs, 8.4)
        return out

    polys = lay(road.intersection(legA), "y") + lay_fan() + lay(road.intersection(legB).difference(legA), "x")
    a = pitchers(m, polys, rng, J)
    ch = []
    for sgn in (1, -1):
        rr = lambda t, o: line.parallel_offset(o, "right" if sgn < 0 else "left")
        for o0, o1 in ((HALF, HALF + CH * 0.5), (HALF + CH * 0.5, EDGE)):
            s = 0.0
            tot = line.length
            while s < tot - 0.1:
                l = L0 * rng.uniform(0.85, 1.25)
                q = []
                for ss, oo in ((s, o0), (s + l, o0), (s + l, o1), (s, o1)):
                    p = np.array(line.interpolate(min(ss, tot)).coords[0])
                    p2 = np.array(line.interpolate(min(ss + 0.01, tot)).coords[0])
                    p1 = np.array(line.interpolate(max(ss - 0.01, 0)).coords[0])
                    t = p2 - p1
                    t /= np.linalg.norm(t)
                    q.append(p + np.array([t[1], -t[0]]) * sgn * oo)
                P = sg.Polygon(np.array(q) + rng.normal(0, 0.005, (4, 2)))
                if P.is_valid and P.area > 0.014:
                    ch.append(P)
                s += l
    b = pitchers(m, ch, rng, J, "ChannelStone", 0.4)
    print("stones", a, "+", b)
    return m


def fine_ground(x, y):
    """The visible ground with its small bumps. Anything that rests on the ground must use this, or it floats."""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    s, d = street(x, y)
    P = np.stack([x, y], -1)
    a = np.abs(d)
    inn = smooth((EDGE + 0.02 + 0.05 * noise(P, 0.35, 61) - a) / 0.05)
    z = ground(x, y)
    near = smooth((40 - np.hypot(x, y - 6)) / 20)
    paved = (x > XLO) & (y > YLO)
    road = z - 0.015 + 0.0075 * fbm(P, 0.16, 63, 2) + 0.012 * smooth((a - HALF * 0.75) / 0.5) * (0.5 + 0.5 * noise(P, 0.5, 64))
    wild = z + near * (0.022 * fbm(P, 0.55, 65, 3) + 0.035 * smooth((a - EDGE - 0.4) / 1.2) * noise(P, 1.7, 67))
    tr = (~paved) & (a < 2.4) & (x < 0)
    wild = wild - np.where(tr, 0.07 * np.exp(-(((a - 0.78) / 0.2) ** 2)) * (0.7 + 0.4 * noise(P, 1.9, 69)), 0)
    return np.where(paved, road * inn + wild * (1 - inn), wild)


def ground_axes():
    def ax(lo, hi, c0, c1, st):
        far = lambda a, b: np.geomspace(1, b - a + 1, 46)[1:] - 1 + a
        return np.r_[-far(-c0, -lo)[::-1], np.arange(c0, c1 + st / 2, st), far(c1, hi)]

    return ax(-260, 220, -16, 8, 0.07), ax(-160, 300, -11, 18, 0.07)


_gi = []


def drawn_ground(x, y):
    """Height of the ground as drawn. Far away the mesh is coarse, so this differs from fine_ground by up to half a metre."""
    from scipy.interpolate import RegularGridInterpolator as I

    if not _gi:
        X, Y = ground_axes()
        _gi.append(I((X, Y), fine_ground(*np.meshgrid(X, Y, indexing="ij")), bounds_error=False, fill_value=None))
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    return _gi[0](np.stack([x, y], -1))


def ground_mesh():
    m = Mesh("CN_Ground", piece="ground")
    X, Y = ground_axes()
    V, F = gb.grid(m, None, X, Y, fine_ground)
    x, y = V[:, 0], V[:, 1]
    P = V[:, :2]
    _, d = street(x, y)
    a = np.abs(d)
    bare = np.clip(smooth((EDGE + 0.75 - a) / 0.7) + 0.55 * noise(P, 0.8, 71) * smooth((EDGE + 2.2 - a) / 2), 0, 1)
    q = SHOP
    dx = np.maximum(np.maximum(q["xb"] - x, x - q["xf"]), 0)
    dy = np.maximum(np.maximum(q["y0"] - y, y - q["y1"]), 0)
    bare = np.maximum(bare, smooth(1.1 - np.hypot(dx, dy) / 0.7) * 0.8)
    q = NB
    dx = np.maximum(np.maximum(q["xf"] - x, x - q["xb"]), 0)
    dy = np.maximum(np.maximum(q["y0"] - y, y - q["y1"]), 0)
    bare = np.maximum(bare, smooth(1.1 - np.hypot(dx, dy) / 0.6) * 0.8)
    past = (x < XLO) | (y < YLO)
    bare = np.where(
        past,
        np.clip(
            1.1 * np.exp(-(((a - 0.78) / 0.3) ** 2)) + 0.45 * smooth((1.9 - a) / 0.8) + 0.5 * noise(P, 0.7, 72) - 0.1,
            0,
            1,
        ),
        bare,
    )
    dry = np.clip(0.45 + 0.4 * fbm(P, 9, 73, 3), 0, 1)
    c = V[F].mean(1)
    _, dc = street(c[:, 0], c[:, 1])
    jn = (np.abs(dc) < EDGE + 0.03) & (c[:, 0] > XLO) & (c[:, 1] > YLO)
    N = normals(V, F)
    C = col(len(V), dry, bare, np.clip(0.4 + 0.5 * noise(P, 0.6, 77), 0, 1))
    for mat, f in (("Joint", F[jn]), ("Ground", F[~jn])):
        u, inv = np.unique(f, return_inverse=True)
        m.tris(mat, V[u], inv.reshape(-1, 3), uv=V[u][:, [1, 0]], col=C[u], nrm=N[u])
    return m


def walk_mesh():
    """The smooth surface you actually walk on. Never drawn."""
    m = Mesh("CN_Walk")
    V, F = gb.grid(m, None, np.arange(-14, 7, 0.2), np.arange(-9, 17, 0.2), ground)
    m.tris("Street", V, F)
    return m


def frame(b):
    P, h = boundary(b, 0.02)
    t = np.gradient(P, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    return P, h, t, np.c_[-t[:, 1], t[:, 0]]


def wall_mesh():
    m = Mesh("CN_Wall")
    rng = np.random.default_rng(SEED + 1)
    B, T, H = D("wall_base") / 2, D("wall_top") / 2, D("wall_height")
    for b in WORLD["boundary"]:
        if b["kind"] != "dry-stone":
            continue
        P, hh, t, n = frame(b)
        L = b["to"] - b["from"]
        at = lambda s, A: np.stack([np.interp(s, np.linspace(0, L, len(P)), A[:, i]) for i in range(A.shape[1])], -1)
        core = [
            [
                (-B * 0.72, -0.3),
                (B * 0.72, -0.3),
                (B * 0.72 + (T * 0.72 - B * 0.72) * k, max(H * k - 0.16, 0.02)),
                (-B * 0.72 - (T * 0.72 - B * 0.72) * k, max(H * k - 0.16, 0.02)),
            ]
            for k in hh[::10]
        ]
        g = Mesh("x")
        gb.ribbon(g, "Dark", P[::10], core)
        m.parts.setdefault("Dark", []).extend(g.parts["Dark"])
        cen, size, ang = [], [], []
        for sd in (-1, 1):
            z = -0.05
            while z < H - 0.02:
                ch = rng.uniform(0.10, 0.19) * (1.25 - 0.35 * z / H)
                s = -rng.uniform(0, 0.2)
                while s < L:
                    l = ch * rng.uniform(1.15, 2.9)
                    mid = s + l / 2
                    k = np.interp(mid, np.linspace(0, L, len(hh)), hh)
                    if 0 <= mid <= L and z + ch * 0.6 < H * k + 0.03:
                        off = B + (T - B) * (z + ch / 2) / H
                        dp = rng.uniform(0.2, 0.32)
                        q = at(np.array([mid]), np.c_[P, n, t])[0]
                        c = q[:2] + q[2:4] * sd * (off - dp / 2 + rng.normal(0, 0.014))
                        cen.append((*c, float(ground(*q[:2])) + z + ch / 2 + rng.normal(0, 0.008)))
                        size.append((l * 1.07, dp, ch * rng.uniform(1.03, 1.16)))
                        ang.append(math.atan2(q[5], q[4]))
                    s += l
                z += ch * 0.93
        for _ in range(int(L * 34)):  # chock stones wedged in the gaps of both faces
            mid = rng.uniform(0.1, L - 0.1)
            k = np.interp(mid, np.linspace(0, L, len(hh)), hh)
            z = rng.uniform(0.02, 0.95) * H * k
            sd = rng.choice((-1, 1))
            q = at(np.array([mid]), np.c_[P, n, t])[0]
            c = q[:2] + q[2:4] * sd * (B + (T - B) * z / H - rng.uniform(0.035, 0.07))
            sz = rng.uniform(0.035, 0.075)
            cen.append((*c, float(ground(*q[:2])) + z))
            size.append((sz * rng.uniform(1.2, 2.4), sz * 1.4, sz * rng.uniform(0.6, 1)))
            ang.append(math.atan2(q[5], q[4]))
        s = 0.1
        while s < L - 0.1:  # coping: larger stones laid across the top
            l = rng.uniform(0.16, 0.4)
            k = np.interp(s + l / 2, np.linspace(0, L, len(hh)), hh)
            q = at(np.array([s + l / 2]), np.c_[P, n, t])[0]
            hgt = rng.uniform(0.11, 0.2)
            if k > 0.45:
                cen.append((*q[:2], float(ground(*q[:2])) + H * k + hgt * 0.3))
                size.append((l * 1.05, 2 * T * rng.uniform(0.8, 1.12), hgt))
                ang.append(math.atan2(q[5], q[4]))
            s += l
        ends = [e for e in b.get("tumbled", [])]
        for e in ends:  # stones that came down and stayed where they rolled
            for _ in range(26):
                s = rng.gamma(2, 0.28)
                s = s if e == "from" else L - s
                s = float(np.clip(s, -0.5, L + 0.5))
                q = at(np.array([np.clip(s, 0, L)]), np.c_[P, n, t])[0]
                o = rng.normal(0, 0.34)
                sz = rng.uniform(0.09, 0.27)
                c = q[:2] + q[2:4] * o + q[4:6] * (s - np.clip(s, 0, L))
                _, dd = street(*c)
                if abs(dd) < EDGE + 0.12:
                    continue
                cen.append((*c, float(fine_ground(*c)) + sz * 0.16))
                size.append((sz * rng.uniform(1, 1.7), sz * rng.uniform(0.9, 1.3), sz * rng.uniform(0.6, 0.9)))
                ang.append(rng.uniform(0, 6.28))
        cen, size, ang = map(np.array, (cen, size, ang))
        rocks(
            m,
            "FieldStone",
            cen,
            size,
            yaw(ang) @ tiltrot(rng, len(cen), 0.1),
            rng,
            moss=np.clip(rng.normal(0.66, 0.24, len(cen)), 0, 1),
        )
        print(b["id"], len(cen), "stones")
    # loose stones and grit where a broom never reaches
    n = 900
    s = rng.uniform(0, 26, n)
    W = wall_line(0.05)
    i = (s / 26.6 * (len(W) - 1)).astype(int)
    c = W[i] + rng.normal(0, 0.38, (n, 2))
    _, d = street(c[:, 0], c[:, 1])
    c = c[np.abs(d) > EDGE + 0.02]
    sz = np.exp(rng.normal(-3.75, 0.55, len(c)))
    cen = np.c_[c, fine_ground(c[:, 0], c[:, 1]) + sz * 0.1]
    rocks(
        m,
        "FieldStone",
        cen,
        sz[:, None] * rng.uniform(0.6, 1.5, (len(c), 3)),
        yaw(rng.uniform(0, 6.28, len(c))),
        rng,
        sub=1,
        soft=8,
        moss=np.zeros(len(c)),
    )
    return m


def fence_mesh():
    m = Mesh("CN_Fence")
    rng = np.random.default_rng(SEED)
    w, ph, rh, rt = D("fence_post"), D("fence_post_height"), D("fence_rail_height"), D("fence_rail_thickness")
    for b in WORLD["boundary"]:
        if b["kind"] != "post-and-rail":
            continue
        P = fence_posts(b)
        Z = fine_ground(P[:, 0], P[:, 1])
        for i, ((x, y), z) in enumerate(zip(P, Z)):
            j = min(i, len(P) - 2)
            u = P[j + 1] - P[j]
            tl = rng.normal(0, 0.022, 2)
            with m.piece(f"{b['id']} post {i}"):
                beam(
                    m,
                    "GreyWood",
                    (x, y, z - 0.45),
                    (x + tl[0], y + tl[1], z + ph + rng.uniform(-0.09, 0.05)),
                    w * rng.uniform(0.85, 1.1),
                    w * rng.uniform(0.65, 0.85),
                    i,
                    rough=0.007,
                    bev=0.022,
                    up=(*u, 0),
                    seg=0.07,
                    ends=0.007,
                    dirt=0.3,
                    moss=0.35,
                )
        for i in range(len(P) - 1):
            for lv, k in enumerate((0.32, 0.68, 1.04)):
                a = np.r_[P[i], Z[i] + k + rng.normal(0, 0.022)]
                e = np.r_[P[i + 1], Z[i + 1] + k + rng.normal(0, 0.022)]
                u = (e - a) / np.linalg.norm(e - a)
                with m.piece(f"{b['id']} rail {i}.{lv}"):
                    beam(
                        m,
                        "GreyWood",
                        a - u * 0.07,
                        e + u * 0.07,
                        rt * rng.uniform(0.8, 1.15),
                        rh * rng.uniform(0.75, 1.2),
                        100 + i * 3 + lv,
                        rough=0.0055,
                        bev=0.012,
                        wob=0.009,
                        seg=0.07,
                        ends=0.02,
                        dirt=0.25,
                        moss=0.3,
                        taper=rng.uniform(0.86, 1.1),
                    )
    return m


if __name__ == "__main__":
    import sys, os

    G = dict(street=street_mesh, ground=ground_mesh, walk=walk_mesh, wall=wall_mesh, fence=fence_mesh)
    for k in sys.argv[1:] or G:
        i = G[k]().write()
        json.dump([i], open(os.path.join(OUT, f"manifest_{k}.json"), "w"))
        print(i["name"], i["tris"], i["min"], i["max"], i["mats"])
