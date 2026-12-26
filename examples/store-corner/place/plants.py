"""Where things grow and why. Writes instance lists for Unreal: {mesh: [[x, y, z, yaw, pitch, roll, scale], ...]} in metres and degrees."""

import json

import numpy as np
from scipy.spatial import cKDTree

from kit.mesh import OUT, WORLD, WORLD_DIR
from kit.parts import SEED, fbm, noise
from layout import EDGE, HALF, NB, SHOP, X1, Y0, fence_posts, ground, street, wall_line
from street import XLO, YLO, drawn_ground

S = json.loads((WORLD_DIR / "scan_sizes.json").read_text())
rng = np.random.default_rng(SEED + 40)
PLACED = {}  # {mesh: [[x, y, z, yaw, pitch, roll, scale], ...]}


def names(prefix, *want):
    return [n for n in S if n.startswith(prefix) and (not want or any(w in n for w in want))]


def ue_rot(p, y, r):
    """Unreal's pitch, yaw, roll in degrees as a matrix whose columns are the turned axes. For many turns, the matrices are along the last axis."""
    (sp, cp), (sy, cy), (sr, cr) = [(np.sin(np.radians(v)), np.cos(np.radians(v))) for v in (p, y, r)]
    return np.array(
        [
            [cp * cy, sr * sp * cy - cr * sy, -(cr * sp * cy + sr * sy)],
            [cp * sy, sr * sp * sy + cr * cy, cy * sr - cr * sp * sy],
            [sp, -sr * cp, cr * cp],
        ]
    )


def foot_of(name):
    """Where a scan meets the ground, from its pivot. Most stand in the middle of their own box, and the trees on their pivot."""
    lo, hi = S[name]["lo"], S[name]["hi"]
    on_pivot = "island" in name or "jaca" in name
    middle = (0.0, 0.0) if on_pivot else ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2)
    return np.array([*middle, lo[2] * 0.5])


def put(kind, x, y, scale, sink=0.0, tilt=4.0, z=None):
    """kind: list of mesh names, picked at random per instance."""
    x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
    n = len(x)
    sc = np.broadcast_to(np.asarray(scale, float), (n,))
    z = drawn_ground(x, y) if z is None else np.broadcast_to(np.asarray(z, float), (n,))
    k = rng.integers(0, len(kind), n)
    yw = rng.uniform(0, 360, n)
    pitch, roll = rng.normal(0, tilt, (n, 2)).T
    # The foot of the plant must land on the ground after turning AND tilting: some scans sit metres from their own pivot.
    feet = np.array([foot_of(name) for name in kind])[k]
    off = np.einsum("ijn,nj->in", ue_rot(pitch, yw, roll), feet) * sc
    rows = np.stack([x - off[0], y - off[1], z - off[2] - sink * sc, yw, pitch, roll, sc], 1).tolist()
    for which, row in zip(k.tolist(), rows):
        PLACED.setdefault(kind[which], []).append([round(v, 4) for v in row])


def inside(x, y, pad=0.0):
    q, n = SHOP, NB
    a = (x > q["xb"] - pad) & (x < q["xd"] + pad * 0.3) & (y > q["y0"] - pad) & (y < q["y1"] + pad)
    return a | ((x > n["xf"] - pad) & (x < n["xb"] + pad) & (y > n["y0"] - pad) & (y < n["y1"] + pad))


def paved(x, y):
    _, d = street(x, y)
    return (np.abs(d) < EDGE + 0.04) & (x > XLO - 0.3) & (y > YLO - 0.3)


W = wall_line(0.05)
to_the_wall = cKDTree(W).query  # how far a place is from the boundary


def field(n, x0, x1, y0, y1):
    return rng.uniform(x0, x1, n), rng.uniform(y0, y1, n)


GREEN = names("grass_medium_01", "large", "mid", "small")
TALL = names("grass_medium_01", "tall")
TINY = names("grass_medium_01", "tiny")
DRY = names("grass_medium_02")
LUC = names("searsia_lucida")
BUR = names("searsia_burchellii")


