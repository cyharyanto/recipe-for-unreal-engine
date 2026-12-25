"""The close check finds what floats and what goes through, and leaves honest joints alone."""

import pathlib
import sys
import tempfile
import unittest

import numpy as np
import trimesh

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "skills/build-unreal-worlds/scripts"))
import microscope


def box(x, y, z):
    return trimesh.creation.box(bounds=np.array([x, y, z]).T).triangles.astype("f4")


FLOOR = box((-1, 1), (-1, 1), (-0.05, 0))
BOARD = box((0, 0.02), (-0.4, 0.4), (0, 0.4))


class Microscope(unittest.TestCase):
    def test_a_sound_place_has_no_findings(self):
        self.assertEqual(microscope.look_closely({"floor": FLOOR, "board": BOARD}), [])

    def test_a_candle_in_the_air_is_found_with_its_distance(self):
        candle = box((0.5, 0.52), (0, 0.02), (0.1, 0.2))
        found = microscope.look_closely({"floor": FLOOR, "candle": candle})
        self.assertEqual(len(found), 1)
        self.assertIn("candle floats, more than 30 mm", found[0])

    def test_a_small_gap_is_measured(self):
        candle = box((0.5, 0.52), (0, 0.02), (0.02, 0.1))
        self.assertRegex(microscope.look_closely({"floor": FLOOR, "candle": candle})[0], r"candle floats, 2\d mm")

    def test_one_loose_candle_among_many_is_found(self):
        candles = np.concatenate([box((0.5, 0.52), (y, y + 0.02), (z, z + 0.1)) for y, z in ((0, 0), (0.2, 0), (0.4, 0.03))])
        self.assertEqual(len(microscope.look_closely({"floor": FLOOR, "candles": candles})), 1)

    def test_an_arm_through_a_board_is_found(self):
        arm = box((-0.1, 0.12), (0, 0.04), (0.2, 0.24))
        self.assertRegex(" ".join(microscope.look_closely({"floor": FLOOR, "board": BOARD, "arm": arm})), "arm goes through board")

    def test_a_shelf_let_into_a_board_is_a_joint(self):
        shelf = box((-0.2, 0.01), (0, 0.3), (0.2, 0.22))
        self.assertEqual(microscope.look_closely({"floor": FLOOR, "board": BOARD, "shelf": shelf}), [])

    def test_what_the_world_intends_is_left_out(self):
        arm = box((-0.1, 0.12), (0, 0.04), (0.2, 0.24))
        parts = {"floor": FLOOR, "board": BOARD, "bolt": arm}
        self.assertEqual(microscope.look_closely(parts, [{"piece": "bolt", "through": "board"}]), [])

    def test_two_large_parts_that_meet_hold_each_other(self):
        ceiling, wall = box((-1, 1), (-1, 1), (2, 2.05)), box((-1, -0.9), (-1, 1), (0, 2))
        self.assertEqual(microscope.look_closely({"floor": FLOOR, "wall": wall, "ceiling": ceiling}), [])
        found = microscope.look_closely({"floor": FLOOR, "wall": wall, "ceiling": ceiling + np.float32([0, 0, 0.02])})
        self.assertEqual(len(found), 1, found)

    def test_a_mesh_that_is_not_there_is_named(self):
        with tempfile.TemporaryDirectory() as folder:
            for only in (("CN_Shpo",), ()):
                with self.assertRaises(SystemExit) as stop:
                    microscope.load_meshes(folder, only)
                self.assertIn("CN_Shpo" if only else "build the world first", str(stop.exception))


if __name__ == "__main__":
    unittest.main()
