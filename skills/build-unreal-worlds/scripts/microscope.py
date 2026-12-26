#!/usr/bin/env python3
# /// script
# dependencies = ["numpy==2.5.5", "scipy==1.18.1"]
# ///
"""Goes over every part up close, after the place as a whole looks right. It finds what nobody thought of listing:

  floats     a part that touches nothing which is held, with the distance to the nearest thing that is
  goes through   a part that enters a solid and comes out on its other side

  uv run microscope.py GENERATED_FOLDER [joins.json] [--only CN_Shop,CN_Street]

The grey stand-ins (GB_...) are left out. --only looks at some of the meshes; what they rest on should be among them.

joins.json says what must meet what. The same file may hold "intended": [{"piece": "...", "through": "..."}] for a bolt
that really passes a board, and [{"piece": "...", "floats": "why"}] for a part that really hangs free, such as a star
held by a scan. Every other line of the report is looked at, and ends fixed or on one of these two lists. When an intent.json
beside joins.json names another viewer than a person on foot, everything is measured in that viewer's size.
"""

import fnmatch
import json
import pathlib
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from command_line import take_option
from intent import Intent
from joins import load_pieces, measure_gap
from kit.surfaces import bounds, pieces_in_box, scatter_points, triangle_areas

STEP = 0.005  # metres between sampled points
TOUCH = 0.006  # the size of a cell: parts closer than this touch, and from twice this on they do not
THIN = 0.004  # a solid thinner than this, such as a leaf or a sheet of paper, holds nothing inside
CELL = 0.03  # metres: how near a small part has to be for a large one to be sampled there, and the largest distance that is measured
BLOCK = 0.1  # metres: the blocks in which the points are kept, to find those near a solid quickly
ALONE = 1.0  # square metres: a larger part is sampled only where a small one is near, or another large one
MANY = 200_000  # cells
FEW = 2000  # points that are enough to see whether one large part passes through another
NEIGHBOURS = np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)])


def group_linked(pairs, count):
    """The number of its group for each of so many things, of which these pairs hang together."""
    links = coo_matrix((np.ones(len(pairs), bool), (pairs[:, 0], pairs[:, 1])), (count, count))
    return connected_components(links, directed=False)[1]


def pack(cells):
    """One whole number for each cell of space, given by three whole numbers from 0 up to two millions."""
    return (cells[:, 0] << 42) + (cells[:, 1] << 21) + cells[:, 2]


class Cells:
    """A set of cells of space, sorted once, so that very many points can ask whether they lie in one of them."""

    def __init__(self, cells):
        self.lowest, self.highest = cells.min(0), cells.max(0)
        self._numbers = np.unique(pack(cells.astype(np.int64) + (1 << 20)))

    def hold(self, points):
        asked = cell_number(points, CELL)
        return self._numbers[np.minimum(np.searchsorted(self._numbers, asked), len(self._numbers) - 1)] == asked


def split_into_shells(tris):
    """Splits a piece into the shells that hang together: a candle, its dish and its flame are three."""
    corners = np.unique(np.round(tris.reshape(-1, 3) * 1e5).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1, 3)
    n = corners.max() + 1
    a, b = np.r_[corners[:, 0], corners[:, 1]], np.r_[corners[:, 1], corners[:, 2]]
    label = group_linked(np.c_[a, b], n)[corners[:, 0]]
    order = np.argsort(label, kind="stable")
    return [(tris[part], corners[part]) for part in np.split(order, np.flatnonzero(np.diff(label[order])) + 1)]


def is_solid(tris, corners):
    """Is this shell closed, and thick enough for something to be inside it?"""
    edges = np.sort(np.r_[corners[:, :2], corners[:, 1:], corners[:, [2, 0]]], axis=1)
    if (np.unique(edges, axis=0, return_counts=True)[1] % 2).any():
        return False
    thickness = 2 * abs(signed_volume(tris)) / max(triangle_areas(tris.astype(float)).sum(), 1e-12)
    return thickness > THIN


