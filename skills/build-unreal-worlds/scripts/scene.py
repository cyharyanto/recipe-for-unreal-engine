"""Helpers with which an agent writes the checks of its own world. They measure the finished level, and judge nothing.

Only whoever builds a world knows what the person meant: what may hang free, what has to move, how close is too close. So the
checks are code in the world folder, scene_checks.py, and this is what they are made of:

  from scene import check

  @check("traffic")                                  # the line of intent.json that it looks after
  def cars_have_a_free_way(scene):
      for car in scene.all("Car *"):
          for hit in scene.on_the_way(car, scene.all("Planter *", "Post *")):
              if hit.depth > scene.notices(hit.where):
                  yield scene.finding(f"runs into {hit.other.name} by {hit.depth:.2f} m", car, hit.second, hit.where)

Everything is computed from shapes, places and times; nothing is rendered. Lengths are metres, times are seconds of the film.
What counts as a small length follows from the viewer of intent.json and from how near the film brings them: an ant sees a gap
that a person does not, and nobody sees a finger's width on a far hill.
scene_check.py runs the checks, and then breaks the scene in secret to see whether they notice.
"""

import dataclasses
import fnmatch
import itertools
import json

import numpy as np
from scipy.spatial import cKDTree

from intent import GROWN_UP
from joins import TOLERANCE, measure_gap
from kit.surfaces import bounds, pieces_in_box, scatter_points, triangle_areas
from microscope import group_linked, is_inside, is_solid

# Inside, lengths are in the viewer's own size: 1 is a metre for a grown-up, and less for an ant.
STRIDE = 0.05  # how far a mover goes between two looks, so that no post is stepped over
LOOKS = 12  # at most, at one meeting of two things
POINTS = 1500  # on the part of a surface that is near another
SKIN = 0.3 * TOLERANCE  # what is no deeper only lies against the other, as on a floor or at a wall
WAYS_OUT = np.array([w for w in itertools.product((0, 1, -1), repeat=3) if any(w)], float)
WAYS_OUT = WAYS_OUT[np.argsort(np.abs(WAYS_OUT).sum(1), kind="stable")]
WAYS_OUT /= np.linalg.norm(WAYS_OUT, axis=1)[:, None]  # the straight ones first
COPIES = 40  # of one painted plant are read, spread over all
CHECKS = []


def check(line):
    """Marks a function of the world as a check of one line of the intent. It gets the scene, and yields findings."""

    def remember(function):
        CHECKS.append((line, function))
        return function

    return remember


@dataclasses.dataclass(frozen=True)
class Finding:
    text: str
    things: tuple  # names
    second: float
    where: tuple  # metres

    def __str__(self):
        return f"{self.text}, at second {self.second:.1f}, at ({', '.join(f'{x:.4g}' for x in self.where)})"


@dataclasses.dataclass(frozen=True)
class Hit:
    """Two things in one place: how deep, when and where."""

    other: object
    depth: float
    second: float
    where: tuple


class Boxes:
    """Rows of triangles in groups, with the box around each group, so that a question about one spot only looks at what is near it."""

    def __init__(self, lows, highs, group):
        self._order = np.argsort(group, kind="stable")
        self._first = np.r_[0, np.flatnonzero(np.diff(group[self._order])) + 1, len(group)]
        self.lo = np.minimum.reduceat(lows[self._order], self._first[:-1])
        self.hi = np.maximum.reduceat(highs[self._order], self._first[:-1])

    def rows(self, i):
        return self._order[self._first[i] : self._first[i + 1]]

    def near(self, lo, hi):
        """The numbers of the groups that reach into a box."""
        return np.flatnonzero(((self.lo <= hi) & (self.hi >= lo)).all(1))


