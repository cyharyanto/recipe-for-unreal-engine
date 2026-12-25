"""AI media carries a label, training needs a yes, and nothing here is undeclared."""

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "skills/build-unreal-worlds/scripts"))
import asset_list

GOOD = dict.fromkeys(asset_list.COLUMNS, "") | dict(
    name="oak", kind="model", source="https://example.org/oak", author="A. Person", licence="CC0", origin="made", ai_training="no"
)


class Assets(unittest.TestCase):
    def faults(self, **change):
        return asset_list.problems([GOOD | change])

    def test_a_complete_entry_passes(self):
        self.assertEqual(self.faults(), [])

    def test_source_author_licence_and_origin_are_required(self):
        for field in ("source", "author", "licence", "origin"):
            self.assertTrue(self.faults(**{field: ""}), field)

    def test_ai_media_needs_its_tool_and_its_label(self):
        self.assertEqual(len(self.faults(origin="ai-media")), 2)
        self.assertEqual(self.faults(origin="ai-media", ai_tool="SomeModel 3", ai_label="AI-generated"), [])

    def test_ai_media_is_refused_where_none_is_wanted(self):
        row = GOOD | dict(origin="ai-media", ai_tool="SomeModel 3", ai_label="AI-generated")
        self.assertEqual(len(asset_list.problems([row], ai_media=False)), 1)

    def test_the_label_goes_with_what_is_made_from_the_asset(self):
        row = GOOD | dict(name="dream sky", origin="ai-media", ai_tool="SomeModel 3", ai_label="AI-generated")
        self.assertIn("dream sky (SomeModel 3)", asset_list.notice([GOOD, row]))
        self.assertTrue(asset_list.credits([GOOD, row]).startswith("Contains AI-generated media"))
        self.assertEqual(asset_list.notice([GOOD]), "")

    def test_silence_is_no_consent_to_training(self):
        self.assertTrue(self.faults(ai_training=""))
        self.assertTrue(self.faults(ai_training="yes"))
        self.assertEqual(self.faults(ai_training="yes", ai_training_consent="A. Person, 1 May 2027, for tree models only"), [])

    def test_every_world_here_is_declared_and_holds_no_ai_media(self):
        lists = list((ROOT / "examples").glob("*/assets.csv"))
        self.assertTrue(lists)
        for file in lists:
            self.assertEqual(asset_list.problems(asset_list.read(file), ai_media=False), [], file)


if __name__ == "__main__":
    unittest.main()