def sample_points(tris, near=None):
    """Points on a surface with the direction that it faces, and only within the cells of `near` when that is given."""
    if near is not None:
        lo, hi = np.floor(tris.min(1) / CELL), np.floor(tris.max(1) / CELL)
        tris = tris[((hi >= near.lowest) & (lo <= near.highest)).all(1)]
    tris = tris.astype(float)
    area = triangle_areas(tris)
    p, on = scatter_points(tris, np.ceil(area / STEP**2).astype(int))
    n = (np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]) / np.maximum(2 * area, 1e-12)[:, None])[on]
    if near is not None:
        keep = near.hold(p)
        p, n = p[keep], n[keep]
    if len(p) > 200:  # a finely modelled part needs no more points than a plain one: one for each small patch and direction
        facing = np.abs(n).argmax(1) * 2 + (n[np.arange(len(n)), np.abs(n).argmax(1)] > 0)
        c = np.floor(p / STEP).astype(np.int64)
        c -= c.min(0)  # twenty bits for each direction hold five kilometres
        first = np.unique((((c[:, 0] << 20) + c[:, 1] << 20) + c[:, 2]) * 6 + facing, return_index=True)[1]
        p, n = p[first], n[first]
    return p, n


def cell_number(p, size):
    """One whole number for the cell of space in which each point lies."""
    return pack(np.floor(p / size).astype(np.int64) + (1 << 20))


def survey_shells(pieces):
    """All shells with their points: names, triangles, corners, and for each point its place, direction and shell."""
    parts = [(name, *s) for name, tris in pieces.items() for s in split_into_shells(tris)]
    area = [triangle_areas(t).sum() for _, t, _ in parts]
    small = [i for i, a in enumerate(area) if a <= ALONE]
    got = {i: sample_points(parts[i][1]) for i in small}
    if small:
        cells = np.floor(np.concatenate([got[i][0] for i in small]) / CELL).astype(np.int64)
        occupied = cells[np.unique(pack(cells + (1 << 20)), return_index=True)[1]]
        around = Cells((occupied[:, None] + NEIGHBOURS).reshape(-1, 3))
    for i, a in enumerate(area):
        if a > ALONE:
            got[i] = sample_points(parts[i][1], around if small else None)
    order = range(len(parts))
    return (
        parts,
        *(np.concatenate([got[i][k] for i in order]) for k in (0, 1)),
        np.repeat(np.arange(len(parts)), [len(got[i][0]) for i in order]),
    )


def find_contacts(p, owner):
    """Which shells share a small cell of space, or lie in neighbouring ones."""
    c = np.floor(p / TOUCH).astype(np.int64)
    c -= c.min(0) - 1
    key = pack(c)
    order = np.lexsort((owner, key))
    key, who = key[order], owner[order]
    first = np.r_[True, (key[1:] != key[:-1]) | (who[1:] != who[:-1])]
    key, who = key[first], who[first]
    same = key[1:] == key[:-1]
    links = [np.c_[who[:-1], who[1:]][same]]  # all who share a cell form a chain
    head = np.r_[True, ~same]
    key, who = key[head], who[head]
    for step in pack(NEIGHBOURS[14:]):  # half of the neighbours: the other half looks back
        there = key + step
        i = np.minimum(np.searchsorted(key, there), len(key) - 1)
        ok = (key[i] == there) & (who[i] != who)
        links.append(np.unique(np.c_[who[ok], who[i[ok]]], axis=0))
    return np.concatenate(links)


