"""Checks properties of the place, not of the code: can it be walked, does it stand on the ground, do the parts fit."""

import sys, numpy as np
from layout import *
import greybox as gb

bad = []


def ok(name, cond, val):
    print(("pass " if cond else "FAIL ") + name + "  " + str(val))
    cond or bad.append(name)


s = np.linspace(Y0, 30, 900)
a = np.array(
    [(0, v) for v in np.linspace(Y0, YB - R, 200)]
    + [(-R + R * math.cos(t), YB - R + R * math.sin(t)) for t in np.linspace(0, math.pi / 2, 80)]
    + [(x, YB) for x in np.linspace(-R, X1, 100)]
)
z = surface(a[:, 0], a[:, 1])
ds = np.hypot(*np.diff(a, axis=0).T)
L = ds.sum()
gr = np.diff(z)[ds > 1e-6] / ds[ds > 1e-6]
ok("street length about 15 m between gates", 14 <= L <= 20, round(float(L), 1))
ok(
    "street climbs 0-7% with no sudden change",
    gr.min() > -0.002 and gr.max() < 0.07 and np.abs(np.diff(gr)).max() < 0.01,
    (round(float(gr.min()), 3), round(float(gr.max()), 3)),
)
f, d = SHOP["deck"], D("deck_step_top")
st = gb.steps()
g = float(surface(SHOP["xd"] + 0.3, SHOP["ym"]))
r = np.diff([g] + [h for *_, h in st] + [f])
ok("door steps equal, 120-190 mm", np.ptp(r) < 0.005 and 0.12 <= r.min() and r.max() <= 0.19, r.round(3))
ok("deck never below the street", f > SHOP["low"], round(f - SHOP["low"], 2))
for n, a0, a1, b0, b1 in front_openings():
    w = min(a0 - SHOP["y0"], SHOP["y1"] - a1)
    h = SHOP["eave"] + SHOP["pitch"] * (w) + D("shop_parapet_rise") - b1
    ok(f"{n} sits inside the wall with 0.35 m around it", w > 0.35 and h > 0.35, (round(w, 2), round(h, 2)))
o = front_openings()
ok("windows clear of door by 0.4 m", o[0][1] - o[1][2] > 0.4 and o[2][1] - o[0][2] > 0.4, round(o[0][1] - o[1][2], 2))
wz = f + D("verandah_wallplate")
ok("loft door clears the verandah roof", o[3][3] - wz > 0.1, round(o[3][3] - wz, 2))
ok("verandah headroom over 2.1 m", D("verandah_eave") > 2.1, D("verandah_eave"))
B = WORLD["boundary"]
ok(
    "boundary pieces overlap, so there is no gap to slip through",
    all(B[i]["to"] - B[i + 1]["from"] > 0.05 for i in range(len(B) - 1)),
    [round(B[i]["to"] - B[i + 1]["from"], 2) for i in range(len(B) - 1)],
)
w = wall_line()
_, dw = street(w[:, 0], w[:, 1])
ok(
    "wall never enters the street",
    (np.abs(dw) - D("wall_base") / 2).min() > EDGE,
    round(float((np.abs(dw) - D("wall_base") / 2 - EDGE).min()), 2),
)
i = np.gradient(surface(np.full(400, 0.0), np.linspace(Y0 - 8, YB - R, 400)))
X, Y = np.meshgrid(np.linspace(-14, 10, 200), np.linspace(-10, 22, 260))
j = ground(X, Y)
vis = ~((X < SHOP["xf"]) & (Y < SHOP["y1"]))
jmp = np.abs(np.diff(j, axis=0))[vis[1:] & vis[:-1]].max()
ok("no cliffs in the ground outside buildings", jmp < 0.2, round(float(jmp), 3))
import json, os
from kit.mesh import OUT

json.dump(dict(deck=SHOP["deck"]), open(os.path.join(OUT, "levels.json"), "w"))
sys.exit(1 if bad else 0)
