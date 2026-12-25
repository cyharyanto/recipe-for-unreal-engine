"""A trimmed model keeps the wanted objects, drops the unwanted surfaces, and stays inside its folder."""

import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "skills/build-unreal-worlds/scripts"))
import fetch_assets


def model():
    parts = [{"material": 0}, {"material": 1}]
    return {
        "nodes": [{"name": f"tree_{k}", "mesh": i} for i, k in enumerate("abc")],
        "meshes": [{"primitives": list(parts)} for _ in "abc"],
        "materials": [{"name": "leaves"}, {"name": "cards_without_mask"}],
        "buffers": [{"uri": "tree.bin"}],
        "images": [],
    }


class Trim(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.models = pathlib.Path(self.tmp.name)
        (self.models / "tree").mkdir()
        (self.models / "tree/tree.gltf").write_text(json.dumps(model()))
        (self.models / "tree/tree.bin").write_bytes(b"x")

    def tearDown(self):
        self.tmp.cleanup()

    def test_it_keeps_two_trees_and_drops_the_cards(self):
        for _ in range(2):  # it may run twice
            fetch_assets.make_lighter_model(self.models, "lite", "tree", ["tree_b", "tree_c"], ["cards_without_mask"])
        g = json.loads((self.models / "lite/lite.gltf").read_text())
        self.assertEqual([n["name"] for n in g["nodes"]], ["lite_b", "lite_c"])
        self.assertEqual([[p["material"] for p in m["primitives"]] for m in g["meshes"]], [[0], [0]])
        self.assertTrue((self.models / "lite/tree.bin").exists())

    def test_a_changed_source_is_noticed(self):
        with self.assertRaises(RuntimeError):
            fetch_assets.make_lighter_model(self.models, "lite", "tree", ["tree_z"])
        with self.assertRaises(RuntimeError):
            fetch_assets.make_lighter_model(self.models, "lite", "tree", ["tree_b"], ["no_such_surface"])

    def test_a_path_that_leaves_the_folder_is_refused(self):
        with self.assertRaises(ValueError):
            fetch_assets.path_inside(self.models, "../elsewhere")


if __name__ == "__main__":
    unittest.main()
