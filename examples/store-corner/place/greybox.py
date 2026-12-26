"""Grey-box: true sizes, plain shapes, from the same layout the finished corner will use."""

import math

import numpy as np
import trimesh

from kit.mesh import D, WORLD, Mesh, height_net, rect, ribbon, write_manifest
from layout import (
    CHIMNEY,
    EDGE,
    GATES,
    NB,
    NB_OVERHANG,
    RAIL_HEIGHTS,
    S2,
    SHOP,
    SHOP_OVERHANG,
    VERANDAH_FRONT,
    X1,
    Y0,
    boundary,
    door_steps,
    fence_posts,
    front_openings,
    ground,
    side_openings,
    store_openings,
    street,
    surface,
    verandah_posts,
)


def terrain():
    m = Mesh("GB_Ground")

    def ax(lo, hi, c0, c1):
        far = lambda a, b: np.geomspace(1, b - a + 1, 26)[1:] - 1 + a
        return np.r_[-far(-c0, -lo)[::-1], np.arange(c0, c1 + 0.01, 0.3), far(c1, hi)]

    V, F = height_net(ax(-260, 220, -18, 12), ax(-160, 300, -12, 24), ground)
    c = V[F].mean(1)
    s, d = street(c[:, 0], c[:, 1])
    st = (np.abs(d) < EDGE) & (s > -11) & (s < S2 + 11.5)
    m.tris("Grass", V, F[~st])
    m.tris("Street", V, F[st])
    return m


def shop():
    m = Mesh("GB_Shop")
    q = SHOP
    t = q["t"]
    f = q["deck"]
    pr = D("shop_parapet_rise")
    lo = -0.6
    holes = [rect(a, b, c, d) for _, a, b, c, d in front_openings()]
    # front wall is a parapet gable, so it stands above the roof plane
    m.slab(
        "Render",
        [
            (q["y0"], lo),
            (q["y1"], lo),
            (q["y1"], q["eave"] + pr),
            (q["ym"], q["ridge"] + pr + 0.12),
            (q["y0"], q["eave"] + pr),
        ],
        "x",
        q["xf"] - t,
        q["xf"],
        holes,
    )
    m.slab(
        "Render",
        rect(q["xb"], q["xf"] - t, lo, q["eave"]),
        "y",
        q["y1"] - t,
        q["y1"],
        [rect(a, b, c, d) for _, a, b, c, d in side_openings()],
    )
    m.slab("Render", rect(q["xb"], q["xf"] - t, lo, q["eave"]), "y", q["y0"], q["y0"] + t)
    m.slab(
        "Render",
        [
            (q["y0"] + t, lo),
            (q["y1"] - t, lo),
            (q["y1"] - t, q["eave"]),
            (q["ym"], q["ridge"] - 0.05),
            (q["y0"] + t, q["eave"]),
        ],
        "x",
        q["xb"],
        q["xb"] + t,
    )
    ov = SHOP_OVERHANG
    h = q["eave"] - ov * q["pitch"]
    r = q["ridge"]
    m.slab(
        "Roof",
        [
            (q["y0"] - ov, h),
            (q["ym"], r),
            (q["y1"] + ov, h),
            (q["y1"] + ov, h + 0.09),
            (q["ym"], r + 0.09),
            (q["y0"] - ov, h + 0.09),
        ],
        "x",
        q["xb"] - 0.25,
        q["xf"] - t,
    )
    m.box("Render", CHIMNEY["x"], CHIMNEY["y"], (q["eave"], CHIMNEY["top"]))
    r0 = D("reveal_depth")
    for n, a, b, c, d in front_openings():
        m.box("Trim" if n in ("door", "loft") else "Glass", (q["xf"] - r0 - 0.05, q["xf"] - r0), (a, b), (c, d))
        if n.startswith("win"):
            m.box("Trim", (q["xf"] - r0, q["xf"] + 0.06), (a - 0.05, b + 0.05), (c - 0.08, c))
    for n, a, b, c, d in side_openings():
        m.box("Glass", (a, b), (q["y1"] - r0 - 0.05, q["y1"] - r0), (c, d))
        m.box("Trim", (a - 0.05, b + 0.05), (q["y1"] - r0, q["y1"] + 0.06), (c - 0.08, c))
    # verandah: deck, posts, beam, skillion roof
    p = D("verandah_post")
    b0 = f + D("verandah_eave")
    xe = VERANDAH_FRONT
    m.box("Timber", (q["xf"], q["xd"]), (q["y0"], q["y1"]), (f - 0.18, f))
    m.box("Timber", (q["xd"] - 0.1, q["xd"] - 0.04), (q["y0"], q["y1"]), (float(q["low"]) - 0.3, f - 0.18))
    for y in verandah_posts():
        m.box("Trim", (xe - p, xe), (y - p / 2, y + p / 2), (f, b0))
    m.box("Trim", (xe - 0.09, xe), (q["y0"], q["y1"]), (b0, b0 + 0.17))
    wz = f + D("verandah_wallplate")
    ez = b0 + 0.17
    m.slab(
        "Roof",
        [
            (q["xf"], wz),
            (q["xd"] + 0.22, ez - (wz - ez) * 0.22 / D("verandah_depth")),
            (q["xd"] + 0.22, ez + 0.04 - (wz - ez) * 0.22 / D("verandah_depth")),
            (q["xf"], wz + 0.04),
        ],
        "y",
        q["y0"] - 0.1,
        q["y1"] + 0.1,
    )
    for z in (f + 0.5, f + 0.95):
        m.box("Trim", (q["xf"], xe - p), (q["y0"] + 0.02, q["y0"] + 0.07), (z - 0.07, z))  # rail: the low end is a 0.5 m drop into the yard
    for x0, x1, h in door_steps():
        m.box("Stone", (x0, x1), (q["ym"] - 0.75, q["ym"] + 0.75), (float(surface(x1, q["ym"])) - 0.25, h))
    return m


