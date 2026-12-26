#!/usr/bin/env python3
# /// script
# dependencies = ["numpy==2.5.5", "scipy==1.18.1"]
# ///
"""Runs the checks that this world's agent wrote, and tries whether they are any good. Nothing is rendered.

  uv run scene_check.py read [SECONDS [JOINTS]]   reads the finished level from the editor: shapes, places, and the film's time in
                                          such steps; JOINTS, such as "foot_*,head", are followed as well
  uv run scene_check.py run               runs scene_checks.py of the world folder on it
  uv run scene_check.py prove [SEED]      breaks the scene in secret, differently each time, and tells what no check noticed;
                                          a SEED, any whole number, gives the same faults again

Add --project FOLDER. The project has to know its world: ue.py world FOLDER.

What a world means is known to whoever builds it, so its checks are code of its own, made with the helpers in scene.py. What can
be known here is whether that code would notice a fault. So `prove` lifts a thing into the air, pushes one into another, sinks,
enlarges, turns, removes, stops and shifts things, and runs the checks each time. In some worlds one of these is no fault: in space
everything hangs in the air. The world then says so, with the reason:

  RIGHT_HERE = {"hangs in the air": "nothing falls in orbit", "is gone: Star *": "nobody counts the stars"}
"""

import dataclasses
import fnmatch
import importlib.util
import pathlib
import sys
import traceback

import numpy as np
from scipy.spatial import cKDTree

import scene as helpers
from command_line import run_command
from intent import Intent, as_text, last_change, write_result
from project import unreal_path
from scene import Scene, put
from ue import INSIDE, Editor

EACH = 4  # things that are broken in each way


def read(project, seconds="0.2", joints=""):
    names = [name for name in joints.split(",") if name]
    Editor(project).run_file(INSIDE / "scene_export.py", unreal_path(project.scene_copy), str(float(seconds)), *names)


