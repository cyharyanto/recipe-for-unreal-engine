"""Goes over every part up close, after the place as a whole looks right. It finds what nobody thought of listing:

  floats     a part that touches nothing which is held, with the distance to the nearest thing that is
  goes through   a part that enters a solid and comes out on its other side

  uv run python microscope.py GENERATED_FOLDER [joins.json] [--only CN_Shop,CN_Street]

The grey stand-ins (GB_...) are left out. --only looks at some of the meshes; what they rest on should be among them.

joins.json says what must meet what. The same file may hold "intended": [{"piece": "...", "through": "..."}] for a bolt
that really passes a board, and [{"piece": "...", "floats": "why"}] for a part that really hangs free, such as a star
held by a scan. Every other line of the report is looked at, and ends fixed or on one of these two lists.
"""

import fnmatch
import json
import pathlib
import sys

import joins
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

STEP = 0.005  # metres between sampled points
TOUCH = 0.006  # the size of a cell: parts closer than this touch, and from twice this on they do not
THIN = 0.004  # a solid thinner than this, such as a leaf or a sheet of paper, holds nothing inside
CELL = 0.03  # metres: how near a small part has to be for a large one to be sampled there, and the largest distance that is measured
BLOCK = 0.1  # metres: the blocks in which the points are kept, to find those near a solid quickly
ALONE = 1.0  # square metres: a larger part is sampled only where a small one is near, or another large one
MANY = 200_000  # cells


def shells(tris):
    """Splits a piece into the shells that hang together: a candle, its dish and its flame are three."""
    corners = np.unique(np.round(tris.reshape(-1, 3) * 1e5).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1, 3)
    n = corners.max() + 1
    a, b = np.r_[corners[:, 0], corners[:, 1]], np.r_[corners[:, 1], corners[:, 2]]
    label = connected_components(coo_matrix((np.ones(len(a)), (a, b)), (n, n)), directed=False)[1][corners[:, 0]]
    order = np.argsort(label, kind="stable")
    return [(tris[part], corners[part]) for part in np.split(order, np.flatnonzero(np.diff(label[order])) + 1)]


def solid(tris, corners):
    """Is this shell closed, and thick enough for something to be inside it?"""
    edges = np.sort(np.r_[corners[:, :2], corners[:, 1:], corners[:, [2, 0]]], axis=1)
    if (np.unique(edges, axis=0, return_counts=True)[1] % 2).any():
        return False
    a, b, c = (tris[:, i].astype(float) - tris[0, 0] for i in range(3))
    cross = np.cross(b - a, c - a)
    return 2 * abs((a * np.cross(b, c)).sum() / 6) / max(np.linalg.norm(cross, axis=1).sum() / 2, 1e-12) > THIN


def points(tris, near=None):
    """Points on a surface with the direction that it faces, and only within the cells of `near` when that is given."""
    if near is not None:
        lo, hi = np.floor(tris.min(1) / CELL), np.floor(tris.max(1) / CELL)
        tris = tris[((hi >= near.min(0)) & (lo <= near.max(0))).all(1)]
    a, b, c = (tris[:, i].astype(float) for i in range(3))
    cross = np.cross(b - a, c - a)
    area = np.linalg.norm(cross, axis=1) / 2
    count = np.ceil(area / STEP**2).astype(int)
    i = np.repeat(np.arange(len(tris)), count)
    u, v = np.random.default_rng(1).random((2, len(i)))
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    unit = cross / np.maximum(2 * area, 1e-12)[:, None]
    p = np.r_[a[i] + u[:, None] * (b - a)[i] + v[:, None] * (c - a)[i], a, b, c]
    n = np.r_[unit[i], unit, unit, unit]
    if near is not None:
        keep = np.isin(cell(p, CELL), cell((near + 0.5) * CELL, CELL))
        p, n = p[keep], n[keep]
    if len(p) > 200:  # a finely modelled part needs no more points than a plain one: one for each small patch and direction
        facing = np.abs(n).argmax(1) * 2 + (n[np.arange(len(n)), np.abs(n).argmax(1)] > 0)
        c = np.floor(p / STEP).astype(np.int64)
        c -= c.min(0)  # twenty bits for each direction hold five kilometres
        first = np.unique((((c[:, 0] << 20) + c[:, 1] << 20) + c[:, 2]) * 6 + facing, return_index=True)[1]
        p, n = p[first], n[first]
    return p, n


