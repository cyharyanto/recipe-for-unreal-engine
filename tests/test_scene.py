"""The helpers for a world's own checks have to measure right, and the trial of those checks has to tell a good one from a blind one.

The faults are those that people found themselves in the first worlds, after every program had passed them."""

import pathlib
import tempfile
import unittest

import numpy as np

import support
import scene_check
from intent import Intent, Viewer
from scene import CHECKS, Scene, Shape, Thing, check, read_shape


def place(x, y, z, size=1.0):
    return [x, y, z, 0, 0, 0, 1, size, size, size]


def thing(name, size, *at, scale=1.0, **about):
    """A box that stands with its underside at each of these places, one after the other."""
    x, y, z = np.array(size, float) / 2
    shape = Shape(support.box((-x, x), (-y, y), (0, 2 * z)).astype(float) / scale)
    places = np.array([place(*np.array(p, float) / scale) for p in at])
    return Thing(name, shape, places, mesh=name.split(" ")[0], scale=scale, **about)


def a_scene(*things, seconds=(0.0,), viewer=Viewer(), eyes=()):
    return Scene(things, seconds, viewer, eyes=eyes)


GROUND = thing("Ground", (60, 60, 1), (0, 0, -1))


class WhatPeopleFound(unittest.TestCase):
    def test_a_street_light_inside_a_bus_stop(self):
        stop, light = thing("Stop", (3, 1.5, 2.6), (5, 0, 0)), thing("Light", (0.15, 0.15, 6), (5.5, 0.2, 0))
        world = a_scene(GROUND, stop, light)
        self.assertGreater(world.overlap(light, stop).depth, 0.1)

    def test_a_car_that_clips_a_planter_between_two_readings(self):
        """It moves eight metres from one reading to the next, and is clear of the planter at both."""
        car = thing("Car", (4, 1.8, 1.4), (-8, 0, 0), (0, 0, 0), (8, 0, 0))
        planter = thing("Planter", (0.4, 0.4, 0.6), (4, 1.0, 0))
        world = a_scene(GROUND, car, planter, seconds=(0.0, 1.0, 2.0))
        self.assertEqual(world.overlap(car, planter, second=1.0).depth, 0)
        (hit,) = world.on_the_way(car, [planter])
        self.assertAlmostEqual(hit.depth, 0.1, delta=0.02)
        self.assertTrue(1.2 < hit.second < 1.8, hit)

    def test_two_movers_that_meet(self):
        one = thing("Car 1", (4, 1.8, 1.4), (-10, 0, 0), (10, 0, 0))
        other = thing("Car 2", (4, 1.8, 1.4), (0, -10, 0), (0, 10, 0))
        later = thing("Car 3", (4, 1.8, 1.4), (0, -30, 0), (0, -10, 0))
        world = a_scene(GROUND, one, other, later, seconds=(0.0, 2.0))
        self.assertEqual([hit.other.name for hit in world.on_the_way(one, [other, later])], ["Car 2"])

    def test_feet_that_float(self):
        feet = {"foot_l": [[0, 0, 0.0], [0, 0, 0.12]]}
        world = a_scene(GROUND, thing("Walker", (0.5, 0.5, 1.8), (0, 0, 0), (1, 0, 0), joints=feet), seconds=(0.0, 1.0))
        self.assertAlmostEqual(world.joint(world.all("Walker")[0], "foot_l", 0.5)[2], 0.06)

    def test_a_flag_that_hangs_dead_and_a_fountain_that_stands(self):
        at = (0, 0, 0)
        still, flag = thing("Flag 1", (1, 0.1, 1), at), thing("Flag 2", (1, 0.1, 1), at, stirs=0.05)
        water = thing("Fountain", (1, 1, 1), at, runs=True)
        self.assertEqual([t.is_frozen for t in (still, flag, water)], [True, False, False])