def turf():
    # lawn-like pasture, dense where the eye is close, opening out with distance; bare where feet and wheels go
    for n, r0, r1, sc in ((300000, 0, 15, 1.3), (330000, 13, 38, 2.2), (420000, 36, 105, 4.2)):
        x, y = field(n, -r1 * 1.1, r1 * 0.75, 4 - r1, 6 + r1 * 1.15)
        d0 = np.hypot(x + 2, y - 8)
        P = np.c_[x, y]
        _, d = street(x, y)
        a = np.abs(d)
        dens = 1.02 + 0.35 * noise(P, 3.1, 101) + 0.2 * noise(P, 0.6, 102)
        track = (np.abs(np.abs(d) - 0.78) < 0.34) & ~paved(x, y) & (x < 0)
        k = (
            (d0 >= r0)
            & (d0 < r1)
            & ~paved(x, y)
            & ~inside(x, y, 0.05)
            & (rng.random(n) < dens * np.where(x < XLO, 0.8, np.clip((a - EDGE) / 0.4, 0.12, 1)))
            & ~(track & (rng.random(n) < 0.8))
        )
        x, y = x[k], y[k]
        h = np.clip(0.62 + 0.28 * fbm(np.c_[x, y], 5, 103, 2) + 0.12 * rng.normal(size=len(x)), 0.3, 1.3) * sc
        dry = noise(np.c_[x, y], 7, 104) + 0.5 * noise(np.c_[x, y], 1.8, 105) + rng.normal(0, 0.42, len(x)) > 0.05
        put(GREEN, x[~dry], y[~dry], h[~dry], tilt=7)
        put(DRY, x[dry], y[dry], h[dry] * 0.8, tilt=7)
    x, y = field(42000, -66, 30, 13.5, 80)
    k = noise(np.c_[x, y], 6, 106) > 0.15
    put(TALL + DRY, x[k], y[k], rng.uniform(1.2, 2.6, k.sum()), tilt=9)  # seed heads on the ungrazed hill