class Shape:
    """The triangles of one mesh in its own space, and its closed shells."""

    def __init__(self, tris):
        self.tris = tris
        self.lo, self.hi = bounds(tris)
        points = tris.reshape(-1, 3)
        low = points[points[:, 2] <= self.lo[2] + 0.1 * (self.hi[2] - self.lo[2])]
        self.foot = np.r_[low[:, :2].mean(0), self.lo[2]]  # a scan can have its pivot far beside itself
        self._lows, self._highs = tris.min(1), tris.max(1)
        side = max(np.max(self.hi - self.lo) / 64, 1e-9)
        cells = (((self._lows + self._highs) / 2 - self.lo) / side).astype(np.int64)
        self._blocks = Boxes(self._lows, self._highs, (cells[:, 0] * 65 + cells[:, 1]) * 65 + cells[:, 2])
        self._shells, self._solid = None, {}

    def near(self, lo, hi):
        """Its triangles that reach into a box in its own space."""
        rows = [self._blocks.rows(i) for i in self._blocks.near(lo, hi)]
        if not rows:
            return self.tris[:0]
        rows = np.concatenate(rows)
        return self.tris[rows[((self._highs[rows] >= lo) & (self._lows[rows] <= hi)).all(1)]]

    def solids_near(self, lo, hi):
        """Its closed shells that reach into a box: a wall has thousands of stones, and only those near a question are looked at."""
        for i in self._all_shells().near(lo, hi):
            if i not in self._solid:
                rows = self._shells.rows(i)
                self._solid[i] = self.tris[rows] if is_solid(self.tris[rows], self._corners[rows]) else None
            if self._solid[i] is not None:
                yield self._solid[i], self._shells.lo[i], self._shells.hi[i]

    def shells(self):
        """The triangles of each part that hangs together, the largest part first."""
        found = self._all_shells()
        order = np.argsort(-np.linalg.norm(found.hi - found.lo, axis=1), kind="stable")
        return [self.tris[found.rows(i)] for i in order]

    def _all_shells(self):
        if self._shells is None:
            self._corners = np.unique(np.round(self.tris.reshape(-1, 3) * 1e5).astype(np.int64), axis=0, return_inverse=True)[1]
            self._corners = self._corners.reshape(-1, 3)
            links = np.r_[self._corners[:, :2], self._corners[:, 1:]]
            self._shells = Boxes(self._lows, self._highs, group_linked(links, self._corners.max() + 1)[self._corners[:, 0]])
        return self._shells


class Thing:
    """Something in the level. name: its label. mesh: the asset. painted: one copy of many, such as a plant. moves: does its place
    change? stirs: how far its material moves its surface, in metres, as leaves in a wind. runs: does its material change with time, as on
    water or a screen? Nothing of the four means that it looks frozen."""

    def __init__(self, name, shape, places, mesh="", painted=False, stirs=0.0, runs=False, joints=None, scale=1.0):
        self.name, self.shape, self.places, self.mesh, self.painted = name, shape, places, mesh, painted
        self.stirs, self.runs, self.joints, self._scale = stirs, runs, joints or {}, scale
        self.moves, self._boxes, self._parts = len(places) > 1, {}, None

    def changed(self, **new):
        """The same thing with something else about it. The scene is broken in this way to try the checks."""
        kept = {name: getattr(self, name) for name in ("name", "shape", "places", "mesh", "painted", "stirs", "runs", "joints")}
        return Thing(**{**kept, "scale": self._scale, **new})

    @property
    def parts(self):
        """The parts of its model that do not hang together, as things of their own, the largest first: a sign, its pole, its bolts."""
        if self._parts is None:
            found = self.shape.shells()
            self._parts = [self.changed(name=f"{self.name}#{i}", shape=Shape(tris)) for i, tris in enumerate(found)]
        return self._parts

    @property
    def is_frozen(self):
        """Does nothing about it change, neither its place, nor a joint, nor its surface?"""
        limbs = any(way != way[:1] * len(way) for way in self.joints.values())
        return not (self.moves or limbs or self.stirs or self.runs)

    @property
    def size(self):
        """Its extent along x, y and z at the start, in metres."""
        lo, hi = self._box(0)
        return tuple((hi - lo) * self._scale)

    def _at(self, moment):
        """Its place at a moment, which may lie between two readings."""
        if not self.moves:
            return self.places[0]
        i = min(int(moment), len(self.places) - 2)
        return between(self.places[i], self.places[i + 1], moment - i)

    def _near(self, moment, lo, hi):
        """Its triangles around a box at a moment. Only those are moved to their place, because a shape can have very many."""
        place = self._at(moment)
        corners = as_seen_from(place, corners_of(lo, hi))
        return put(place, self.shape.near(corners.min(0), corners.max(0)).reshape(-1, 3)).reshape(-1, 3, 3)

    def _box(self, moment):
        moment = moment if self.moves else 0
        if moment not in self._boxes:
            there = put(self._at(moment), corners_of(self.shape.lo, self.shape.hi))
            self._boxes[moment] = there.min(0), there.max(0)
        return self._boxes[moment]