class WhatThingsAreFor(unittest.TestCase):
    """All of these were in their place, held by something and in nothing's way. They could not have worked, and a person saw it."""

    def test_a_traffic_light_that_shows_its_back_to_those_who_wait(self):
        light, waiting = thing("Light", (0.2, 0.3, 1), (10, 0, 3)), (0, 0, 1.2)
        back = light.changed(places=np.array([[10, 0, 3, 0, 0, 1, 0, 1, 1, 1]]))  # half a turn
        world = a_scene(light, back)
        self.assertAlmostEqual(world.turned_to(light, waiting), 180)
        self.assertAlmostEqual(world.turned_to(light, waiting, axis="-x"), 0)
        self.assertAlmostEqual(world.turned_to(back, waiting), 0)

    def test_a_pole_that_runs_across_the_name_on_its_sign(self):
        plate, pole = support.box((-1, 1), (-0.01, 0.01), (2.5, 3)), support.box((-0.03, 0.03), (-0.08, -0.02), (0, 3.2))
        shape = Shape(np.concatenate([plate, pole]).astype(float))
        sign = Thing("Sign", shape, np.array([place(0, 0, 0)]))
        pole, plate = sorted(sign.parts, key=lambda part: part.size[0])
        world = a_scene(GROUND, sign)
        self.assertLess(world.seen_from((0, -6, 1.65), plate, [pole]), 0.99)
        self.assertEqual(world.seen_from((0, 6, 1.65), plate, [pole]), 1.0)

    def test_a_lamp_that_sticks_out_through_the_wall(self):
        wall, lamp = thing("Wall", (0.2, 8, 4), (0, 0, 0)), thing("Lamp", (1.2, 0.1, 0.05), (0.4, 0, 3))
        world = a_scene(GROUND, wall, lamp)
        self.assertGreater(world.overlap(lamp, wall).depth, 0.02)
        self.assertLess(world.seen_from((5, 0, 1), lamp, [wall]), 1)

    def test_a_rider_who_waits_with_both_feet_in_the_air(self):
        feet = {"foot_l": [[0, 0.3, 0.35]], "foot_r": [[0, -0.3, 0.02]]}
        world = a_scene(GROUND, thing("Rider", (0.5, 0.5, 1.5), (0, 0, 0.1), joints=feet))
        heights = [world.below(world.joint(world.all("Rider")[0], foot), [GROUND]) for foot in feet]
        self.assertAlmostEqual(heights[0], 0.35)
        self.assertAlmostEqual(heights[1], 0.02)
        self.assertEqual(world.below((90, 0, 1), [GROUND]), np.inf)

    def test_a_thing_that_was_turned_is_tried_on_what_has_a_front(self):
        shape = Shape(np.concatenate([support.box((0, 1), (0, 1), (0, 0.4)), support.box((0, 0.1), (0, 1), (0, 1))]).astype(float))
        bench, post = Thing("Bench", shape, np.array([place(3, 0, 0)])), thing("Post", (0.1, 0.1, 2), (0, 0, 0))
        world = a_scene(GROUND, bench, post)
        self.assertIsNone(scene_check.turned(world, post, None))
        other = scene_check.turned(world, bench, None)[1]
        self.assertAlmostEqual(world.turned_to(other, (9, 0.5, 0)), 180)
        np.testing.assert_allclose(world.box(other), world.box(bench), atol=1e-9)


