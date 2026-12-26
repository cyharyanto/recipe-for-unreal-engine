"""The plain neighbour (weatherboard store), the two gates and the picket fence."""

import math

import numpy as np
import trimesh

from kit.mesh import D, Mesh, write_manifest
from kit.parts import SEED, beam, col, tube
from layout import EDGE, GATES, NB, NB_OVERHANG, SHOP, Y0, ground, store_openings
from roofing import corrugated_iron, gutter

rng = np.random.default_rng(SEED + 21)
brackets = np.random.default_rng(SEED + 7)  # how the straps of the gutters are bent
BOARDS = "Weatherboard"


def board_wall(m, p, d, n, L, top, holes):
    """Overlapping boards from p along d, facing n, up to top(distance along), and round the holes (start, end, bottom, top)."""
    f, lap, hb = NB["floor"], 0.148, 0.178
    z = f - 0.32
    i = 0
    while z < top(L / 2) + 0.01:
        cuts = [(h[0], h[1]) for h in holes if h[2] - 0.06 < z + lap and z < h[3] + 0.05]
        e = [0.0]
        for c0, c1 in sorted(cuts):
            e += [c0, c1]
        e.append(L)
        for s0, s1 in zip(e[::2], e[1::2]):
            zc = z + hb / 2
            lo = next((t for t in np.linspace(0, L / 2, 200) if top(t) > zc), None)
            if lo is None:
                continue
            s0, s1 = max(s0, lo), min(s1, L - lo)
            while s1 - s0 > 0.05:
                b = s1 if s1 - s0 < 4.2 else s0 + rng.uniform(2.2, 3.8)
                o = np.array([*(p + d * (s0 + 0.001)), zc + rng.normal(0, 0.002)])
                r = np.array([*(p + d * (b - 0.001)), zc + rng.normal(0, 0.002)])
                beam(
                    m,
                    BOARDS,
                    o + [*(n * 0.012), 0],
                    r + [*(n * 0.012), 0],
                    0.024,
                    hb,
                    i,
                    up=(-n[0] * 0.125, -n[1] * 0.125, 1),
                    moss=np.clip(0.5 - (z - f) * 0.6, 0, 0.6),
                    rough=0.0014,
                    bev=0.003,
                    seg=0.22,
                    dirt=0.3 + 0.4 * np.clip(1 - (z - f) / 0.6, 0, 1),
                )
                s0 = b
                i += 1
        z += lap


def boards(m):
    """All four walls. The two at the ends rise to the ridge."""
    q = NB
    gable = lambda half: lambda t: q["eave"] + q["pitch"] * min(t, 2 * half - t)
    flat = lambda t: q["eave"]
    W, Lx = D("neighbour_length"), D("neighbour_depth")
    A = lambda *v: np.array(v, float)
    board_wall(
        m,
        A(q["xf"], q["y0"]),
        A(0, 1),
        A(-1, 0),
        W,
        flat,
        [(a - q["y0"] - 0.055, b - q["y0"] + 0.055, c, d + 0.05) for a, b, c, d in store_openings()],
    )
    board_wall(m, A(q["xf"], q["y1"]), A(1, 0), A(0, 1), Lx, gable(Lx / 2), [])
    board_wall(m, A(q["xf"], q["y0"]), A(1, 0), A(0, -1), Lx, gable(Lx / 2), [])
    board_wall(m, A(q["xb"], q["y0"]), A(0, 1), A(1, 0), W, flat, [])


