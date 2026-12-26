"""Everything derived from dimensions.json and world.json: the street line, ground heights and building positions."""

import math

import numpy as np

from kit.mesh import D, WORLD

_street, (_shop_facts, _neighbour_facts) = WORLD["streets"][0], WORLD["buildings"]
Y0, X1 = _street["start_y"], _street["end_x"]  # where the two gates stand
HALF = D("street_width") / 2
CH = D("street_channel")
EDGE = HALF + CH
YB = _shop_facts["y0"] + D("shop_width") + D("shop_setback_side") + EDGE
R = D("corner_radius")
G = D("street_slope_pct") / 100
S1 = YB - R  # chainage where the bend starts (y = 0 is chainage 0)
S2 = S1 + R * math.pi / 2  # chainage where it ends


def street(x, y):
    """Chainage s and signed offset d (positive = outside of the bend) of the nearest point on the street line."""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    cx, cy = -R, YB - R
    dx, dy = x - cx, y - cy
    a = np.arctan2(np.maximum(dy, 0), np.maximum(dx, 0))
    r = np.hypot(dx, dy)
    sa, da = y, x
    sb, db = S2 + (cx - x), y - YB
    sc, dc = S1 + R * a, r - R
    inA = y <= cy
    inB = x <= cx
    both = inA & inB
    useA = inA & (~both | (np.abs(da) < np.abs(db)))
    s = np.where(useA, sa, np.where(inB, sb, sc))
    d = np.where(useA, da, np.where(inB, db, dc))
    return s, d


def centre_line(bend_points, start, end):
    """Plan points of the street line: from y = start to the bend, round it, and on to x = end."""
    a = np.linspace(0, math.pi / 2, bend_points)
    return np.r_[[(0, start)], np.c_[-R + R * np.cos(a), YB - R + R * np.sin(a)], [(end, YB)]]


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def grade(x, y):
    """Street height as one smooth function of the plan: climbs east, eases to a slight landing in the bend, climbs south.
    It must not depend on the nearest point of the street line: that jumps on the inside of the bend and made a hidden cliff."""
    sp = lambda t, k: k * np.logaddexp(0, t / k)
    C = YB - R + 0.7
    return G * (y - sp(y - C, 0.6) + sp(-x - R - 0.2, 0.6) - 0.5 * sp(-x - 40, 5) + 0.45 * sp(-y - 6, 2))


def surface(x, y):
    """Finished walking surface of the street and the strips beside it."""
    s, d = street(x, y)
    a = np.abs(d)
    c = D("street_crown")
    crown = c * (1 - np.clip(a / HALF, 0, 1) ** 2)
    chan = -0.035 * np.sin(np.pi * np.clip((a - HALF) / CH, 0, 1))
    return grade(np.asarray(x, float), np.asarray(y, float)) + crown + chan + np.where(a > EDGE, 0.03 * smooth((a - EDGE) / 0.15), 0)


def ground(x, y):
    """Open ground: the street level at its edge, then hill to the east and south-east, garden rise north, fall west."""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    s, d = street(x, y)
    base = surface(x, y)
    e = np.maximum(y - (YB + 3.6), 0)
    so = np.maximum(-x - 9.5, 0)
    n = np.maximum(x - 4, 0)
    w = np.maximum(-y - 5, 0)
    hill = 8.0 * smooth(e / 58) + 6.5 * smooth(so / 75) * smooth((y + 12) / 30) + 0.05 * e * smooth(e / 5) * (1 - smooth(e / 160))
    far = np.hypot(x, y - 5)
    hill = hill + (9 + 3 * np.sin(np.arctan2(y, x) * 5 + 1) + 2 * np.sin(np.arctan2(y, x) * 11)) * smooth(
        (far - 75) / 110
    )  # a low ridge all round closes the horizon
    lump = (
        0.35 * np.sin(x * 0.19 + y * 0.12) * np.sin(y * 0.23 - x * 0.07 + 1) * smooth(e / 14)
        + 0.22 * np.sin(x * 0.31 + 1.3) * np.sin(y * 0.27)
        + 0.5 * np.sin(x * 0.083 + 0.4) * np.cos(y * 0.071 + 2)
    )
    out = smooth((np.abs(d) - 4.2) / 9)
    # hollows, old slips and stock terraces, so the slope is not one smooth curve
    w1 = x + 4 * np.sin(y * 0.11 + 1)
    w2 = y + 5 * np.sin(x * 0.09)
    lump = (
        lump
        + 0.55 * np.sin(w1 * 0.21 + 2) * np.sin(w2 * 0.17 + 0.6)
        + 0.24 * np.sin(w1 * 0.53 + w2 * 0.31) * np.sin(w2 * 0.47 - 1)
        + 0.16 * np.tanh(3 * np.sin(w2 * 0.62 + 0.8 * np.sin(x * 0.21))) * smooth(e / 12)
    )
    return base + hill + 1.7 * smooth(n / 30) - 2.2 * smooth(w / 45) + lump * out


def _shop():
    y0 = _shop_facts["y0"]
    y1 = y0 + D("shop_width")
    xf = -(EDGE + D("verandah_depth"))
    xb = xf - D("shop_depth")
    top = float(surface(-EDGE - 0.02, y1))
    deck = round(top + D("deck_step_top"), 3)
    ym = (y0 + y1) / 2
    pitch = math.tan(math.radians(D("shop_roof_pitch_deg")))
    eave = deck + D("shop_eaves")
    return dict(
        y0=y0,
        y1=y1,
        ym=ym,
        xf=xf,
        xb=xb,
        deck=deck,
        eave=eave,
        pitch=pitch,
        ridge=eave + pitch * (y1 - y0) / 2,
        xd=xf + D("verandah_depth"),
        t=D("shop_wall_thickness"),
        low=float(surface(-EDGE - 0.02, y0)),
    )


