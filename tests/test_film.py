"""The filmed walk keeps a human pace and starts and ends where its plan says."""

import json
import pathlib
import sys
import tempfile
import unittest

import numpy as np

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "skills/build-unreal-worlds/scripts"))
import film


class Path(unittest.TestCase):
    def test_every_example_walks_at_a_human_pace(self):
        for file in (ROOT / "examples").glob("*/film.json"):
            plan = json.loads(file.read_text())
            p = film.camera_path(plan)
            speed = np.hypot(np.gradient(p["x"]), np.gradient(p["y"])) * p["fps"]
            self.assertLess(speed.max(), 1.6, file)
            self.assertTrue(30 <= len(p["x"]) / p["fps"] <= 60, file)
            self.assertLess(np.hypot(p["x"][-1] - plan["path"][-1][1], p["y"][-1] - plan["path"][-1][2]), 0.2, file)

    def test_the_same_plan_gives_the_same_walk(self):
        plan = json.loads((ROOT / "examples/store-corner/film.json").read_text())
        self.assertEqual(film.camera_path(plan), film.camera_path(plan))


class Tripod(unittest.TestCase):
    PLAN = {"fps": 30, "eye": 1.5, "fov_deg": 70, "path": [[0, 4, 2], [5, 2, 2]], "look": [[0, 0, 2, 1.5], [5, 0, 2, 1.5]]}

    def test_on_a_tripod_the_camera_stays_square_to_what_it_faces(self):
        p = film.camera_path({**self.PLAN, "hand": 0})
        for still in ("bob", "roll", "pitch_add"):
            self.assertEqual(np.ptp(p[still]), 0, still)
        self.assertLess(np.ptp(p["yaw"]), 1e-9)
        self.assertLess(np.ptp(p["y"]), 1e-9)

    def test_in_the_hand_it_moves_a_little(self):
        self.assertGreater(np.ptp(film.camera_path(self.PLAN)["yaw"]), 0.1)


class Rest(unittest.TestCase):
    PLAN = {"fps": 30, "eye": 1.6, "fov_deg": 70, "path": [[0, 0, 0], [10, 0, 0]], "look": [[0, 5, 0, 1.6], [10, 5, 0, 1.6]]}

    def test_somebody_who_stands_and_looks_moves_a_little_and_softly(self):
        p = film.camera_path({**self.PLAN, "hand": 0.2})
        self.assertTrue(0.01 < np.ptp(p["y"]) < 0.08)
        self.assertTrue(0.5 < np.ptp(p["yaw"]) < 2.5)
        self.assertLess(np.abs(np.diff(p["yaw"])).max() * 30, 3)

    def test_a_tripod_stands_still(self):
        p = film.camera_path({**self.PLAN, "hand": 0})
        self.assertEqual([np.ptp(p[k]) for k in ("x", "y", "bob", "yaw", "pitch_add", "roll")], [0] * 6)


class Gaze(unittest.TestCase):
    PLAN = {"fps": 30, "eye": 1.6, "fov_deg": 70, "hand": 0, "ease": 0.1, "path": [[0, 0, 0], [6, 6, 0]]}

    def angle_to(self, p, x, y):
        return np.degrees(np.arctan2(y - np.array(p["y"]), x - np.array(p["x"])))

    def test_the_eyes_stay_on_their_point_while_the_feet_walk(self):
        p = film.camera_path({**self.PLAN, "gaze": [[0, 3, 5, 4, 1.5], [4, 6, 12, 0, 1.5]]})
        self.assertLess(np.abs(np.array(p["yaw"]) - self.angle_to(p, 5, 4))[:90].max(), 0.01)
        self.assertLess(np.abs(np.array(p["yaw"]) - self.angle_to(p, 12, 0))[121:].max(), 0.01)

    def test_the_head_turns_the_short_way(self):
        p = film.camera_path({**self.PLAN, "gaze": [[0, 1, -5, 0.5, 1.5], [3, 6, -5, -0.5, 1.5]]})
        self.assertLess(np.ptp(p["yaw"]), 30)


class Join(unittest.TestCase):
    def shots(self, folder, **counts):
        for name, count in counts.items():
            (folder / "Intermediate/film" / name).mkdir(parents=True)
            for i in range(count):
                (folder / "Intermediate/film" / name / f"{i:05d}.png").write_text(f"{name}{i}")

    def test_shots_follow_each_other_in_the_order_given(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = pathlib.Path(tmp)
            self.shots(folder, a=2, b=3)
            film.join(folder, ["a", "b"])
            joined = film.frames(folder, film.join(folder, ["b", "a"]))  # a second, shorter or other film replaces the first
            self.assertEqual([f.read_text() for f in joined], ["b0", "b1", "b2", "a0", "a1"])
            self.assertEqual(joined[-1].name, "00004.png")

    def test_a_shot_without_frames_is_named(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(SystemExit, "missing"):
            self.shots(pathlib.Path(tmp), a=1)
            film.join(pathlib.Path(tmp), ["a", "missing"])


class Render(unittest.TestCase):
    def test_a_path_that_was_refused_is_not_filmed(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(SystemExit, "path"):
            film.render(pathlib.Path(folder), "take", True)


if __name__ == "__main__":
    unittest.main()