def cell(p, size):
    q = np.floor(p / size).astype(np.int64) + (1 << 20)
    return (q[:, 0] << 42) + (q[:, 1] << 21) + q[:, 2]


def survey(pieces):
    """All shells with their points: names, triangles, corners, and for each point its place, direction and shell."""
    parts = [(name, *s) for name, tris in pieces.items() for s in shells(tris)]
    area = [np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum() / 2 for _, t, _ in parts]
    small = [i for i, a in enumerate(area) if a <= ALONE]
    got = {i: points(parts[i][1]) for i in small}
    if small:
        occupied = np.unique(np.floor(np.concatenate([got[i][0] for i in small]) / CELL), axis=0)
        around = np.unique(
            (occupied[:, None] + np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)])).reshape(-1, 3), axis=0
        )
    for i, a in enumerate(area):
        if a > ALONE:
            got[i] = points(parts[i][1], around if small else None)
    order = range(len(parts))
    return (
        parts,
        *(np.concatenate([got[i][k] for i in order]) for k in (0, 1)),
        np.repeat(np.arange(len(parts)), [len(got[i][0]) for i in order]),
    )


def contacts(p, owner):
    """Which shells share a small cell of space, or lie in neighbouring ones."""
    c = np.floor(p / TOUCH).astype(np.int64)
    c -= c.min(0) - 1
    key = (c[:, 0] << 42) + (c[:, 1] << 21) + c[:, 2]
    order = np.lexsort((owner, key))
    key, who = key[order], owner[order]
    first = np.r_[True, (key[1:] != key[:-1]) | (who[1:] != who[:-1])]
    key, who = key[first], who[first]
    same = key[1:] == key[:-1]
    links = [np.c_[who[:-1], who[1:]][same]]  # all who share a cell form a chain
    head = np.r_[True, ~same]
    key, who = key[head], who[head]
    for x, y, z in ((x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if (x, y, z) > (0, 0, 0)):
        there = key + (x << 42) + (y << 21) + z
        i = np.minimum(np.searchsorted(key, there), len(key) - 1)
        ok = (key[i] == there) & (who[i] != who)
        links.append(np.unique(np.c_[who[ok], who[i[ok]]], axis=0))
    return np.concatenate(links)


def wide_contacts(parts, pair):
    """Where two large parts meet far from any small one there are no points yet, so these pairs are looked at by themselves."""
    boxes = np.array([(t.min((0, 1)), t.max((0, 1))) for _, t, _ in parts])
    area = [np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum() / 2 for _, t, _ in parts]
    large = [i for i, a in enumerate(area) if a > ALONE]
    links = coo_matrix((np.ones(len(pair), bool), (pair[:, 0], pair[:, 1])), (len(parts), len(parts)))
    group = connected_components(links, directed=False)[1]
    found = []
    for k, i in enumerate(large):
        for j in large[k + 1 :]:
            lo, hi = np.maximum(boxes[i][0], boxes[j][0]) - TOUCH, np.minimum(boxes[i][1], boxes[j][1]) + TOUCH
            if group[i] == group[j] or (lo > hi).any():
                continue
            cells = [np.arange(a, b + 1) for a, b in zip(np.floor(lo / CELL), np.floor(hi / CELL))]
            if np.prod([float(len(c)) for c in cells]) > MANY:  # a room full of cells: only those that the thinner part passes
                own = points(parts[i][1] if area[i] < area[j] else parts[j][1])[0]
                near = np.unique(np.floor(own[((own >= lo) & (own <= hi)).all(1)] / CELL), axis=0)
            else:
                near = np.stack(np.meshgrid(*cells, indexing="ij"), -1).reshape(-1, 3)
            if not len(near):
                continue
            one, other = points(parts[i][1], near)[0], points(parts[j][1], near)[0]
            if len(one) and len(other) and np.isfinite(cKDTree(one).query(other, distance_upper_bound=TOUCH, workers=-1)[0]).any():
                found.append((i, j))
                group[group == group[j]] = group[i]
    return np.array(found, int).reshape(-1, 2)


def floating(parts, p, owner):
    """What no chain of contacts joins to the largest group: names, how many, the largest distance, and where that is."""
    pair = contacts(p, owner)
    pair = np.r_[pair, wide_contacts(parts, pair)]
    group = connected_components(
        coo_matrix((np.ones(len(pair), bool), (pair[:, 0], pair[:, 1])), (len(parts), len(parts))), directed=False
    )[1]
    size = np.bincount(group, [np.linalg.norm(np.ptp(t.reshape(-1, 3), axis=0)) for _, t, _ in parts])
    held = group == size.argmax()
    if held.all():
        return []
    names = {}
    for i in np.flatnonzero(~held):
        names.setdefault(group[i], set()).add(parts[i][0])
    loose = np.flatnonzero(~held[owner])
    away = np.minimum(cKDTree(p[held[owner]]).query(p[loose], distance_upper_bound=CELL, workers=-1)[0], CELL)
    mine = group[owner[loose]]
    order = np.lexsort((away, mine))  # the nearest point of every group comes first
    first = order[np.r_[True, np.diff(mine[order]) > 0]]
    kinds = {}  # many loose leaves of one garland are one finding
    for i in first:
        kinds.setdefault(tuple(sorted(names[mine[i]])), []).append((float(away[i]), p[loose[i]]))
    return sorted(((who, len(every), *max(every, key=lambda x: x[0])) for who, every in kinds.items()), key=lambda x: -x[2])


def through(parts, p, n, owner):
    """Pairs in which a part of one piece enters a solid of another piece and comes out on the other side."""
    c = np.floor(p / BLOCK).astype(np.int64)
    c -= c.min(0)
    key = (c[:, 0] << 42) + (c[:, 1] << 21) + c[:, 2]
    order = np.argsort(key, kind="stable")  # the points block by block, so that a solid only looks at the blocks it reaches
    first = np.flatnonzero(np.r_[True, np.diff(key[order]) != 0])
    last = np.r_[first[1:], len(key)]
    blocks = np.floor(p[order[first]] / BLOCK) * BLOCK
    found = {}
    start = np.r_[0, np.cumsum(np.bincount(owner, minlength=len(parts)))]
    for i, (name, tris, corners) in enumerate(parts):
        lo, hi = tris.min((0, 1)), tris.max((0, 1))
        if not solid(tris, corners):
            continue
        mine = slice(start[i], start[i + 1])
        if start[i] == start[i + 1]:
            continue
        reached = np.flatnonzero(((blocks < hi) & (blocks + BLOCK > lo)).all(1))
        if not len(reached):
            continue
        near = np.concatenate([order[first[b] : last[b]] for b in reached])
        near = near[((p[near] > lo) & (p[near] < hi)).all(1)]
        near = near[owner[near] != i]
        if not len(near):
            continue
        tree = cKDTree(p[mine])
        away, k = tree.query(p[near], distance_upper_bound=0.2, workers=-1)
        ok = np.isfinite(away)
        near, k = near[ok], k[ok]
        sign = 1 if volume(tris) > 0 else -1
        depth = -sign * ((p[near] - p[mine][k]) * n[mine][k]).sum(1)
        inside = near[depth > 0.002]
        if not len(inside):
            continue
        solid_points = tris.reshape(-1, 3).astype(float)
        middle = (solid_points.min(0) + solid_points.max(0)) / 2
        axis = np.linalg.svd(solid_points[:: max(1, len(solid_points) // 4000)] - middle, full_matrices=False)[2][
            2
        ]  # through its thickness
        reach = np.abs((solid_points - middle) @ axis).max()
        for j in np.unique(owner[inside]):
            if parts[j][0] == name:
                continue
            its = p[start[j] : start[j + 1]]
            side = (its - middle) @ axis
            where = p[inside[owner[inside] == j]]
            close = np.linalg.norm(its - where.mean(0), axis=1) < 2 * reach + 0.06
            across = close & (np.abs(side) < max(0.004, reach / 2))  # where it crosses the middle of the solid
            hidden = np.isin(np.flatnonzero(across) + start[j], inside).mean() if across.any() else 0
            both = (side[close] > reach + 0.002).any() and (side[close] < -reach - 0.002).any()
            if both and hidden > 0.8:  # a shelf let into a board is not surrounded by it, and an arm through it is
                found.setdefault((parts[j][0], name), []).append(where.mean(0))
    size = {name: 0.0 for name, _, _ in parts}
    for name, tris, _ in parts:
        size[name] += float(np.linalg.norm(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]), axis=1).sum())
    return {
        (a, b): at for (a, b), at in found.items() if (b, a) not in found or (size[a], a) < (size[b], b)
    }  # the small one goes through the large


def volume(tris):
    a, b, c = (tris[:, i].astype(float) - tris[0, 0] for i in range(3))
    return (a * np.cross(b, c)).sum() / 6


def look(pieces, intended=()):
    """The findings as text, without those that the world calls intended."""
    parts, p, n, owner = survey(pieces)
    fits = lambda name, pattern: fnmatch.fnmatch(name, pattern)
    out = []
    for names, count, away, at in floating(parts, p, owner):
        if not all(any("floats" in r and fits(name, r["piece"]) for r in intended) for name in names):
            how = f"{'at most ' if count > 1 else ''}{away * 1000:.0f} mm" if away < CELL else f"more than {CELL * 1000:.0f} mm"
            places = f" in {count} places," if count > 1 else ","
            out.append(f"{', '.join(names)} floats{places} {how} from anything that is held, at {np.round(at, 2).tolist()}")
    for (one, other), where in through(parts, p, n, owner).items():
        if not any("through" in r and fits(one, r["piece"]) and fits(other, r["through"]) for r in intended):
            times = f" in {len(where)} places, first" if len(where) > 1 else ""
            out.append(f"{one} goes through {other}{times} at {np.round(where[0], 2).tolist()}")
    return out


def load(folder, only=()):
    """The pieces of the finished meshes, or of those that are named."""
    files = {file.name.split(".")[0]: file.name for file in sorted(pathlib.Path(folder).glob("*.pieces.npz"))}
    wanted = only or [mesh for mesh in files if not mesh.startswith("GB_")]
    missing = [mesh for mesh in wanted if mesh not in files]
    if missing or not wanted:
        raise SystemExit(
            f"No {', '.join(missing) or 'finished meshes'} in {folder}. It holds: {', '.join(files) or 'nothing; build the world first'}."
        )
    pieces = {}
    for mesh in wanted:
        for name, tris in joins.load(folder, files[mesh]).items():
            pieces[name] = np.concatenate([pieces[name], tris]) if name in pieces else tris
    return pieces


if __name__ == "__main__":
    arguments, chosen = sys.argv[1:], ()
    if "--only" in arguments:
        at = arguments.index("--only")
        chosen = arguments[at + 1].split(",")
        del arguments[at : at + 2]
    rules = json.load(open(arguments[1], encoding="utf-8")).get("intended", []) if len(arguments) > 1 else []
    all_pieces = load(arguments[0], chosen)
    faults = look(all_pieces, rules)
    print("\n".join("LOOK " + f for f in faults) or f"{len(all_pieces)} pieces: nothing floats and nothing goes through")
    sys.exit(bool(faults))