def neighbour():
    m = Mesh("GB_Neighbour")
    q = NB
    lo = -1.2
    ov = NB_OVERHANG
    h = q["eave"] - ov * q["pitch"]
    m.slab(
        "Boards",
        [(q["xf"], lo), (q["xb"], lo), (q["xb"], q["eave"]), (q["xm"], q["ridge"]), (q["xf"], q["eave"])],
        "y",
        q["y0"],
        q["y1"],
    )
    m.slab(
        "Roof",
        [
            (q["xf"] - ov, h),
            (q["xm"], q["ridge"]),
            (q["xb"] + ov, h),
            (q["xb"] + ov, h + 0.08),
            (q["xm"], q["ridge"] + 0.08),
            (q["xf"] - ov, h + 0.08),
        ],
        "y",
        q["y0"] - 0.2,
        q["y1"] + 0.2,
    )
    for a, b, c, d in store_openings():
        m.box("Trim", (q["xf"] - 0.03, q["xf"]), (a, b), (c, d))
    return m


def walls():
    m = Mesh("GB_Wall")
    rng = np.random.default_rng(WORLD["seed"])
    b, t, H = D("wall_base") / 2, D("wall_top") / 2, D("wall_height")
    for q in WORLD["boundary"]:
        if q["kind"] == "dry-stone":
            P, h = boundary(q)
            profiles = [[(-b, -0.35), (b, -0.35), (b, 0), (b + (t - b) * k, H * k), (-b - (t - b) * k, H * k), (-b, 0)] for k in h]
            m.solid("Stone", ribbon(P, profiles, ground))
            continue
        P = fence_posts(q)
        Z = ground(P[:, 0], P[:, 1])
        w, ph, rh, rt = D("fence_post"), D("fence_post_height"), D("fence_rail_height"), D("fence_rail_thickness")
        for (x, y), z in zip(P, Z):
            m.box("Timber", (x - w / 2, x + w / 2), (y - w / 2, y + w / 2), (z - 0.5, z + ph + rng.uniform(-0.06, 0.05)))
        for i in range(len(P) - 1):
            for k in RAIL_HEIGHTS:
                a = np.r_[P[i], Z[i] + k + rng.uniform(-0.03, 0.03)]
                e = np.r_[P[i + 1], Z[i + 1] + k + rng.uniform(-0.03, 0.03)]
                u = e - a
                L = np.linalg.norm(u)
                T = trimesh.creation.box(extents=[L, rt, rh])
                T.apply_transform(trimesh.transformations.rotation_matrix(-math.asin(u[2] / L), [0, 1, 0]))
                T.apply_transform(trimesh.transformations.rotation_matrix(math.atan2(u[1], u[0]), [0, 0, 1]))
                T.apply_translation((a + e) / 2)
                m.solid("Timber", T)
    return m