SHOP = _shop()


def _neighbour():
    y1 = _neighbour_facts["y1"]
    y0 = y1 - D("neighbour_length")
    xf = EDGE + 0.35
    xb = xf + D("neighbour_depth")
    fl = float(surface(xf, y1)) + 0.12
    ev = fl + D("neighbour_eaves")
    p = math.tan(math.radians(D("neighbour_pitch_deg")))
    return dict(
        y0=y0,
        y1=y1,
        xf=xf,
        xb=xb,
        xm=(xf + xb) / 2,
        floor=fl,
        eave=ev,
        pitch=p,
        ridge=ev + p * D("neighbour_depth") / 2,
    )


NB = _neighbour()
VERANDAH_FRONT = SHOP["xd"] - 0.06  # the outer face of the posts
CHIMNEY = dict(x=(SHOP["xb"] + 0.9, SHOP["xb"] + 1.45), y=(SHOP["ym"] - 1.6, SHOP["ym"] - 0.75), top=SHOP["ridge"] + 0.8)
SHOP_OVERHANG, NB_OVERHANG = 0.3, 0.26  # of the two roofs, beyond the walls
RAIL_HEIGHTS = (0.32, 0.68, 1.04)  # of the post-and-rail fence, above the ground
GATES = [((-EDGE - 0.15, Y0), (EDGE + 0.2, Y0)), ((X1, YB - EDGE - 0.15), (X1, YB + EDGE + 0.15))]  # each from post to post


def verandah_posts():
    """Where the posts stand along the shop front. There is none in front of the door."""
    half = D("verandah_post") / 2
    return np.delete(np.linspace(SHOP["y0"] + half + 0.03, SHOP["y1"] - half - 0.03, 5), 2)


def street_at_door():
    """The street level from which the steps to the door rise."""
    return float(surface(SHOP["xd"] + 0.3, SHOP["ym"]))


def door_steps():
    """Equal risers from the street to the deck at the door. (x0, x1, top height)"""
    g = street_at_door()
    rise = SHOP["deck"] - g
    n = max(1, math.ceil(rise / 0.19))
    tread = 0.3
    return [(SHOP["xd"], SHOP["xd"] + tread * (n - 1 - i), g + rise / n * (i + 1)) for i in range(n - 1)]


def front_openings():
    """(name, y0, y1, z0, z1) on the shop front; all sizes from dimensions.json."""
    f, ym = SHOP["deck"], SHOP["ym"]
    dw, dh = D("door_width") / 2, D("door_height") + D("fanlight_height")
    w = D("window_width") / 2
    o = _shop_facts["windows_from_door"]
    s = D("window_sill")
    lw = D("loft_door_width") / 2
    lz = D("verandah_wallplate") + 0.42
    return [
        ("door", ym - dw, ym + dw, f, f + dh),
        ("win_w", ym - o - w, ym - o + w, f + s, f + s + D("window_height")),
        ("win_e", ym + o - w, ym + o + w, f + s, f + s + D("window_height")),
        ("loft", ym - lw, ym + lw, f + lz, f + lz + D("loft_door_height")),
    ]


def side_openings():
    """(name, x0, x1, z0, z1) on the shop's east wall, seen from the upper street."""
    f = SHOP["deck"]
    w = D("window_width") / 2
    s = D("window_sill")
    x = _shop_facts["side_window_x"]
    return [("win_s", x - w, x + w, f + s, f + s + D("window_height"))]


def store_openings():
    """(y0, y1, z0, z1) of the neighbour's door and of its shuttered window."""
    f = NB["floor"]
    return [(0.5, 1.45, f, f + 2.02), (-1.75, -0.75, f + 0.85, f + 1.95)]


def wall_line(step=0.25):
    """Centre line of the dry-stone wall: along the north side past the neighbour, round the bend, up the hill."""
    off = EDGE + 0.75
    r = R + off
    p = [(off, y) for y in np.arange(NB["y1"] + 0.25, YB - R, step)]
    p += [(-R + r * math.cos(a), YB - R + r * math.sin(a)) for a in np.arange(0, math.pi / 2, step / r)]
    p += [(x, YB + off) for x in np.arange(-R, -15, -step)]
    return np.array(p)


def boundary(b, step=0.1):
    """Plan points of one boundary piece, plus the fraction of full height at each (broken wall ends slope down)."""
    L = wall_line(0.05)
    c = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]
    to = min(b["to"], c[-1])
    t = np.linspace(b["from"], to, max(2, int(round((to - b["from"]) / step)) + 1))
    P = np.c_[np.interp(t, c, L[:, 0]), np.interp(t, c, L[:, 1])]
    h = np.ones(len(t))
    q = D("tumble_length")
    if "from" in b.get("tumbled", []):
        h = np.minimum(h, 0.3 + 0.7 * smooth((t - t[0]) / q))
    if "to" in b.get("tumbled", []):
        h = np.minimum(h, 0.3 + 0.7 * smooth((t[-1] - t) / q))
    return P, h


def fence_posts(b):
    """Post positions of a rail fence, evenly spaced, one at each end."""
    P, _ = boundary(b, 0.05)
    n = max(1, round((b["to"] - b["from"]) / D("fence_bay")))
    return P[np.linspace(0, len(P) - 1, n + 1).round().astype(int)]