class Measuring(unittest.TestCase):
    def test_what_hangs_together_with_the_ground_is_held(self):
        post, lamp = thing("Post", (0.1, 0.1, 3), (0, 0, 0)), thing("Lamp", (0.3, 0.3, 0.3), (0.2, 0, 2.5))
        stray = thing("Stray", (0.3, 0.3, 0.3), (4, 0, 0.05))
        world = a_scene(GROUND, post, lamp, stray)
        self.assertEqual([t.name for t in world.held([GROUND], world.things)[1]], ["Stray"])

    def test_a_thing_that_is_wholly_inside_another_is_found(self):
        world = a_scene(thing("Rock", (4, 4, 4), (0, 0, 0)), thing("Coin", (0.1, 0.1, 0.1), (0, 0, 2)))
        rock, coin = world.things
        self.assertAlmostEqual(world.overlap(coin, rock).depth, 2.0, delta=0.03)  # up and out
        self.assertTrue(world.buried(coin, rock))

    def test_two_hollow_things_that_cross_are_deep_in_each_other(self):
        """Their walls are 15 mm thick, and for a while that was all that the depth could show."""
        walls = [
            ((-0.3, 0.3), (-0.3, -0.285)),
            ((-0.3, 0.3), (0.285, 0.3)),
            ((-0.3, -0.285), (-0.285, 0.285)),
            ((0.285, 0.3), (-0.285, 0.285)),
        ]
        crate = Shape(np.concatenate([support.box(x, y, (0, 0.8)) for x, y in walls]).astype(float))
        one, other = (Thing(f"Crate {i}", crate, np.array([place(0.25 * i, 0.2 * i, 0.3 * i)])) for i in range(2))
        self.assertGreater(a_scene(one, other).overlap(one, other).depth, 0.1)

    def test_what_stands_on_the_floor_and_against_the_wall_is_not_in_them(self):
        room = Shape(np.concatenate([support.box((-2, 2), (-2, 2), (-0.1, 0)), support.box((-2, 2), (2, 2.1), (0, 3))]).astype(float))
        shelf = thing("Shelf", (1, 0.3, 2), (0, 1.852, -0.002))
        world = a_scene(Thing("Room", room, np.array([place(0, 0, 0)])), shelf)
        self.assertLess(world.overlap(*world.things).depth, 0.003)

    def test_one_thing_that_was_placed_twice_is_found(self):
        post = thing("Post 1", (0.2, 0.2, 2), (0, 0, 0))
        world = a_scene(post, post.changed(name="Post 2"))
        self.assertAlmostEqual(world.overlap(*world.things).depth, 0.2)

    def test_the_depth_in_a_board_is_exact(self):
        """The first try measured to the nearest sampled point, and called a bucket that stood on a deck 52 mm deep in it."""
        deck = thing("Deck", (8, 3, 0.03), (0, 0, 0))
        world = a_scene(deck, thing("Bucket", (0.3, 0.3, 0.3), (0, 0, 0.028)))
        self.assertAlmostEqual(world.overlap(world.things[1], deck).depth, 0.002, delta=0.0005)

    def test_a_plant_is_asked_of_its_foot_and_not_of_its_pivot(self):
        far = support.box((9.9, 10.1), (-0.1, 0.1), (-0.05, 0.4)).astype(float)  # a scan that lies beside its own middle
        rooted, loose = (Thing(f"Grass {i}", Shape(far), np.array([place(-10, 0, z)]), painted=True) for i, z in enumerate((0, 0.2)))
        world = a_scene(GROUND, rooted, loose)
        self.assertEqual([t.name for t in world.held([GROUND], world.things)[1]], ["Grass 1"])

    def test_a_check_that_finds_nothing_to_look_at_does_not_pass(self):
        with self.assertRaises(LookupError):
            a_scene(GROUND).all("Fountain*")


class FromUnreal(unittest.TestCase):
    def test_a_sign_is_judged_by_its_front(self):
        """Unreal lists the corners of a triangle the other way round than Python's tools, and a flat sign has only one side."""
        points = np.array([[0, -1, 2], [0, 1, 2], [0, 1, 3], [0, -1, 3]], np.float32)  # its front looks along x
        as_unreal_lists_them = np.array([[2, 1, 0], [3, 2, 0]], np.int32)
        with tempfile.TemporaryDirectory() as folder:
            file = pathlib.Path(folder) / "sign.bin"
            file.write_bytes(np.array([4, 2], np.int32).tobytes() + points.tobytes() + as_unreal_lists_them.tobytes())
            sign = Thing("Sign", read_shape(file, 1.0), np.array([place(0, 0, 0)]))
        world = a_scene(sign)
        self.assertEqual([world.seen_from((x, 0, 1.65), sign) for x in (6, -6)], [1.0, 0.0])