def edges():
    # shelter: grass runs tall at the foot of walls, posts and boards, where nothing grazes, sweeps or scythes
    n = 5200
    i = rng.integers(0, len(W), n)
    o = rng.normal(0, 0.3, n)
    t = np.gradient(W, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    p = W[i] + np.c_[-t[i, 1], t[i, 0]] * o[:, None]
    k = ~paved(*p.T) & ~inside(*p.T) & (np.abs(o) > 0.1) & (noise(p, 1.1, 111) > -0.25)
    p = p[k]
    put(GREEN + TALL + DRY, p[:, 0], p[:, 1], rng.uniform(0.6, 1.35, len(p)), tilt=9)
    for b in WORLD["boundary"]:
        if b["kind"] == "post-and-rail":
            for q in fence_posts(b):
                m = 26
                a = rng.uniform(0, 6.28, m)
                r = rng.uniform(0.1, 0.28, m)
                put(TALL + DRY + GREEN, q[0] + r * np.cos(a), q[1] + r * np.sin(a), rng.uniform(0.7, 1.4, m), tilt=10)
    s, n_ = SHOP, NB
    e = rng.uniform
    for x, y in [
        (e(s["xb"], s["xf"], 900), s["y1"] + np.abs(rng.normal(0, 0.22, 900)) + 0.03),
        (n_["xf"] - np.abs(rng.normal(0, 0.12, 420)) - 0.03, e(n_["y0"], n_["y1"], 420)),
        (e(n_["xf"], n_["xb"], 500), n_["y1"] + np.abs(rng.normal(0, 0.2, 500)) + 0.03),
    ]:
        k = ~paved(x, y) & (noise(np.c_[x, y], 0.7, 113) > -0.1) & ~((np.abs(y - 0.97) < 0.6) & (x < n_["xf"]) & (x > 1))
        put(GREEN + DRY + TALL, x[k], y[k], rng.uniform(0.4, 1.15, k.sum()), tilt=9)
    x, y = field(2600, -EDGE - 0.9, -EDGE + 0.05, Y0 - 8, s["y0"])
    k = ~paved(x, y)
    put(GREEN + TALL, x[k], y[k], rng.uniform(0.6, 1.25, k.sum()), tilt=8)


def joints():
    # the street grows a green edge: nothing in the wheel tracks, more toward the channels and in the quiet inside of the bend
    n = 95000
    x, y = field(n, -11, 2.6, -9, 13.4)
    s_, d = street(x, y)
    a = np.abs(d)
    p = np.clip((a - 0.95) / 1.0, 0, 1) ** 1.6 * (0.5 + 0.7 * noise(np.c_[x, y], 0.9, 121)) + 0.5 * np.clip(
        (a - HALF - 0.02) / 0.25, 0, 1
    ) * (noise(np.c_[x, y], 0.8, 123) > 0.1)
    k = (a < EDGE) & (rng.random(n) < p * 0.34)
    put(TINY + GREEN[-3:], x[k], y[k], rng.uniform(0.3, 0.75, k.sum()), sink=0.004, tilt=14, z=ground(x[k], y[k]) - 0.018)
    k = (a < EDGE + 0.1) & (a > HALF - 0.1) & (rng.random(n) < 0.006 + 0.02 * (noise(np.c_[x, y], 0.8, 122) > 0.5))
    put(
        names("weed_plant_02") + names("dandelion_01"),
        x[k],
        y[k],
        rng.uniform(0.35, 0.75, k.sum()),
        z=ground(x[k], y[k]) - 0.012,
        tilt=8,
    )


def garden():
    s = SHOP
    n = 74
    x = rng.uniform(s["xf"] - 2.4, s["xf"] - 0.1, n)
    y = s["y1"] + rng.uniform(0.14, 0.5, n)
    put(names("periwinkle_plant"), x, y, rng.uniform(0.8, 1.4, n), tilt=8)
    n = 46
    x = rng.uniform(s["xb"] + 1.4, s["xf"] - 2.2, n)
    put(
        names("flower_empodium") + names("shrub_04"),
        x,
        s["y1"] + rng.uniform(0.12, 0.5, n),
        rng.uniform(1.0, 1.9, n),
        tilt=8,
    )
    n = 420
    i = rng.integers(0, len(W), n)
    p = W[i] + rng.normal(0, 0.5, (n, 2))
    k = ~paved(*p.T) & ~inside(*p.T) & (np.hypot(*(p - W[i]).T) > 0.36)
    p = p[k]
    put(names("dandelion_01") + names("weed_plant_02"), p[:, 0], p[:, 1], rng.uniform(0.7, 1.25, len(p)), tilt=6)
    x, y = field(900, -40, 14, 13, 44)
    k = noise(np.c_[x, y], 3.5, 131) > 0.55
    put(names("dandelion_01"), x[k], y[k], rng.uniform(0.8, 1.4, k.sum()))


def shrubs():
    # old hedges close the lower street; wind-pruned scrub gathers along fences and in hollows
    y = np.arange(-15, 0.7, 0.52)
    put(LUC[:5], -EDGE - 1.35 + rng.normal(0, 0.14, len(y)), y, rng.uniform(0.78, 1.08, len(y)), sink=0.12)
    put(LUC[2:6], -EDGE - 0.85 + rng.normal(0, 0.1, len(y)), y + 0.2, rng.uniform(0.62, 0.9, len(y)), sink=0.1)
    y = np.arange(-17, NB["y0"] - 0.5, 0.55)
    put(LUC[:5], EDGE + 1.0 + rng.normal(0, 0.15, len(y)), y, rng.uniform(0.8, 1.15, len(y)), sink=0.12)
    x = np.arange(X1 - 6.5, X1 - 0.55, 0.5)
    put(LUC[:5], x, SHOP["y1"] + 0.75 + rng.normal(0, 0.12, len(x)), rng.uniform(0.62, 0.95, len(x)), sink=0.1)
    P = [
        (4.2, 5.6, 1.0),
        (5.4, 7.9, 0.85),
        (4.4, 10.4, 0.55),
        (3.3, 13.9, 0.5),
        (-1.2, 15.4, 0.42),
        (-7.8, 15.4, 0.62),
        (-9.4, 16.4, 0.8),
        (-12.6, 15.6, 0.7),
        (8, 12, 1.0),
        (10, 4, 1.1),
        (-17, 21, 1.1),
        (-12, 27, 1.0),
        (-4, 31, 0.9),
        (7, 24, 1.2),
        (-24, 28, 1.3),
        (-30, 20, 1.2),
        (-20, 7, 1.3),
        (-18, -2, 1.3),
        (-10, -5, 1.1),
        (-7, -9, 1.2),
        (9, -8, 1.2),
        (6, -13, 1.2),
    ]
    for x, y, q in P:  # keep the crown of every bush clear of the fence and the street
        if to_the_wall((x, y))[0] > 1.7 * q:
            put(BUR, x, y, q, sink=0.1)
        c = np.c_[x + rng.normal(0, 1.1, 3), y + rng.normal(0, 1.1, 3)]
        c = c[(to_the_wall(c)[0] > 1.05) & ~inside(*c.T, 0.6)]
        put(LUC, c[:, 0], c[:, 1], q * rng.uniform(0.6, 1.0, len(c)), sink=0.08)


def plant_trees(prefix, x, y, scale):
    """Does nothing when this world has not fetched that tree."""
    kinds = [name for name in names(prefix) if "lite_c" not in name]
    if kinds:
        put(kinds, x, y, scale, sink=0.05, tilt=1.0)


def trees():
    for n, x, y, q in [
        ("island_tree_01", 15, 8, 1.35),
        ("island_tree_02", 12, 19, 1.4),
        ("jacaranda_tree", 19, -15, 0.5),
        ("island_tree_01", -9, -15, 1.1),
        ("jacaranda_tree", 5, -30, 0.55),
        ("island_tree_02", -21, 1, 1.2),
        ("island_tree_01", 24, 24, 1.1),
        ("island_tree_02", -18, -13, 1.1),
    ]:
        plant_trees(n, x, y, q)
    for x, y, q in [
        (-26, 50, 1.0),
        (-32, 55, 0.9),
        (-38, 53, 1.1),
        (-15, 60, 0.95),
        (-54, 60, 1.05),
        (6, 62, 1.0),
        (13, 57, 0.9),
    ]:
        plant_trees("fir_tree_lite", x, y, q)
    m = 1100
    a = rng.uniform(0, 2 * np.pi, m)
    r = 70 + 115 * rng.uniform(0, 1, m) ** 1.4
    x, y = r * np.cos(a), 5 + r * np.sin(a)
    k = noise(np.c_[a * 9, a * 0], 2.2, 141) > -0.75
    x, y = x[k], y[k]
    u = rng.random(len(x))
    plant_trees("fir_tree_lite", x[u < 0.4], y[u < 0.4], rng.uniform(0.7, 1.2, (u < 0.4).sum()))
    plant_trees(
        "island_tree_01",
        x[(u >= 0.4) & (u < 0.75)],
        y[(u >= 0.4) & (u < 0.75)],
        rng.uniform(1.3, 2.3, ((u >= 0.4) & (u < 0.75)).sum()),
    )
    plant_trees("jacaranda_tree", x[u >= 0.75], y[u >= 0.75], rng.uniform(0.45, 0.75, (u >= 0.75).sum()))


def scrub():
    # low scrub in drifts, so the far slopes read as country and not as lawn
    n = 9000
    a = rng.uniform(0, 6.283, n)
    r = np.sqrt(rng.uniform(26**2, 170**2, n))
    x, y = r * np.cos(a), 5 + r * np.sin(a)
    _, d = street(x, y)
    k = (noise(np.c_[x, y], 24, 151) + 0.5 * noise(np.c_[x, y], 7, 152) > 0.42) & (np.abs(d) > 4)
    u = rng.random(n)
    put(BUR, x[k & (u < 0.6)], y[k & (u < 0.6)], rng.uniform(0.5, 1.5, (k & (u < 0.6)).sum()), sink=0.12)
    put(LUC[:4], x[k & (u >= 0.6)], y[k & (u >= 0.6)], rng.uniform(0.7, 1.6, (k & (u >= 0.6)).sum()), sink=0.1)


def boulders():
    C = [
        (-19, 34, 1.5),
        (-14, 39, 1.1),
        (-24, 38, 1.7),
        (-30, 36, 1.3),
        (-8, 43, 1.0),
        (-35, 42, 1.8),
        (2, 40, 1.0),
        (-44, 40, 1.6),
    ]
    for x, y, q in C:
        m = 5
        put(
            names("rock_moss_set_01"),
            x + rng.normal(0, 2.4, m),
            y + rng.normal(0, 1.6, m),
            q * rng.uniform(0.4, 1.1, m),
            sink=0.62,
            tilt=6,
        )


def feet_on_ground():
    """Property check: the foot of every plant is at the drawn ground, whatever its turn and tilt."""
    worst = 0.0
    for n, L in PLACED.items():
        L = np.array(L)[:4000]
        c = foot_of(n)
        P = np.array([q[:3] + ue_rot(q[4], q[3], q[5]) @ c * q[6] for q in L])
        gap = P[:, 2] - np.maximum(drawn_ground(P[:, 0], P[:, 1]), ground(P[:, 0], P[:, 1]) - 0.02)
        worst = max(worst, gap.max())
    print("highest plant foot above ground %.3f m" % worst)
    assert worst < 0.06


if __name__ == "__main__":
    for grow in (turf, edges, joints, garden, shrubs, trees, scrub, boulders):
        grow()
    feet_on_ground()
    (OUT / "plants.json").write_text(json.dumps(PLACED))
    print({name: len(places) for name, places in PLACED.items()})
    print("total", sum(map(len, PLACED.values())))
