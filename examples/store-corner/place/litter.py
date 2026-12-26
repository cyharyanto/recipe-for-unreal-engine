"""What blows in and never quite gets swept: dry leaves, twigs, straw and grit, gathered where wind and water leave them."""

import math

import numpy as np

from kit.mesh import Mesh, write_manifest
from kit.parts import SEED, batch, beam, noise, tiltrot, yaw
from layout import EDGE, HALF, SHOP, street, surface

rng = np.random.default_rng(SEED + 60)
q = SHOP
F = q["deck"]


def leaves(m, c, size):
    """Dry leaves that lie on the points c, curled and folded, each with an underside."""
    n = len(c)
    u = np.linspace(-1, 1, 6)
    w = np.sqrt(np.clip(1 - u**2, 0, 1)) * (1 - 0.25 * u) * 0.3 + 0.012
    F = np.array([t for a in range(0, 10, 2) for t in ((a, a + 2, a + 3), (a, a + 3, a + 1))])
    base = np.array([[(x, s * y, 0) for s in (-1, 1)] for x, y in zip(u, w)]).reshape(-1, 3)
    an = rng.uniform(0, 6.283, n)
    cu = rng.normal(0.18, 0.22, (n, 1))
    fold = rng.uniform(0.0, 0.5, (n, 1))
    B = np.broadcast_to(base, (n, 12, 3)).copy()
    B[..., 2] = cu * base[None, :, 0] ** 2 + fold * np.abs(base[None, :, 1])
    B *= size[:, None, None] / 2
    B = np.einsum("nij,nvj->nvi", yaw(an) @ tiltrot(rng, n, 0.16), B)
    B[..., 2] -= B[..., 2].min(1, keepdims=True)
    V = B + c[:, None] + [0, 0, 0.0012]
    V = np.concatenate([V, V - [0, 0, 0.0006]], 1)
    C = np.zeros((n, 24, 4))
    C[..., 0] = rng.uniform(0, 1, (n, 1))
    C[..., 1] = rng.uniform(0, 0.8, (n, 1))
    uv = V[..., :2] * 2
    batch(m, "DryLeaf", V, np.r_[F, F[:, ::-1] + 12], uv, C)


def leaves_in_channels(m):
    """Against the deck, under the wall, in the lee of the step; almost none in the wheel tracks."""
    n = 9000
    x, y = rng.uniform(-9, 2.6, n), rng.uniform(-3, 13.2, n)
    s, d = street(x, y)
    a = np.abs(d)
    p = 0.02 + 0.55 * np.exp(-(((a - HALF - 0.16) / 0.13) ** 2)) * (0.4 + 0.8 * (noise(np.c_[x, y], 1.2, 161) > 0))
    k = (a < EDGE + 0.1) & (rng.random(n) < p) & ~((x < q["xd"]) & (y < q["y1"]))
    x, y = x[k], y[k]
    leaves(m, np.c_[x, y, surface(x, y) + 0.002], np.exp(rng.normal(-3.35, 0.3, len(x))))


def leaves_on_deck(m):
    n = 170
    y = rng.uniform(q["y0"] + 0.1, q["y1"] - 0.1, n)
    x = np.where(rng.random(n) < 0.7, q["xf"] + 0.02 + np.abs(rng.normal(0, 0.09, n)), rng.uniform(q["xf"], q["xd"], n))
    leaves(m, np.c_[x, y, np.full(n, F + 0.001)], np.exp(rng.normal(-3.4, 0.3, n)))


def twigs(m):
    for _ in range(150):
        rng.random()  # unused, and kept so that every twig lies where it lay
        x, y = rng.uniform(-9, 2.6), rng.uniform(-3, 13.2)
        _, d = street(x, y)
        a = abs(float(d))
        if not (HALF - 0.3 < a < EDGE + 0.3) or (x < q["xd"] + 0.1 and y < q["y1"] + 0.1):
            continue
        L = np.exp(rng.normal(-2.5, 0.5))
        t = rng.uniform(0, 6.283)
        z = float(surface(x, y)) + 0.006
        beam(
            m,
            "Twig",
            (x, y, z),
            (x + L * math.cos(t), y + L * math.sin(t), z + rng.uniform(0, 0.01)),
            0.005,
            0.004,
            5,
            bev=0.001,
            wob=0.012,
            seg=0.03,
            dirt=0.3,
        )


def straw(m):
    """Dropped by the store door and round the crate on the verandah."""
    for cx, cy, z, sd, k in ((1.75, 1.0, None, 0.3, 120), (-3.2, 2.4, F, 0.22, 70)):
        for _ in range(k):
            x, y = cx + rng.normal(0, sd), cy + rng.normal(0, sd * 1.5)
            L = rng.uniform(0.04, 0.16)
            t = rng.uniform(0, 6.283)
            zz = (float(surface(x, y)) if z is None else z) + 0.003
            beam(
                m,
                "Straw",
                (x, y, zz),
                (x + L * math.cos(t), y + L * math.sin(t), zz + rng.uniform(0, 0.006)),
                0.0025,
                0.0016,
                6,
                bev=0.0005,
                seg=0.05,
            )


if __name__ == "__main__":
    litter = Mesh("CN_Litter")
    for drop in (leaves_in_channels, leaves_on_deck, twigs, straw):
        drop(litter)
    write_manifest("litter", litter)