def corners_of(lo, hi):
    return np.stack(np.meshgrid(*zip(lo, hi), indexing="ij"), -1).reshape(-1, 3)


def between(one, other, part):
    """A place on the way from one to another. The turn goes the short way round."""
    turn = other[3:7] if one[3:7] @ other[3:7] >= 0 else -other[3:7]
    mixed = one * (1 - part) + np.r_[other[:3], turn, other[7:]] * part
    mixed[3:7] /= np.linalg.norm(mixed[3:7])
    return mixed


def turn_matrix(q):
    x, y, z, w = q
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


def put(place, points):
    """Points of a shape at a place: made larger, turned and moved, as Unreal does it."""
    return (points * place[7:]) @ turn_matrix(place[3:7]).T + place[:3]


def as_seen_from(place, points):
    """The other way round: points of the world in the space of a shape."""
    return ((points - place[:3]) @ turn_matrix(place[3:7])) / place[7:]


class Scene:
    """The finished level, for as long as the film runs."""

    def __init__(self, things, seconds, viewer, unread=(), eyes=()):
        self.things, self.seconds, self.viewer, self.unread = list(things), list(seconds), viewer, list(unread)
        self.eyes = [tuple(place) for place in eyes]  # where the film's camera is, for each of the seconds
        self.looked = set()  # names of what a check has asked for, so that one which looked at nothing is found out
        self._scale = viewer.scale
        self._known = {}  # what was measured between two things that have not changed since

    @classmethod
    def read(cls, folder, viewer):
        """From what editor/scene_export.py wrote."""
        told = json.loads((folder / "scene.json").read_text(encoding="utf-8"))
        shapes, things = {}, []
        for entry in told["things"]:
            if entry["shape"] not in shapes:
                shapes[entry["shape"]] = read_shape(folder / entry["shape"], viewer.scale)
            about = dict(shape=shapes[entry["shape"]], mesh=entry["mesh"], stirs=entry["stirs"], runs=entry["runs"], scale=viewer.scale)
            places = np.array(entry.get("copies") or entry["places"], float)
            places[:, :3] /= viewer.scale
            if entry.get("copies"):
                for i in np.unique(np.linspace(0, len(places) - 1, min(COPIES, len(places))).astype(int)):
                    things.append(
                        Thing(f"{entry['name'].split('/')[0]}/{entry['mesh']} {i}", places=places[i : i + 1], painted=True, **about)
                    )
            else:
                things.append(Thing(entry["name"], places=places, joints=entry["joints"], **about))
        return cls(things, told["moments"], viewer, told["unread"], told["eyes"])

    def but(self, things):
        """The same scene with other things in it. What was measured between the things that stay is kept."""
        other = Scene(things, self.seconds, self.viewer, self.unread, self.eyes)
        other._known = self._known
        return other

    # Choosing

    def all(self, *patterns, but=()):
        """The things whose name or mesh fits one of the patterns, or all of them. A pattern that fits nothing is an error, because a
        check that looks at nothing passes always."""
        found = {}
        for pattern in patterns or ("*",):
            fitting = [t for t in self.things if fnmatch.fnmatch(t.name, pattern) or fnmatch.fnmatch(t.mesh, pattern)]
            if not fitting:
                raise LookupError(f"Nothing in the scene is called {pattern!r}.")
            found |= {id(t): t for t in fitting}
        chosen = [t for t in found.values() if not any(fnmatch.fnmatch(t.name, p) or fnmatch.fnmatch(t.mesh, p) for p in but)]
        self.looked |= {t.name for t in chosen}
        return chosen

    def notices(self, where=None):
        """The smallest gap or overlap that this viewer sees at a place, in metres. It grows with the distance from which the film
        shows the place at best. Without a film or a place, it is what they see as near as they come to anything."""
        if where is None or not self.eyes:
            return self.viewer.notices
        return self._notices_in(where, where)

    def nearest(self, thing, second=0.0):
        """How near the film comes to a thing that stands there at a time, in metres. Without a film, as near as the viewer ever does."""
        return self._nearest_to(*self.box(thing, second)) if self.eyes else self.viewer.scale * GROWN_UP

    def _nearest_to(self, lo, hi):
        eyes = np.array(self.eyes)
        return float(np.linalg.norm(np.maximum(np.maximum(lo - eyes, eyes - hi), 0), axis=1).min())

    def _notices_in(self, lo, hi):
        return self.viewer.notices * max(1.0, self._nearest_to(lo, hi) / (self.viewer.scale * GROWN_UP))

    def finding(self, text, things, second=0.0, where=None):
        things = [things] if isinstance(things, Thing) else list(things)
        where = self.place(things[0], second) if where is None and things else where
        return Finding(f"{' and '.join(t.name for t in things)} {text}", tuple(t.name for t in things), second, tuple(where or (0, 0, 0)))

    # Where things are

    def place(self, thing, second=0.0):
        """The middle of a thing, in metres."""
        return tuple(np.mean(thing._box(self._moment(second)), axis=0) * self._scale)

    def pivot(self, thing, second=0.0):
        """Where the zero of its model stands, in metres. A model that was made in its place has it where the level has its own."""
        return tuple(thing._at(self._moment(second))[:3] * self._scale)

    def box(self, thing, second=0.0):
        """Its lowest and highest corner, in metres."""
        lo, hi = thing._box(self._moment(second))
        return tuple(lo * self._scale), tuple(hi * self._scale)

    def speeds(self, thing):
        """Metres a second between every two readings. Zeros for what stands still."""
        middles = np.array([self.place(thing, second) for second in self.seconds])
        return np.linalg.norm(np.diff(middles, axis=0), axis=1) / np.diff(self.seconds)

    def joint(self, thing, name, second=0.0):
        """Where a joint of a person or an animal is, in metres. scene_check.py read has to be told which joints are wanted."""
        way = np.array(thing.joints[name])
        return tuple(np.interp(second, self.seconds, way[:, axis]) for axis in range(3))

    # Whether a thing can do what it is for

    def turned_to(self, thing, where, axis="x", second=0.0):
        """By how many degrees, seen from above, a thing looks past a place. axis: the side of its model that is its front, such as "-y"."""
        moment = self._moment(second)
        front = turn_matrix(thing._at(moment)[3:7])[:, "xyz".index(axis[-1])] * (-1 if axis[0] == "-" else 1)
        toward = np.array(where) - self.place(thing, second)
        angle = np.arctan2(toward[1], toward[0]) - np.arctan2(front[1], front[0])
        return float(abs((np.degrees(angle) + 180) % 360 - 180))

    def seen_from(self, eye, thing, among=(), second=0.0):
        """How much of the side of a thing that is turned to an eye can be seen from there, from 0 to 1. among: what may stand before it.
        For what stands before a part of the same model, such as the pole of a sign, give the other parts."""
        moment, eye = self._moment(second), np.array(eye, float) / self._scale
        points, facing = look_near(thing, moment, *thing._box(moment))
        points = points[((eye - points) * facing).sum(1) > 0]
        if not len(points):
            return 0.0
        points = points[np.linspace(0, len(points) - 1, min(len(points), 300)).astype(int)]
        lo, hi = np.minimum(points.min(0), eye), np.maximum(points.max(0), eye)
        ends, free = eye + (points - eye) * (1 - 1e-4), np.ones(len(points), bool)
        for other in among:
            its_lo, its_hi = other._box(moment)
            if other is not thing and (its_lo <= hi).all() and (its_hi >= lo).all():
                free &= ~np.isfinite(meets(np.broadcast_to(eye, points.shape), ends, other._near(moment, lo, hi)))
        return float(free.mean())

    def below(self, where, among, second=0.0):
        """How far a place is above the next thing under it, in metres, or infinity. For a foot, a wheel or a lamp."""
        moment, start = self._moment(second), np.array(where, float) / self._scale + (0, 0, TOLERANCE)
        lows = [other._box(moment)[0][2] for other in among]
        end = np.r_[start[:2], min([start[2] - TOLERANCE, *lows]) - TOLERANCE]
        met = min((meets(start[None], end[None], other._near(moment, end, start))[0] for other in among), default=np.inf)
        return float((met * (start[2] - end[2]) - TOLERANCE) * self._scale)

    # How two things lie to each other

    def overlap(self, one, other, second=0.0):
        """How deep two things are in each other: how far they would have to be pulled apart. A Hit with depth 0 when they are not."""
        moment = self._moment(second)
        depth, where = self._share_place(one, other, moment)
        depth = self._pull_apart(one, other, moment, depth)
        return Hit(other, depth * self._scale, second, tuple(where * self._scale) if where is not None else self.place(one, second))

    def touch(self, one, other, second=0.0, give=None):
        """Do they meet, with a gap that nobody sees? For a painted plant that is asked of its foot, because
        its leaves touch much that does not hold it."""
        moment = self._moment(second)
        if give is None:  # they meet in both of their boxes, so it is at least as far away as the farther one
            give = max(self._notices_in(*self.box(thing, second)) for thing in (one, other)) if self.eyes else self.viewer.notices
        give = give / self._scale
        key = ("touch", id(one), id(other), moment, give)
        if key not in self._known:
            self._known[key] = one, other, touch(one, other, moment, give)
        return self._known[key][2]

    def near(self, things, others=None, second=0.0):
        """Pairs whose boxes meet at a moment: the only ones for which overlap or touch can be true."""
        moment, same = self._moment(second), others is None
        others = things if same else others
        lo, hi = boxes_of(others, moment)
        far = 20 * TOLERANCE  # wider than any gap that touch forgives on a far hill
        for i, thing in enumerate(things):
            my_lo, my_hi = thing._box(moment)
            for k in np.flatnonzero(((lo <= my_hi + far) & (hi >= my_lo - far)).all(1)):
                if others[k] is not thing and (not same or k > i):
                    yield thing, others[k]

    def held(self, by, among, second=0.0):
        """Which of these things hang together with what carries them, by a chain of contacts. Returns (held, loose)."""
        solid = [*by, *(t for t in among if not t.painted and t not in by)]
        links = [(solid.index(a), solid.index(b)) for a, b in self.near(solid, second=second) if self.touch(a, b, second)]
        group = group_linked(np.array(links, int).reshape(-1, 2), len(solid))
        carried = {group[i] for i in range(len(by))}
        firm = [t for t, g in zip(solid, group) if g in carried]
        plants = [t for t in among if t.painted]
        rooted = {id(a) for a, b in self.near(plants, firm, second) if self.touch(a, b, second)} if plants else set()
        known = {id(t) for t in firm} | rooted
        return [t for t in among if id(t) in known], [t for t in among if id(t) not in known]

    def buried(self, thing, ground, second=0.0):
        """Is all of a thing inside another, so that nobody sees it?"""
        moment = self._moment(second)
        key = ("buried", id(thing), id(ground), moment)
        if key not in self._known:
            points = look_near(thing, moment, *thing._box(moment))[0]
            self._known[key] = thing, ground, bool(len(points)) and bool(inside_of(ground, moment, points)[0].all())
        return self._known[key][2]

    def on_the_way(self, mover, others):
        """Where a mover is deepest in each of the others, at any time. It is followed in steps shorter than the thinnest post."""
        for k, moments in self._meetings(mover, others).items():
            some = [moments[i] for i in np.unique(np.linspace(0, len(moments) - 1, min(LOOKS, len(moments))).astype(int))]
            depth, where, moment = max(((*self._share_place(mover, others[k], m), m) for m in some), key=lambda x: x[0])
            if depth:
                depth = self._pull_apart(mover, others[k], moment, depth)
                yield Hit(others[k], depth * self._scale, self._second(moment), tuple(where * self._scale))

    # Inside

    def _moment(self, second):
        return float(np.interp(second, self.seconds, range(len(self.seconds))))

    def _second(self, moment):
        return float(np.interp(moment, range(len(self.seconds)), self.seconds))

    def _share_place(self, one, other, moment):
        key = ("overlap", id(one), id(other), moment)
        if key not in self._known:  # the things are kept beside the answer, so that no other gets their number
            self._known[key] = one, other, share_place(one, other, moment)
        return self._known[key][2]

    def _pull_apart(self, one, other, moment, depth):
        key = ("apart", id(one), id(other), moment)
        if key not in self._known:
            self._known[key] = one, other, pull_apart(one, other, moment, depth)
        return self._known[key][2]

    def _meetings(self, mover, others):
        """{number of another thing: the moments at which their boxes meet}"""
        key = ("steps", id(mover))
        if key not in self._known:
            moments = [0.0]
            for i in range(len(self.seconds) - 1 if mover.moves else 0):
                way = max(np.abs(np.subtract(a, b)).max() for a, b in zip(mover._box(i), mover._box(i + 1)))
                steps = max(1, int(np.ceil(way / STRIDE)))
                moments += [i + (k + 1) / steps for k in range(steps)]
            self._known[key] = mover, [(m, *mover._box(m)) for m in moments]
        still = [k for k, other in enumerate(others) if not other.moves and other is not mover]
        moving = [k for k, other in enumerate(others) if other.moves and other is not mover]
        lo, hi = boxes_of([others[k] for k in still], 0)
        met = {}
        for moment, my_lo, my_hi in self._known[key][1]:
            for k in np.flatnonzero(((lo < my_hi) & (hi > my_lo)).all(1)):
                met.setdefault(still[k], []).append(moment)
            for k in moving:
                its_lo, its_hi = others[k]._box(moment)
                if (its_lo < my_hi).all() and (its_hi > my_lo).all():
                    met.setdefault(k, []).append(moment)
        return met


