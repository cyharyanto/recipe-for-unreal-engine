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


class Render(unittest.TestCase):
    def test_a_path_that_was_refused_is_not_filmed(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(SystemExit, "path"):
            film.render(pathlib.Path(folder), "take", True)


if __name__ == "__main__":
    unittest.main()