class OtherWorlds(unittest.TestCase):
    """The same helpers serve whoever is there, because they measure in what that viewer sees."""

    def test_an_ant_sees_a_gap_that_a_person_does_not(self):
        for viewer, touches in ((Viewer(), True), (Viewer("an ant", eye_m=0.002), False)):
            leaf, crumb = (thing("Leaf", (0.05, 0.05, 0.001), (0, 0, 0), scale=viewer.scale),
                           thing("Crumb", (0.002, 0.002, 0.002), (0, 0, 0.002), scale=viewer.scale))  # fmt: skip
            self.assertEqual(a_scene(leaf, crumb, viewer=viewer).touch(leaf, crumb), touches, viewer.who)

    def test_an_eagle_does_not_see_a_hand_s_width_from_high_up(self):
        eagle = Viewer("an eagle", moves="flies", eye_m=200, nearest_m=30, width_m=2)
        for eyes, touches in ((((0, 0, 80),), True), (((0, 0, 1),), True), ((), True)):
            rock = thing("Rock", (9, 9, 9), (0, 0, 0.1), scale=eagle.scale)
            ground = thing("Ground", (60, 60, 1), (0, 0, -1), scale=eagle.scale)
            self.assertEqual(a_scene(ground, rock, viewer=eagle, eyes=eyes).touch(ground, rock), touches)
        ground, rock = thing("Ground", (60, 60, 1), (0, 0, -1)), thing("Rock", (9, 9, 9), (0, 0, 0.1))
        self.assertFalse(a_scene(ground, rock).touch(ground, rock), "a person beside it does")

    def test_a_far_gap_counts_for_less_than_a_near_one(self):
        rock, ground = thing("Rock", (1, 1, 1), (0, 0, 0.05)), thing("Ground", (4, 4, 1), (0, 0, -1))
        self.assertFalse(a_scene(ground, rock, eyes=[(4, 0, 1.6)]).touch(ground, rock))
        self.assertTrue(a_scene(ground, rock, eyes=[(40, 0, 1.6)]).touch(ground, rock))

    def test_nothing_is_wrong_by_itself(self):
        """In space things hang free. The recipe holds no rule of its own against it; the world's checks do, or do not."""
        ship = thing("Ship", (20, 5, 5), (0, 0, 0))
        world = a_scene(ship, thing("Astronaut", (1, 1, 2), (0, 10, 0)))
        self.assertEqual(scene_check.run_checks(world, []), {})