def frame(m):
    """The dark inside, corner boards, piers, and the skirt that closes the space under the floor."""
    q, f = NB, NB["floor"]
    e = 0.03
    m.slab(
        "Dark",
        [
            (q["xf"] + e, f - 0.3),
            (q["xb"] - e, f - 0.3),
            (q["xb"] - e, q["eave"]),
            (q["xm"], q["ridge"] - 0.05),
            (q["xf"] + e, q["eave"]),
        ],
        "y",
        q["y0"] + e,
        q["y1"] - e,
    )
    for x, y in (
        (q["xf"] - 0.012, q["y0"] - 0.012),
        (q["xf"] - 0.012, q["y1"] + 0.012),
        (q["xb"] + 0.012, q["y0"] - 0.012),
        (q["xb"] + 0.012, q["y1"] + 0.012),
    ):
        beam(m, "PaintCream", (x, y, f - 0.34), (x, y, q["eave"] + 0.02), 0.075, 0.075, 1, dirt=0.5, moss=0.1)
    for x in (q["xf"] + 0.1, q["xm"], q["xb"] - 0.1):
        for y in np.linspace(q["y0"] + 0.15, q["y1"] - 0.15, 5):
            g = float(ground(x, y))
            beam(
                m,
                "GreyWood",
                (x, y, g - 0.3),
                (x, y, f - 0.28),
                0.17,
                0.17,
                3,
                rough=0.005,
                bev=0.02,
                dirt=0.7,
                moss=0.5,
            )
    nb = int((q["y1"] - q["y0"]) / 0.16)
    for i in range(nb + 1):
        yy = q["y0"] + i * (q["y1"] - q["y0"]) / nb
        g = float(ground(q["xf"], yy))
        if f - 0.3 - g > 0.04:
            foot, head = (q["xf"] - 0.004, yy, g + 0.02), (q["xf"] - 0.004, yy, f - 0.27)
            beam(m, "GreyWood", foot, head, 0.018, 0.13, i, up=(0, 1, 0), rough=0.002, dirt=0.7, moss=0.5)


def openings(m):
    """A boarded door and a shuttered window, each with its frame."""
    q, f = NB, NB["floor"]
    front = store_openings()
    x = q["xf"]
    for a, b, c, d in front:
        for yy in (a - 0.03, b + 0.03):
            beam(
                m,
                "PaintCream",
                (x - 0.03, yy, c - 0.02),
                (x - 0.03, yy, d + 0.06),
                0.1,
                0.035,
                5,
                up=(1, 0, 0),
                dirt=0.45,
            )
        beam(m, BOARDS, (x + 0.002, a - 0.07, d + 0.19), (x + 0.002, b + 0.07, d + 0.19), 0.012, 0.3, 7, dirt=0.35)
        beam(m, "PaintCream", (x - 0.035, a - 0.1, d + 0.06), (x - 0.035, b + 0.1, d + 0.06), 0.05, 0.1, 6, dirt=0.45)
        n = int(round((b - a) / 0.16))
        w = (b - a) / n
        for i in range(n):
            beam(
                m,
                "PaintRed",
                (x - 0.012, a + w * (i + 0.5), c + 0.015),
                (x - 0.012, a + w * (i + 0.5), d),
                0.026,
                w - 0.005,
                50 + i,
                up=(0, 1, 0),
                rough=0.0015,
                dirt=0.45,
            )
        for z in (c + (d - c) * 0.16, c + (d - c) * 0.84):
            beam(m, "PaintRed", (x - 0.03, a + 0.02, z), (x - 0.03, b - 0.02, z), 0.022, 0.11, 60, dirt=0.45)
            beam(m, "BlackIron", (x - 0.043, a + 0.01, z), (x - 0.043, a + (b - a) * 0.62, z), 0.006, 0.036, 61)
    a, b, c, d = front[0]
    s = trimesh.creation.icosphere(2, 0.026)
    s.apply_translation((x - 0.06, a + 0.09, c + 0.98))
    m.tris("BlackIron", s.vertices, s.faces, nrm=s.vertex_normals)
    beam(
        m,
        "Sill",
        (x - 0.16, a - 0.08, f - 0.06),
        (x - 0.16, b + 0.08, f - 0.06),
        0.3,
        0.12,
        8,
        rough=0.004,
        bev=0.015,
        dirt=0.5,
        moss=0.3,
    )
    a, b, c, d = front[1]
    beam(m, "PaintCream", (x - 0.05, a - 0.1, c - 0.03), (x - 0.05, b + 0.1, c - 0.03), 0.1, 0.05, 9, dirt=0.5)


