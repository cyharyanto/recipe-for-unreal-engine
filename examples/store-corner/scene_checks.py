"""What the words in intent.json mean in numbers for this corner. scene_check.py runs this on the finished level."""

import collections
import json
import math
import pathlib
import statistics

from scene import check

HERE = pathlib.Path(__file__).parent
WORLD, SCANS = (json.loads((HERE / name).read_text(encoding="utf-8")) for name in ("world.json", "scan_sizes.json"))
GROUND = ("CN_Ground", "CN_Street")
BUILT = ("CN_Store", "CN_Shop", "CN_Wall", "CN_Fence", "CN_Gates")
MADE_IN_PLACE = (*GROUND, *BUILT, "CN_LampGlass", "CN_Litter")
GREEN = ("pot_plant*", "CN_Litter")  # leaves lie on things and grow through each other
NEAR = 12  # metres from the walk
SMALL_ENOUGH = 1.8  # metres: a bench is the largest thing that somebody carried here

FRONT = {"painted_wooden_bench": "y"}  # the side of the scan on which somebody sits down

RIGHT_HERE = {
    "is gone: InstancedFoliageActor*": "one plant among tens of thousands is not missed",
    "is gone: pot_plant*": "a pot holds four, and three fill it as well",
    "is three times as large: InstancedFoliageActor*": "a small one may have grown up, and far ones are large on purpose; a giant near the walk is found",
    "stands inside another thing: InstancedFoliageActor*": "plants grow through each other, and out of walls and boards",
    "stands inside another thing: pot_plant*": "they are leaves, and lean on what is beside them",
    "has stopped: *rock*": "a stone is still; it only shares a material that can move",
    "stands inside another thing: CN_Litter": "fallen leaves lie on everything",
}


def props(scene):
    return scene.all(but=(*GROUND, *BUILT, "CN_LampGlass", *GREEN, "InstancedFoliageActor*"))


@check("standing-there")
def everything_is_held_by_the_ground(scene):
    for thing in scene.held(scene.all(*GROUND), scene.all())[1]:
        yield scene.finding("hangs in the air", thing)


@check("standing-there")
def nothing_stands_inside_another_thing(scene):
    solid = scene.all(but=(*GROUND, *GREEN, "InstancedFoliageActor*"))
    for one, other in scene.near(solid):
        if one.name.rsplit("_", 1)[0] == other.name.rsplit("_", 1)[0] and one.name not in MADE_IN_PLACE:
            continue  # the staves of a barrel and its lid are parts of one prop
        if one.name in BUILT and other.name in BUILT:
            continue  # a wall is let into the house that it ends at; joins.json says what has to meet
        hit = scene.overlap(one, other)
        if hit.depth > 3 * scene.notices(hit.where):
            yield scene.finding(f"are {hit.depth * 1000:.0f} mm in each other", (one, other), where=hit.where)


@check("standing-there")
def flowers_grow_in_their_own_pot(scene):
    number = lambda thing: thing.name.rsplit("_", 2)[1]
    for pot, flower in scene.near(scene.all("planter_pot_clay_*"), scene.all("pot_plant_*")):
        if number(pot) != number(flower) and scene.overlap(pot, flower).depth > 3 * scene.notices():
            yield scene.finding("are in each other", (pot, flower))


@check("standing-there")
def props_are_as_large_as_their_scans(scene):
    for thing in props(scene):
        scan = SCANS.get(thing.mesh)
        if scan:
            usual = math.dist(scan["lo"], scan["hi"])
            if not 0.6 < math.hypot(*thing.size) / usual < 1.6:  # a turned box measures a little more
                yield scene.finding(f"is {math.hypot(*thing.size):.2f} m from corner to corner, and its scan {usual:.2f} m", thing)
        elif max(thing.size) > SMALL_ENOUGH:
            yield scene.finding(f"is {max(thing.size):.1f} m large", thing)


@check("standing-there")
def props_stand_on_the_ground_and_not_in_it(scene):
    for thing, ground in scene.near(props(scene), scene.all(*GROUND)):
        hit = scene.overlap(thing, ground)
        if hit.depth > 0.1:  # the street climbs, and a barrel is let into the slope
            yield scene.finding(f"is {hit.depth * 1000:.0f} mm in the ground", thing, where=hit.where)


@check("standing-there")
def the_parts_of_a_prop_are_together(scene):
    """A barrel, its lid and its bung are placed as one, so the zero of each part is at the same spot."""
    first = {}
    for part in props(scene):
        whole = first.setdefault(part.name.rsplit("_", 1)[0], part)
        north = [scene.turned_to(thing, (1e6, 0, 0)) for thing in (whole, part)]
        if math.dist(scene.pivot(whole), scene.pivot(part)) > scene.notices() or abs(north[0] - north[1]) > 5:
            yield scene.finding("is apart from the prop that it belongs to", part)


@check("standing-there")
def what_has_a_front_shows_it_to_the_street(scene):
    for i, prop in enumerate(WORLD["props"]):
        if prop.get("face") == "street":
            for part in scene.all(f"{prop['m']}_{i}_*"):
                x, y, z = scene.place(part)
                past = scene.turned_to(part, (0, y, z), FRONT[prop["m"]])  # the street runs along x = 0 here
                if past > 60:
                    yield scene.finding(f"looks {past:.0f} degrees past the street", part)


@check("standing-there")
def no_plant_is_a_giant_among_its_own_kind(scene):
    """On the far hill the grass is large on purpose: fewer tufts cover it, and from here nobody can tell."""
    kinds = collections.defaultdict(list)
    for plant in scene.all("InstancedFoliageActor*", "pot_plant*"):
        if scene.nearest(plant) < NEAR:
            kinds[plant.mesh].append(plant)
    for plants in kinds.values():
        usual = statistics.median(max(plant.size) for plant in plants)
        for plant in plants:
            if max(plant.size) > 2.5 * usual:
                yield scene.finding(f"is {max(plant.size):.1f} m large, and its kind {usual:.1f} m", plant)


@check("standing-there")
def what_was_made_in_its_place_stands_there(scene):
    """A gate that is lifted off the ground can still touch the house beside it, and so be held."""
    for thing in scene.all(*MADE_IN_PLACE):
        if max(map(abs, scene.pivot(thing))) > scene.notices():
            yield scene.finding("has been moved from the place it was made for", thing)


@check("the-corner-itself")
def everything_that_was_asked_for_can_be_seen(scene):
    scene.all(*GROUND, *BUILT, "CN_LampGlass")  # stops when one of them is missing
    ground = scene.all(*GROUND)
    for thing in scene.all(*BUILT) + props(scene):
        if any(scene.buried(thing, below) for below in ground):
            yield scene.finding("is under the ground", thing)
    for i, prop in enumerate(WORLD["props"]):
        there = {thing.mesh for thing in scene.things if thing.name.startswith(f"{prop['m']}_{i}_")}
        for part, scan in SCANS.items():
            if f"/{prop['m']}/" in scan["path"] and part not in there:
                yield scene.finding(f"The {part} of prop number {i} in world.json is not there", [])


@check("wind")
def leaves_and_grass_stir(scene):
    for plant in scene.all("InstancedFoliageActor*", "pot_plant*", but=("*rock*",)):
        if not plant.stirs:
            yield scene.finding("stands as if there were no wind", plant)
        elif plant.stirs > max(plant.size[2] / 3, 0.2):
            yield scene.finding(f"moves by up to {plant.stirs:.2f} m, and is {plant.size[2]:.2f} m high", plant)