def find_wide_contacts(parts, pair):
    """Where two large parts meet far from any small one there are no points yet, so these pairs are looked at by themselves."""
    boxes = np.array([bounds(t) for _, t, _ in parts])
    area = [triangle_areas(t).sum() for _, t, _ in parts]
    large = [i for i, a in enumerate(area) if a > ALONE]
    group = group_linked(pair, len(parts))
    found = []
    for k, i in enumerate(large):
        for j in large[k + 1 :]:
            lo, hi = np.maximum(boxes[i][0], boxes[j][0]) - TOUCH, np.minimum(boxes[i][1], boxes[j][1]) + TOUCH
            if group[i] == group[j] or (lo > hi).any():
                continue
            cells = [np.arange(a, b + 1) for a, b in zip(np.floor(lo / CELL), np.floor(hi / CELL))]
            if np.prod([float(len(c)) for c in cells]) > MANY:  # a room full of cells: only those that the thinner part passes
                own = sample_points(parts[i][1] if area[i] < area[j] else parts[j][1])[0]
                near = np.unique(np.floor(own[((own >= lo) & (own <= hi)).all(1)] / CELL), axis=0)
            else:
                near = np.stack(np.meshgrid(*cells, indexing="ij"), -1).reshape(-1, 3)
            if not len(near):
                continue
            near = Cells(near)
            one, other = sample_points(parts[i][1], near)[0], sample_points(parts[j][1], near)[0]
            if len(one) and len(other) and np.isfinite(cKDTree(one).query(other, distance_upper_bound=TOUCH, workers=-1)[0]).any():
                found.append((i, j))
                group[group == group[j]] = group[i]
    return np.array(found, int).reshape(-1, 2)


def find_floating(parts, p, owner):
    """What no chain of contacts joins to the largest group: names, how many, the largest distance, and where that is."""
    pair = find_contacts(p, owner)
    pair = np.r_[pair, find_wide_contacts(parts, pair)]
    group = group_linked(pair, len(parts))
    size = np.bincount(group, [np.linalg.norm(np.ptp(t.reshape(-1, 3), axis=0)) for _, t, _ in parts])
    held = group == size.argmax()
    if held.all():
        return []
    names = {}
    for i in np.flatnonzero(~held):
        names.setdefault(group[i], set()).add(parts[i][0])
    loose = np.flatnonzero(~held[owner])
    away = np.minimum(cKDTree(p[held[owner]]).query(p[loose], distance_upper_bound=CELL, workers=-1)[0], CELL)
    mine, at = group[owner[loose]], p[loose]
    large = [i for i, (_, tris, _) in enumerate(parts) if triangle_areas(tris).sum() > ALONE]  # these have points only near small parts
    for i in (i for i in large if not held[i]):
        gap = min((measure_gap(parts[i][1], parts[j][1], reach=CELL) for j in large if held[j]), default=CELL)
        away, mine, at = np.r_[away, min(gap, CELL)], np.r_[mine, group[i]], np.r_[at, [np.mean(bounds(parts[i][1]), axis=0)]]
    order = np.lexsort((away, mine))  # the nearest point of every group comes first
    first = order[np.r_[True, np.diff(mine[order]) > 0]]
    kinds = {}  # many loose leaves of one garland are one finding
    for i in first:
        kinds.setdefault(tuple(sorted(names[mine[i]])), []).append((float(away[i]), at[i]))
    return sorted(((who, len(every), *max(every, key=lambda x: x[0])) for who, every in kinds.items()), key=lambda x: -x[2])