def load_checks(world):
    """(the checks of a world, what it calls right). They are read afresh, so that an edited one is never stale."""
    file = pathlib.Path(world) / "scene_checks.py"
    if not file.exists():
        raise SystemExit(f"This world has no checks yet. Write {file} from its intent.json, with the helpers in scene.py.")
    helpers.CHECKS.clear()
    sys.dont_write_bytecode = True  # the folder holds the facts of the world, and nothing that a program left there
    spec = importlib.util.spec_from_file_location("scene_checks", file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return list(helpers.CHECKS), getattr(module, "RIGHT_HERE", {})


def run_checks(scene, checks):
    """{line of the intent: findings}. A check that stops, or that looked at nothing, is itself a finding."""
    found = {}
    for line, function in checks:
        scene.looked.clear()
        try:
            here = list(function(scene) or ())  # one that only asks whether things are there has nothing to yield
        except LookupError as error:
            here = [scene.finding(f"The check {function.__name__} could not look: {error}", [])]
        except Exception as error:  # a slip in one check must not keep the others from looking
            at = traceback.extract_tb(error.__traceback__)[-1]
            here = [scene.finding(f"The check {function.__name__} broke down, {type(error).__name__}: {error} ({at.name}:{at.lineno})", [])]
        else:
            if not scene.looked:
                here.append(scene.finding(f"The check {function.__name__} looked at nothing", []))
        found.setdefault(line, []).extend(here)
    return found


def find_gaps(intent, checks):
    """Lines that ask for a check of the scene and have none, and checks that belong to no line."""
    wanted = {line["id"] for line in intent.lines if line.get("measured")}
    there = {line for line, _ in checks}
    known = {line["id"] for line in intent.lines}
    out = [f"{name}: this line of the intent has no check in scene_checks.py" for name in sorted(wanted - there)]
    return out + [f"{name}: a check is made for this, and the intent has no such line" for name in sorted(there - known)]


# Ways to break a scene. Each gets the scene, one thing and a source of chance, and returns the things of a broken scene, or None.


def with_places(scene, thing, change):
    places = thing.places.copy()
    change(places)
    return [thing.changed(places=places) if t is thing else t for t in scene.things]


def far_enough(scene, thing):
    """A way that this viewer sees also from where the film passes, in the viewer's own size."""
    return max(1.0, 5 * scene.notices(scene.place(thing)) / scene.viewer.scale)


def lifted(scene, thing, chance):
    way = far_enough(scene, thing) + 0.3 * np.ptp(thing._box(0), axis=0)[2]
    return with_places(scene, thing, lambda p: p.__setitem__((slice(None), 2), p[:, 2] + way))


def sunk(scene, thing, chance):
    way = far_enough(scene, thing) + np.ptp(thing._box(0), axis=0)[2]
    return with_places(scene, thing, lambda p: p.__setitem__((slice(None), 2), p[:, 2] - way))


def pushed_into_another(scene, thing, chance):
    """Its middle goes to a spot on the surface of a thing that it was apart from. The middle of a house would be an empty room."""
    size = lambda t: np.ptp(t._box(0), axis=0).max()
    lo, hi = thing._box(0)
    others = [t for t in scene.things if t is not thing and not t.painted and not t.moves and 0.2 < size(t) / max(size(thing), 0.01) < 50]
    others = [t for t in others if (t._box(0)[0] > hi).any() or (t._box(0)[1] < lo).any()]
    if not others:
        return None
    other = others[chance.integers(len(others))]
    spot = put(other._at(0), other.shape.tris[chance.integers(len(other.shape.tris))].mean(0)[None])[0]
    return with_places(scene, thing, lambda p: p.__setitem__((slice(None), slice(3)), p[:, :3] + spot - (lo + hi) / 2))


def enlarged(scene, thing, chance):
    lo, hi = thing._box(0)
    foot = np.r_[(lo + hi)[:2] / 2, lo[2]]

    def grow(p):
        p[:, :3] = foot + 3 * (p[:, :3] - foot)
        p[:, 7:] *= 3

    return with_places(scene, thing, grow)


def turned(scene, thing, chance):
    """It looks the other way. What looks the same from both sides is no fault, and is left out."""
    if thing.painted:
        return None
    corners = thing._near(0, *thing._box(0)).reshape(-1, 3)
    middle = np.mean(thing._box(0), axis=0)
    some = corners[np.linspace(0, len(corners) - 1, min(len(corners), 500)).astype(int)]
    if cKDTree(corners).query(some * (-1, -1, 1) + middle * (2, 2, 0))[0].max() < 0.05:
        return None

    def turn(p):
        for i, place in enumerate(p):
            place[:2] = 2 * np.mean(thing._box(i), axis=0)[:2] - place[:2]
            x, y, z, w = place[3:7]
            place[3:7] = -y, x, w, -z

    return with_places(scene, thing, turn)


def removed(scene, thing, chance):
    return [t for t in scene.things if t is not thing]


def stopped(scene, thing, chance):
    """Its place, its limbs and its surface stand still."""
    if thing.is_frozen:
        return None
    still = thing.changed(
        places=thing.places[:1], stirs=0.0, runs=False, joints={name: way[:1] * len(way) for name, way in thing.joints.items()}
    )
    return [still if t is thing else t for t in scene.things]


def in_the_way(scene, thing, chance):
    """Something that stood still now stands where a mover comes by."""
    movers = [t for t in scene.things if t.moves and t is not thing]
    if thing.moves or not movers:
        return None
    mover = movers[chance.integers(len(movers))]
    there = np.mean(mover._box(len(mover.places) // 2), axis=0)
    return with_places(scene, thing, lambda p: p.__setitem__((slice(None), slice(3)), p[:, :3] + there - np.mean(thing._box(0), axis=0)))


def jumping(scene, thing, chance):
    """A mover is somewhere else from one moment to the next."""
    if not thing.moves:
        return None
    lo, hi = thing._box(0)
    half = len(thing.places) // 2
    return with_places(scene, thing, lambda p: p.__setitem__((slice(half, None), slice(2)), p[half:, :2] + 5 * (hi - lo)[:2]))


WAYS = {
    "hangs in the air": lifted,
    "has sunk out of sight": sunk,
    "stands inside another thing": pushed_into_another,
    "is three times as large": enlarged,
    "is turned the wrong way": turned,
    "is gone": removed,
    "has stopped": stopped,
    "stands where something comes by": in_the_way,
    "jumps to another place": jumping,
}


@dataclasses.dataclass(frozen=True)
class Trial:
    way: str
    thing: str
    noticed: bool
    reason: str = ""  # why it is right in this world that nobody notices


def is_right_here(way, name, right):
    """The world's own reason why this is no fault, or an empty string."""
    for said, reason in right.items():
        its_way, _, pattern = said.partition(": ")
        if its_way == way and fnmatch.fnmatch(name, pattern or "*"):
            return reason
    return ""


def shuffled(things, chance):
    """All things in an order of chance, one kind after the other, so that ten thousand blades of grass do not hide one bench."""
    turn = {}
    order = []
    for i in chance.permutation(len(things)):
        kind = things[i].painted, things[i].moves
        turn[kind] = turn.get(kind, 0) + 1
        order.append((turn[kind], len(order), things[i]))
    return [thing for *_, thing in sorted(order, key=lambda entry: entry[:2])]


def try_checks(scene, checks, right, each=EACH, seed=None):
    """Breaks the scene in every way, and runs the checks. One thing is changed each time, so any new finding is about that. What has a
    finding already is left alone: when that is broken further, its old finding would read like a new one."""
    unknown = [said for said in right if said.partition(": ")[0] not in WAYS]
    if unknown:
        raise SystemExit(f"RIGHT_HERE names no way to break a scene: {', '.join(unknown)}. The ways: {', '.join(WAYS)}.")
    chance = np.random.default_rng(seed)  # another choice every time, so that nobody writes a check for the choice
    found_before = [f for found in run_checks(scene, checks).values() for f in found]
    before, faulty = {str(f) for f in found_before}, {name for f in found_before for name in f.things}
    sound = [thing for thing in scene.things if thing.name not in faulty]
    trials = []
    for way, spoil in WAYS.items():
        left = each
        for thing in shuffled(sound, chance):
            broken = spoil(scene, thing, chance) if left else None
            if broken is None:
                continue
            left -= 1
            reason = is_right_here(way, thing.name, right)
            after = [f for found in run_checks(scene.but(broken), checks).values() for f in found if str(f) not in before]
            trials.append(Trial(way, thing.name, bool(after), reason))
    return trials


def open_scene(project):
    if not project.world:
        raise SystemExit("The project does not know its world yet. Name it with: ue.py world FOLDER")
    if not (project.scene_copy / "scene.json").exists():
        raise SystemExit("The level has not been read yet. Read it with: scene_check.py read")
    read_at = as_text((project.scene_copy / "scene.json").stat().st_mtime)
    if read_at < last_change(project.world, but=("intent.json", "scene_checks.py")):
        print("The world's facts have changed since the level was read. Build it, and read it again; until then this is about the old one.")
    intent = Intent.read(project.world)
    return Scene.read(project.scene_copy, intent.viewer), intent, *load_checks(project.world)


def describe_cover(scene):
    moving = sum(t.moves for t in scene.things)
    length = scene.seconds[-1] if len(scene.seconds) > 1 else 0
    return f"{len(scene.things)} things, {moving} of them moving, for {length:.0f} seconds"


def run(project):
    scene, intent, checks, _ = open_scene(project)
    gaps = find_gaps(intent, checks)
    found = run_checks(scene, checks)
    texts = {line: [str(f) for f in findings] for line, findings in found.items()}
    texts[""] = gaps + [f"{name} has no shape that could be read, so no check can see it" for name in sorted(set(scene.unread))]
    write_result(project, "scene", describe_cover(scene), texts)
    for line, findings in texts.items():
        for text in findings:
            print(f"LOOK {line + ': ' if line else ''}{text}")
    count = sum(map(len, texts.values()))
    print(f"{len(checks)} checks looked at {describe_cover(scene)}: {count or 'no'} finding{'s' * (count != 1)}.")
    sys.exit(bool(count))


def prove(project, seed=None):
    scene, _, checks, right = open_scene(project)
    trials = try_checks(scene, checks, right, seed=int(seed) if seed else None)
    missed = [t for t in trials if not t.noticed and not t.reason]
    for way in WAYS:
        some = [t for t in trials if t.way == way]
        told = sum(t.noticed for t in some)
        print(
            f"{told} of {len(some)} noticed when a thing {way}" if some else f"not tried: nothing without a finding can be so that it {way}"
        )
        for trial in some:
            if trial.reason and not trial.noticed:
                print(f"    right here, for {trial.thing}: {trial.reason}")
    for trial in missed:
        print(f"MISSED {trial.thing} {trial.way}, and no check says so. Is that what the person meant?")
    write_result(project, "proof", f"{len(trials)} broken scenes", {"": [f"{t.thing} {t.way}" for t in missed]})
    if missed:
        raise SystemExit("Write the check that is missing, or say in RIGHT_HERE why this is right in this world.")
    print("The checks notice whatever this world calls a fault.")


if __name__ == "__main__":
    run_command(sys.argv[1:], {"read": read, "run": run, "prove": prove}, __doc__)