def read_shape(file, scale):
    """Unreal lists the corners of a triangle the other way round than the rest of this file expects. Read as they are, every
    surface would look inwards, and a sign would be judged by its back."""
    raw = np.fromfile(file, np.int32)
    points, triangles = raw[:2]
    corners = raw[2 + 3 * points :].reshape(triangles, 3)[:, ::-1]
    return Shape(raw[2 : 2 + 3 * points].view(np.float32).reshape(-1, 3).astype(float)[corners] / scale)


def boxes_of(things, moment):
    found = np.array([thing._box(moment) for thing in things]).reshape(-1, 2, 3)
    return found[:, 0], found[:, 1]


def look_near(thing, moment, lo, hi):
    """Points on the part of a thing's surface that lies in a box, and the direction in which it faces there."""
    near = pieces_in_box(thing._near(moment, lo, hi), lo, hi, longest=max(np.max(hi - lo) / 8, 0.05))
    area = triangle_areas(near)
    if not area.sum():
        return np.empty((0, 3)), np.empty((0, 3))
    points, on = scatter_points(near, np.ceil(POINTS * area / area.sum()).astype(int))
    keep = np.flatnonzero(((points >= lo) & (points <= hi)).all(1))
    keep = keep[np.linspace(0, len(keep) - 1, min(len(keep), 2 * POINTS)).astype(int)]
    facing = np.cross(near[:, 1] - near[:, 0], near[:, 2] - near[:, 0])[on[keep]]
    return points[keep], facing / np.maximum(np.linalg.norm(facing, axis=1), 1e-12)[:, None]