def find_passing_through(parts, p, n, owner):
    """Pairs in which a part of one piece enters a solid of another piece and comes out on the other side."""
    c = np.floor(p / BLOCK).astype(np.int64)
    c -= c.min(0)
    key = pack(c)
    order = np.argsort(key, kind="stable")  # the points block by block, so that a solid only looks at the blocks it reaches
    first = np.flatnonzero(np.r_[True, np.diff(key[order]) != 0])
    last = np.r_[first[1:], len(key)]
    blocks = np.floor(p[order[first]] / BLOCK) * BLOCK
    found = {}
    start = np.r_[0, np.cumsum(np.bincount(owner, minlength=len(parts)))]
    for i, (name, tris, corners) in enumerate(parts):
        lo, hi = bounds(tris)
        if not is_solid(tris, corners):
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
        sign = 1 if signed_volume(tris) > 0 else -1
        depth = -sign * ((p[near] - p[mine][k]) * n[mine][k]).sum(1)
        inside = near[depth > 0.002]
        if not len(inside):
            continue
        plate = thickness_of(tris)
        for j in np.unique(owner[inside]):
            if parts[j][0] == name:
                continue
            its, where = p[start[j] : start[j + 1]], p[inside[owner[inside] == j]]
            if comes_out_again(its, np.isin(np.arange(start[j], start[j + 1]), inside), where.mean(0), *plate):
                found.setdefault((parts[j][0], name), []).append(where.mean(0))
    for one, other, where in find_large_crossings(parts):
        found.setdefault((one, other), []).append(where)
    size = {name: 0.0 for name, _, _ in parts}
    for name, tris, _ in parts:
        size[name] += float(triangle_areas(tris).sum())
    # When two parts are found in each other, the small one goes through the large.
    return {(a, b): at for (a, b), at in found.items() if (b, a) not in found or (size[a], a) < (size[b], b)}


def find_large_crossings(parts):
    """(name, name of the solid, where) for large parts that go through each other far from any small one, where there are no points."""
    large = [(name, tris, corners, *bounds(tris)) for name, tris, corners in parts if triangle_areas(tris).sum() > ALONE]
    for other, solid, corners, lo, hi in large:
        if not is_solid(solid, corners):
            continue
        plate = thickness_of(solid)
        margin = 2 * plate[2] + 0.06
        for one, tris, _, its_lo, its_hi in large:
            if one == other or (np.maximum(lo, its_lo) > np.minimum(hi, its_hi)).any():
                continue
            near = pieces_in_box(tris.astype(float), lo - margin, hi + margin, longest=max(margin, 0.3))
            area = triangle_areas(near)
            points = scatter_points(near, np.ceil(FEW * area / max(area.sum(), 1e-12)).astype(int))[0]
            within = ((points > lo) & (points < hi)).all(1)
            inside = np.zeros(len(points), bool)
            inside[within] = is_inside(points[within], solid)
            if inside.any() and comes_out_again(points, inside, points[inside].mean(0), *plate):
                yield one, other, points[inside].mean(0)


def is_inside(points, tris):
    """Whether each point lies inside a closed surface: a line from it to far away then leaves through one triangle more than it enters."""
    turn = np.linalg.qr(np.array([[0.31, 0.17, 0.93], [0.88, -0.41, 0.2], [0.1, 0.9, -0.3]]).T)[
        0
    ]  # askew, so that no line runs along an edge
    points, tris = points @ turn, tris.astype(float) @ turn
    crossed = np.zeros(len(points), int)
    workers = -1 if len(points) > 5000 else 1  # for a few points, starting the threads costs more than the work
    for some, reach in by_size(tris):
        near = cKDTree(some[..., :2].mean(1)).query_ball_point(points[:, :2], reach, workers=workers)
        q, k = np.repeat(np.arange(len(points)), [len(n) for n in near]), np.concatenate([*near, []]).astype(int)
        (a, b, c), at = some[k].transpose(1, 0, 2), points[q]
        of_a, of_b, of_c = (
            (v[:, 0] - u[:, 0]) * (at[:, 1] - u[:, 1]) - (v[:, 1] - u[:, 1]) * (at[:, 0] - u[:, 0]) for u, v in ((b, c), (c, a), (a, b))
        )
        area = of_a + of_b + of_c
        met = (np.sign([of_a, of_b, of_c]) == np.sign(area)).all(0) & (area != 0)
        height = (of_a * a[:, 2] + of_b * b[:, 2] + of_c * c[:, 2]) / np.where(area == 0, 1, area)
        crossed += np.bincount(q[met & (height > at[:, 2])], minlength=len(points))
    return crossed % 2 == 1