def roof(m):
    """Iron on both slopes, with gutters, barge boards, rafter ends and the ridge."""
    q = NB
    th = math.atan(q["pitch"])
    ov = NB_OVERHANG
    L = (D("neighbour_depth") / 2 + ov) / math.cos(th)
    for s, xe in ((-1, q["xf"]), (1, q["xb"])):
        dn = np.array([s * math.cos(th), 0, -math.sin(th)])
        up = np.array([s * math.sin(th), 0, math.cos(th)])
        corrugated_iron(
            m,
            "Iron",
            np.array([q["xm"], q["y0"] - 0.2, q["ridge"]]) + up * 0.07,
            (0, 1, 0),
            dn,
            D("neighbour_length") + 0.4,
            L,
            seed=31 + s,
            nd=10,
        )
        ex = xe + s * ov
        ez = q["eave"] - ov * q["pitch"] + 0.03
        gutter(m, (ex + s * 0.05, q["y0"] - 0.2, ez), (ex + s * 0.05, q["y1"] + 0.2, ez), brackets, mat="Iron")
        for yy, o in ((q["y0"] - 0.19, -1), (q["y1"] + 0.19, 1)):
            a = np.array([q["xm"], yy, q["ridge"] - 0.02])
            beam(m, "PaintCream", a, a + dn * L, 0.025, 0.15, 11, up=up, dirt=0.45)
        for yy in np.arange(q["y0"] + 0.2, q["y1"], 0.55):
            a = np.array([xe - s * 0.05, yy, q["eave"] + 0.03])
            beam(m, "GreyWood", a, a + dn * (ov + 0.02) / math.cos(th), 0.045, 0.09, 12, up=up, dirt=0.5)
        a = np.array([q["xm"], 0, q["ridge"]]) + up * 0.085 + dn * 0.08
        beam(m, "Iron", a + [0, q["y0"] - 0.2, 0], a + [0, q["y1"] + 0.2, 0], 0.17, 0.006, 13, up=up, dirt=0.4, moss=0.4)
    tube(
        m,
        "Iron",
        np.c_[np.full(20, q["xm"]), np.linspace(q["y0"] - 0.2, q["y1"] + 0.2, 20), np.full(20, q["ridge"] + 0.083)],
        0.03,
        10,
        g=0.4,
        b=0.4,
    )


def store():
    m = Mesh("CN_Store")
    for build in (boards, frame, openings, roof):
        build(m)
    return m