def inside_of(thing, moment, points):
    """(which points lie inside a closed shell of a thing, whether there is such a shell near them)"""
    own, inside, closed = as_seen_from(thing._at(moment), points), np.zeros(len(points), bool), False
    if len(points):
        for shell, lo, hi in thing.shape.solids_near(own.min(0), own.max(0)):
            closed = True
            within = np.flatnonzero(((own > lo) & (own < hi)).all(1) & ~inside)
            if len(within):
                inside[within] = is_inside(own[within], shell)
    return inside, closed


def share_place(one, other, moment):
    """(how deep, where) two things are in each other at a moment. Nothing deep is (0, None)."""
    (lo1, hi1), (lo2, hi2) = one._box(moment), other._box(moment)
    lo, hi = np.maximum(lo1, lo2), np.minimum(hi1, hi2)
    if (hi < lo).any():
        return 0.0, None
    if one.shape is other.shape and np.allclose([lo1, hi1], [lo2, hi2], atol=TOLERANCE / 10):
        return float((hi - lo).min() / 2), (lo + hi) / 2  # the same thing twice in one place: neither surface is inside the other
    both = [how_deep(a, b, moment, lo - TOLERANCE, hi + TOLERANCE) for a, b in ((one, other), (other, one))]
    return max(both, key=lambda found: found[0])