def gate(m, a, b):
    """Post-and-rail gate between two plan points; follows the ground."""
    a, b = np.array(a, float), np.array(b, float)
    L = np.linalg.norm(b - a)
    u = (b - a) / L
    ang = math.atan2(u[1], u[0])
    H = D("gate_height")

    def bar(s0, s1, z0, z1, w):
        T = trimesh.creation.box(bounds=[[s0, -w / 2, z0], [s1, w / 2, z1]])
        T.apply_transform(trimesh.transformations.rotation_matrix(ang, [0, 0, 1]))
        T.apply_translation([*a, 0])
        m.solid("Timber", T)

    zs = [float(ground(*(a + u * s))) for s in (0, L / 2, L)]
    for s, z in ((0, zs[0]), (L, zs[2])):
        bar(s - 0.11, s + 0.11, z - 0.5, z + H + 0.2, 0.22)
    base = max(zs)
    for i in range(5):
        z = base + 0.12 + i * (H - 0.2) / 4
        bar(0.13, L - 0.13, z, z + 0.09, 0.045)
    for s in (0.17, L / 2, L - 0.17):
        bar(s - 0.045, s + 0.045, base + 0.1, base + H, 0.06)


def limits():
    m = Mesh("GB_Gates")
    q = SHOP
    e = EDGE
    for ends in GATES:
        gate(m, *ends)
    for y in np.arange(Y0, q["y0"] - 0.1, 0.11):
        z = float(surface(-e - 0.3, y))
        m.box("Trim", (-e - 0.32, -e - 0.3), (y, y + 0.07), (z, z + 1.0))
    m.box("Hedge", (-e - 1.5, -e - 0.5), (Y0 - 7, q["y0"] - 0.3), (-1, 1.35))
    m.box("Hedge", (e + 0.1, e + 0.9), (Y0 - 14, NB["y0"] - 0.1), (-1.5, 1.6))
    m.box("Hedge", (X1 - 5.5, X1 - 0.2), (q["y1"] + 0.05, q["y1"] + 0.6), (0, 2.4))
    return m


def trees():
    m = Mesh("GB_Trees")
    for x, y, h, r in [(-26, 52, 15, 2.6), (-37, 58, 17, 2.9), (-52, 60, 14, 2.6), (-14, 60, 13, 2.4)]:
        c = trimesh.creation.cone(r, h, sections=10)
        c.apply_translation([x, y, float(ground(x, y)) - 1.2])
        m.solid("Tree", c)
    for x, y, r in [
        (13, 7, 2.4),
        (17, 14, 2.8),
        (12, -4, 2.6),
        (6, -22, 3.6),
        (-7, -16, 3.4),
        (-14, -8, 3.2),
        (0, -30, 4.5),
        (-20, -20, 4.5),
        (22, 2, 3.5),
        (24, 22, 3.6),
        (-21, 3, 3.2),
    ]:
        c = trimesh.creation.icosphere(2, r)
        c.apply_scale([1, 1, 0.85])
        c.apply_translation([x, y, float(ground(x, y)) + r * 0.95])
        m.solid("Tree", c)
        k = trimesh.creation.cylinder(0.22, r, sections=8)
        k.apply_translation([x, y, float(ground(x, y)) + r * 0.3])
        m.solid("Timber", k)
    return m


def props():
    m = Mesh("GB_Props")
    q = SHOP
    f = q["deck"]

    def cyl(x, y, z, r, h):
        c = trimesh.creation.cylinder(r, h, sections=20)
        c.apply_translation([x, y, z + h / 2])
        m.solid("Timber", c)

    cyl(q["xf"] + 0.48, q["y1"] - 0.5, f, 0.33, 0.92)
    m.box("Timber", (q["xf"] + 0.08, q["xf"] + 0.55), (q["ym"] + 1.0, q["ym"] + 2.35), (f + 0.38, f + 0.45))
    m.box("Timber", (q["xf"] + 0.05, q["xf"] + 0.1), (q["ym"] + 1.0, q["ym"] + 2.35), (f, f + 0.9))
    m.box("Timber", (q["xf"] + 0.15, q["xf"] + 0.65), (q["y0"] + 0.35, q["y0"] + 1.0), (f, f + 0.42))
    return m


if __name__ == "__main__":
    write_manifest("greybox", *(make() for make in (terrain, shop, neighbour, walls, limits, trees, props)))
    print("deck", SHOP["deck"], "ridge", round(SHOP["ridge"], 2), "steps", [round(top, 3) for *_, top in door_steps()])