def gate(m, a, b, seed):
    a, b = np.array(a, float), np.array(b, float)
    L = np.linalg.norm(b - a)
    u = (b - a) / L
    H = D("gate_height")
    g = lambda s: float(ground(*(a + u * s)))
    P = lambda s, z, o=0.0: np.array([*(a + u * s + np.array([-u[1], u[0]]) * o), z])
    k = dict(rough=0.003, bev=0.006, seg=0.12, dirt=0.3, moss=0.25)
    for s in (0, L):
        with m.piece(f"gate {seed} post {s:.0f}"):
            beam(
                m,
                "GreyWood",
                P(s, g(s) - 0.4),
                P(s, g(s) + H + 0.18),
                0.21,
                0.2,
                seed + int(s),
                up=(*u, 0),
                rough=0.006,
                bev=0.02,
                seg=0.07,
                dirt=0.35,
                moss=0.4,
                ends=0.015,
            )
    z0 = max(g(s) for s in np.linspace(0.2, L - 0.2, 9)) + 0.09
    sag = 0.035  # the free end has dropped a little
    zz = lambda s, z: z0 + z - sag * s / L
    for i in range(5):
        z = 0.05 + i * (H - 0.17) / 4
        with m.piece(f"gate {seed} leaf"):
            beam(m, "GreyWood", P(0.14, zz(0, z)), P(L - 0.16, zz(L, z)), 0.032, 0.095, seed + 10 + i, wob=0.004, **k)
    for s in (0.17, L / 2, L - 0.19):
        beam(
            m,
            "GreyWood",
            P(s, zz(s, -0.02), 0.032),
            P(s, zz(s, H - 0.1), 0.032),
            0.032,
            0.1,
            seed + 20,
            up=(*u, 0),
            **k,
        )
    beam(m, "GreyWood", P(0.2, zz(0, 0.1), -0.03), P(L / 2, zz(L / 2, H - 0.22), -0.03), 0.028, 0.09, seed + 30, **k)
    beam(m, "GreyWood", P(L / 2, zz(L / 2, H - 0.22), -0.03), P(L - 0.22, zz(L, 0.1), -0.03), 0.028, 0.09, seed + 31, **k)
    for i in (1, 4):
        z = 0.05 + i * (H - 0.17) / 4
        with m.piece(f"gate {seed} strap"):
            beam(m, "BlackIron", P(0.05, zz(0, z), 0.021), P(0.75, zz(0.75, z), 0.021), 0.007, 0.042, seed + 40)
    for i in (1, 4):
        z = zz(0, 0.05 + i * (H - 0.17) / 4)
        with m.piece(f"gate {seed} pintle"):
            tube(m, "BlackIron", [P(0.0, z - 0.05, 0.03), P(0.0, z + 0.06, 0.03)], 0.013, 10)
            tube(m, "BlackIron", [P(-0.02, z, 0.02), P(0.09, z, 0.024)], 0.011, 8)
    s = np.linspace(0, 1, 26)
    tube(
        m,
        "BlackIron",
        np.array([P(L - 0.3 + 0.28 * t, zz(L, H - 0.32) - 0.13 * math.sin(math.pi * t), -0.06 - 0.02 * math.sin(6 * t)) for t in s]),
        0.006,
        7,
    )


def gates():
    m = Mesh("CN_Gates")
    for ends, seed in zip(GATES, (500, 600)):
        gate(m, *ends, seed)
    picket_fence(m)
    return m


def picket_fence(m):
    """Closes the gap between the lower gate and the shop."""
    x = -EDGE - 0.3
    y0, y1 = Y0 + 0.1, SHOP["y0"] - 0.02
    g = lambda y: float(ground(x, y))
    C = "PaintCream"
    for y in np.arange(y0 + 0.06, y1 - 0.03, 0.112):
        h = 0.98 + rng.normal(0, 0.006)
        z = g(y) + 0.05
        t = rng.normal(0, 0.006)
        w = 0.07
        beam(
            m,
            C,
            (x + 0.03, y, z),
            (x + 0.03 + t, y + t, z + h),
            0.019,
            w,
            int(y * 100),
            up=(0, 1, 0),
            rough=0.0014,
            bev=0.003,
            dirt=0.42,
            seg=0.12,
            moss=0.15,
        )
        zt = z + h
        V = np.array(
            [(x + 0.03 + t + o, y + t + yy, zt + zz) for o in (-0.0095, 0.0095) for yy, zz in ((-w / 2, 0), (w / 2, 0), (0, 0.05))]
        )
        m.tris(C, V, [(0, 2, 1), (3, 4, 5), (0, 3, 5), (0, 5, 2), (1, 2, 5), (1, 5, 4)], col=col(6, 0.5, 0.4))
    for h in (0.28, 0.78):
        beam(m, C, (x, y0 - 0.1, g(y0) + h), (x, y1, g(y1) + h), 0.04, 0.07, 700, dirt=0.5, moss=0.2)
    y = y1 - 0.06
    beam(m, C, (x - 0.03, y, g(y) - 0.3), (x - 0.03, y, g(y) + 1.1), 0.1, 0.1, 701, dirt=0.5)


if __name__ == "__main__":
    write_manifest("store", store(), gates())