def how_deep(one, other, moment, lo, hi):
    """How far the surface of one lies inside the other. Inside a closed shell that is told by its walls. A sheet has no inside, so
    one passes through it when it stands out on both sides of the same spot."""
    points, _ = look_near(one, moment, lo, hi)
    inside, closed = inside_of(other, moment, points)
    inside = np.flatnonzero(inside)
    surface, facing = look_near(other, moment, lo - 0.3, hi + 0.3) if len(points) else (points, points)
    if len(inside) and not len(surface):  # deep inside the other, far from its walls
        surface, facing = look_near(other, moment, *other._box(moment))
    if not len(surface):
        return 0.0, None
    away, k = cKDTree(surface).query(points)
    if len(inside):
        return deepest(points[inside], away[inside], other, moment)
    if closed:
        return 0.0, None
    side = ((points - surface[k]) * facing[k]).sum(1)
    beside = np.linalg.norm(points - surface[k] - side[:, None] * facing[k], axis=1)
    over = beside < 0.03  # straight above or below the sheet, and not past its edge
    if not over.any():
        return 0.0, None
    depth = float(min(side[over].max(), -side[over].min()))
    if depth <= 0 or not surfaces_meet(one, other, moment, lo, hi, TOLERANCE):  # above one board and below another is not through
        return 0.0, None
    return depth, points[over][np.abs(side[over]).argmin()]