def by_size(tris):
    """Triangles in groups of like size, each with the farthest that one of its corners lies from its middle, seen from above."""
    reach = np.linalg.norm(tris[..., :2] - tris[..., :2].mean(1, keepdims=True), axis=2).max(1)
    group = np.floor(np.log2(np.maximum(reach, 1e-9)))
    return [(tris[group == g], reach[group == g].max() + 1e-9) for g in np.unique(group)]


def thickness_of(tris):
    """The middle of a solid, the direction through its thickness, and how far it reaches that way from the middle."""
    corners = tris.reshape(-1, 3).astype(float)
    middle = (corners.min(0) + corners.max(0)) / 2
    through = np.linalg.svd(corners[:: max(1, len(corners) // 4000)] - middle, full_matrices=False)[2][2]
    return middle, through, np.abs((corners - middle) @ through).max()


def comes_out_again(its, inside, entry, middle, through, reach):
    """Does a part, given by its points and by which of them are inside a solid, stand out on both sides of it? A shelf that is let
    into a board is not surrounded by the board in the middle, and an arm that passes through it is."""
    side = (its - middle) @ through
    close = np.linalg.norm(its - entry, axis=1) < 2 * reach + 0.06
    crossing = close & (np.abs(side) < max(0.004, reach / 2))
    surrounded = inside[crossing].mean() if crossing.any() else 0
    return surrounded > 0.8 and (side[close] > reach + 0.002).any() and (side[close] < -reach - 0.002).any()


def signed_volume(tris):
    """Negative when the triangles face inwards."""
    a, b, c = (tris[:, i].astype(float) - tris[0, 0] for i in range(3))
    return (a * np.cross(b, c)).sum() / 6


def look_closely(pieces, intended=(), scale=1.0):
    """The findings as text, without those that the world calls intended. scale: of the viewer."""
    pieces = {name: tris / scale for name, tris in pieces.items()} if scale != 1 else pieces
    parts, p, n, owner = survey_shells(pieces)
    out = []
    for names, count, away, at in find_floating(parts, p, owner):
        if not all(any("floats" in r and fnmatch.fnmatch(name, r["piece"]) for r in intended) for name in names):
            how = (
                f"{'at most ' if count > 1 else ''}{away * scale * 1000:.3g} mm"
                if away < CELL
                else f"more than {CELL * scale * 1000:.3g} mm"
            )
            places = f" in {count} places," if count > 1 else ","
            out.append(f"{', '.join(names)} floats{places} {how} from anything that is held, at {place(at, scale)}")
    for (one, other), where in find_passing_through(parts, p, n, owner).items():
        if not any("through" in r and fnmatch.fnmatch(one, r["piece"]) and fnmatch.fnmatch(other, r["through"]) for r in intended):
            times = f" in {len(where)} places, first" if len(where) > 1 else ""
            out.append(f"{one} goes through {other}{times} at {place(where[0], scale)}")
    return out


def place(at, scale):
    return [float(f"{x * scale:.4g}") for x in at]


def load_meshes(folder, only=()):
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
        for name, tris in load_pieces(folder, files[mesh]).items():
            pieces[name] = np.concatenate([pieces[name], tris]) if name in pieces else tris
    return pieces


if __name__ == "__main__":
    only, arguments = take_option(sys.argv[1:], "--only")
    if not arguments or "--help" in arguments:
        sys.exit(__doc__)
    rules = json.load(open(arguments[1], encoding="utf-8")).get("intended", []) if len(arguments) > 1 else []
    viewer = Intent.read(pathlib.Path(arguments[1]).parent if len(arguments) > 1 else ".").viewer
    all_pieces = load_meshes(arguments[0], only.split(",") if only else ())
    faults = look_closely(all_pieces, rules, viewer.scale)
    print("\n".join("LOOK " + f for f in faults) or f"{len(all_pieces)} pieces: nothing floats and nothing goes through")
    sys.exit(bool(faults))