class Trying(unittest.TestCase):
    """Is a world's own code any good? Its checks run on scenes that were broken on purpose."""

    def setUp(self):
        CHECKS.clear()
        post = thing("Post 0", (0.2, 0.2, 2), (0, 0, 0))  # one mesh, placed five times
        posts = [post.changed(name=f"Post {i}", places=np.array([place(3 * i - 6, 6, 0)])) for i in range(5)]
        car = thing("Car", (4, 1.8, 1.4), *((x, 0, 0) for x in range(-20, 21, 4)))
        self.scene = a_scene(GROUND, *posts, car, seconds=np.arange(11) * 0.5)

    def write_checks(self):
        @check("street")
        def complete(scene):
            for name in ("Ground", *(f"Post {i}" for i in range(5)), "Car"):
                scene.all(name)

        @check("street")
        def held(scene):
            for t in scene.held(scene.all("Ground"), scene.all())[1]:
                yield scene.finding("hangs in the air", t)

        @check("street")
        def sizes(scene):
            for t in scene.all(but=("Ground",)):
                if max(t.size) > 4.5:
                    yield scene.finding("is too large", t)
                if scene.box(t)[0][2] < -0.1:
                    yield scene.finding("has sunk", t)

        @check("street")
        def apart(scene):
            solid = scene.all(but=("Ground",))
            for one, other in scene.near(solid):
                if scene.overlap(one, other).depth > 0.03:
                    yield scene.finding("are in each other", (one, other))

        @check("street")
        def traffic(scene):
            for car in scene.all("Car"):
                if car.is_frozen or max(scene.speeds(car)) > 12:
                    yield scene.finding("does not drive", car)
                for hit in scene.on_the_way(car, scene.all("Post *")):
                    if hit.depth > 0.03:
                        yield scene.finding("is driven into", (hit.other, car), hit.second, hit.where)

    def missed(self, right=()):
        trials = scene_check.try_checks(self.scene, list(CHECKS), dict(right), each=3, seed=1)
        self.assertGreater(len(trials), 15)
        return {t.way for t in trials if not t.noticed and not t.reason}

    def test_checks_that_mean_it_notice_every_fault(self):
        self.write_checks()
        self.assertEqual({k: [str(f) for f in v] for k, v in scene_check.run_checks(self.scene, CHECKS).items()}, {"street": []})
        right = {way: "the ground is the world itself" for way in (f"{w}: Ground" for w in scene_check.WAYS)}
        self.assertEqual(self.missed(right), set())

    def test_a_check_that_only_looks_busy_is_found_out(self):
        @check("street")
        def busy(scene):
            for t in scene.all():
                if t.size[0] > 1000:
                    yield scene.finding("is enormous", t)

        self.assertEqual(self.missed(), set(scene_check.WAYS) - {"is turned the wrong way"})  # all here are boxes, the same from both sides

    def test_what_was_wrong_before_does_not_make_a_check_look_good(self):
        """A fresh agent noticed it: a thing that hung in the air already was lifted further, and its old finding counted as a new one."""
        stray = thing("Stray", (0.3, 0.3, 0.3), (9, 9, 2))
        scene = a_scene(GROUND, stray, thing("Rock", (1, 1, 1), (5, 5, 0)))

        @check("street")
        def only_the_stray(scene):
            for t in scene.held(scene.all("Ground"), scene.all("Stray"))[1]:
                yield scene.finding(f"hangs at {scene.place(t)[2]:.2f}", t)

        trials = scene_check.try_checks(scene, list(CHECKS), {}, seed=1)
        self.assertNotIn("Stray", {t.thing for t in trials})
        self.assertFalse(any(t.noticed for t in trials if t.way == "hangs in the air"))

    def test_a_check_that_breaks_down_does_not_stop_the_others(self):
        @check("street")
        def slip(scene):
            yield 1 / len(scene.all("Ground")[1:])

        @check("street")
        def sound(scene):
            yield scene.finding("is there", scene.all("Ground"))

        found = [str(f) for f in scene_check.run_checks(self.scene, CHECKS)["street"]]
        self.assertIn("ZeroDivisionError", found[0])
        self.assertIn("is there", found[1])

    def test_a_world_says_what_is_right_in_it(self):
        self.assertNotIn("is gone", self.missed({"is gone": "nobody counts them"}))
        with self.assertRaises(SystemExit):
            self.missed({"hangs in the ear": "a slip of the pen"})

    def test_a_check_that_stops_or_looks_at_nothing_is_a_finding(self):
        @check("street")
        def lost(scene):
            yield from scene.all("Tram")

        @check("street")
        def idle(scene):
            return []

        found = [str(f) for f in scene_check.run_checks(self.scene, CHECKS)["street"]]
        self.assertIn("Tram", found[0])
        self.assertIn("looked at nothing", found[1])


class TheExample(unittest.TestCase):
    def test_every_line_that_a_program_measures_has_its_check(self):
        world = support.ROOT / "examples/store-corner"
        checks, right = scene_check.load_checks(world)
        self.assertEqual(scene_check.find_gaps(Intent.read(world), checks), [])
        self.assertTrue(checks)

    def test_a_line_without_a_check_is_named(self):
        intent = Intent(lines=({"id": "quiet", "said": "s", "reading": "r", "measured": "m"},))
        self.assertIn("quiet", scene_check.find_gaps(intent, [])[0])

    def test_a_world_without_checks_says_what_to_write(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(SystemExit, "scene_checks.py"):
            scene_check.load_checks(pathlib.Path(folder))


if __name__ == "__main__":
    unittest.main()