def pull_apart(one, other, moment, depth):
    """The shortest way that one thing has to go until the two share no space, tried in 26 directions. depth: how deep a point of one
    lies in the other. For hollow things that says little: two barrels halfway in each other share only their thin staves."""
    if depth <= SKIN:
        return depth
    (lo1, hi1), (lo2, hi2) = one._box(moment), other._box(moment)
    lo, hi = np.maximum(lo1, lo2), np.minimum(hi1, hi2)
    end = min((hi1 - lo2).min(), (hi2 - lo1).min())  # so far, and their boxes are apart

    def points_near(far):
        near = [look_near(thing, moment, lo - far, hi + far)[0] for thing in (one, other)]
        return [points[np.linspace(0, len(points) - 1, min(len(points), 600)).astype(int)] for points in near]

    def is_free(way, far, near):
        for points, step, thing in ((near[0], way * far, other), (near[1], -way * far, one)):
            for some in (points[::8] + step, points + step):  # a few of them often show that it is not
                within = some[inside_of(thing, moment, some)[0]][:100]
                if len(within) and (distances(within, thing._near(moment, within.min(0) - SKIN, within.max(0) + SKIN)) > SKIN).any():
                    return False
        return True

    far = depth
    while far < end:
        near = points_near(far)
        way = next((way for way in WAYS_OUT if is_free(way, far, near)), None)
        if way is not None:
            short = max(far / 2, depth)
            for _ in range(4):
                middle = (short + far) / 2
                short, far = (short, middle) if is_free(way, middle, near) else (middle, far)
            return float(far)
        far *= 2
    return float(max(end, depth))


def deepest(points, at_most, thing, moment):
    """(depth, point) of the point that lies farthest from the surface of a thing. at_most: a distance that each one does not exceed.
    With the farthest first, the search ends as soon as no other can be deeper, so few are measured exactly."""
    order, best = np.argsort(-at_most), (0.0, None)
    for some in (order[i : i + 64] for i in range(0, len(order), 64)):
        reach = at_most[some[0]] + 1e-6
        if reach <= best[0]:
            break
        away = distances(points[some], thing._near(moment, points[some].min(0) - reach, points[some].max(0) + reach))
        if away.max() > best[0]:
            best = float(away.max()), points[some[away.argmax()]]
    return best


def distances(points, tris):
    """From each point to the nearest of these triangles, exactly."""
    if len(points) > 1 and len(points) * len(tris) > 1_000_000:  # as many at a time as fit into the memory
        half = len(points) // 2
        return np.r_[distances(points[:half], tris), distances(points[half:], tris)]
    if not len(tris):
        return np.full(len(points), np.inf)
    a, b, c = (tris[None, :, i] - points[:, None] for i in range(3))
    facing = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    length = np.linalg.norm(facing, axis=1)
    over = np.broadcast_to(length > 1e-12, a.shape[:2]).copy()  # is the point straight above or below, and not past one of the sides?
    nearest = np.full(a.shape[:2], np.inf)
    for u, v in ((a, b), (b, c), (c, a)):
        side = v - u
        over &= (np.cross(side, -u) * facing).sum(2) >= 0
        along = np.clip(-(u * side).sum(2) / np.maximum((side * side).sum(2), 1e-18), 0, 1)
        nearest = np.minimum(nearest, np.linalg.norm(u + along[..., None] * side, axis=2))
    flat = np.abs((a * facing).sum(2)) / np.maximum(length, 1e-12)
    return np.where(over, np.minimum(flat, nearest), nearest).min(1)


def is_rooted(plant, ground, moment, give):
    """Does a painted copy grow out of a thing? The surface of that thing has to run through it above its foot."""
    foot = put(plant._at(moment), plant.shape.foot[None])[0]
    low, high = foot - (0, 0, give), np.r_[foot[:2], plant._box(moment)[1][2]]
    return bool(np.isfinite(meets(low[None], high[None], ground._near(moment, low, high))).any())


def meets(starts, ends, tris):
    """For each line from a start to an end, how far along it the first of these triangles lies: 0 to 1, or infinity for none."""
    if len(starts) > 1 and len(starts) * len(tris) > 1_000_000:  # as many at a time as fit into the memory
        half = len(starts) // 2
        return np.r_[meets(starts[:half], ends[:half], tris), meets(starts[half:], ends[half:], tris)]
    if not len(tris):
        return np.full(len(starts), np.inf)
    way, (a, one, two) = (ends - starts)[:, None], (tris[:, 0], tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    across = np.cross(way, two[None])
    size = (across * one).sum(2)
    flat = np.abs(size) < 1e-15
    size = np.where(flat, 1, size)
    from_a = starts[:, None] - a[None]
    u = (across * from_a).sum(2) / size
    turned = np.cross(from_a, one[None])
    v, along = (turned * way).sum(2) / size, (turned * two).sum(2) / size
    met = ~flat & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (along >= 0) & (along <= 1)
    return np.where(met, along, np.inf).min(1)


def touch(one, other, moment, give):
    (lo1, hi1), (lo2, hi2) = one._box(moment), other._box(moment)
    if one.painted != other.painted:
        return is_rooted(one, other, moment, give) if one.painted else is_rooted(other, one, moment, give)
    lo, hi = np.maximum(lo1, lo2) - 2 * give, np.minimum(hi1, hi2) + 2 * give
    if (lo > hi).any():
        return False
    if surfaces_meet(one, other, moment, lo, hi, give):
        return True
    # The surfaces stay apart, so only one that lies wholly inside the other can still be held by it.
    return any(inside_of(b, moment, look_near(a, moment, lo, hi)[0])[0].any() for a, b in ((one, other), (other, one)))


def surfaces_meet(one, other, moment, lo, hi, give):
    """Do two surfaces come this near to each other within a box?"""
    small = 0.15
    mine, its = (pieces_in_box(thing._near(moment, lo, hi), lo, hi, longest=small) for thing in (one, other))
    for _ in range(2):  # only what is near the other can touch it, and measuring closely is dear
        if len(mine) and len(its):
            near = cKDTree(its.mean(1)).query(mine.mean(1), distance_upper_bound=1.2 * small + 2 * give)[0] < np.inf
            mine, its = its, mine[near]
    if not len(mine) or not len(its):
        return False
    some = mine[np.linspace(0, len(mine) - 1, min(len(mine), 40)).astype(int)].mean(1)  # what lies flat on another shows it at once
    if len(its) < 20_000 and (distances(some, its) <= give).any():
        return True
    return measure_gap(mine, its, reach=2 * give) <= give
