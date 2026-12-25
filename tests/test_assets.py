"""AI media carries a label and the way back to its original, training needs a yes, and nothing here is undeclared."""

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "skills/build-unreal-worlds/scripts"))
import asset_list

GOOD = dict.fromkeys(asset_list.COLUMNS, "") | dict(
    name="oak", kind="model", source="https://example.org/oak", author="A. Person", licence="CC0", origin="made", ai_training="no"
)


VOICE = GOOD | dict(
    name="countdown",
    kind="audio",
    origin="ai-media",
    ai_tool="SomeVoice 3",
    ai_source="voice/countdown.txt",
    ai_prompt="voice/countdown_prompt.txt",
    ai_label="AI_voice_ in the file name, and a comment in the file",
)


class Assets(unittest.TestCase):
    def faults(self, **change):
        return asset_list.find_problems([GOOD | change])

    def test_a_complete_entry_passes(self):
        self.assertEqual(self.faults(), [])

    def test_source_author_licence_and_origin_are_required(self):
        for field in ("source", "author", "licence", "origin"):
            self.assertTrue(self.faults(**{field: ""}), field)

    def test_ai_media_needs_its_tool_its_original_its_prompt_and_its_label(self):
        self.assertEqual(asset_list.find_problems([VOICE]), [])
        for field in ("ai_tool", "ai_source", "ai_prompt", "ai_label"):
            self.assertEqual(asset_list.find_problems([VOICE | {field: ""}]), [f"countdown: AI media needs {field}"])

    def test_ai_media_is_refused_where_none_is_wanted(self):
        self.assertEqual(len(asset_list.find_problems([VOICE], ai_media=False)), 1)

    def test_the_credits_name_the_ai_media(self):
        self.assertIn("countdown (SomeVoice 3)", asset_list.ai_media_notice([GOOD, VOICE]))
        self.assertTrue(asset_list.write_credits([GOOD, VOICE]).startswith("AI-generated assets used"))
        self.assertEqual(asset_list.ai_media_notice([GOOD]), "")

    def test_silence_is_no_consent_to_training(self):
        self.assertTrue(self.faults(ai_training=""))
        self.assertTrue(self.faults(ai_training="yes"))
        self.assertEqual(self.faults(ai_training="yes", ai_training_consent="A. Person, 1 May 2027, for tree models only"), [])

    def test_every_world_here_is_declared_and_holds_no_ai_media(self):
        lists = list((ROOT / "examples").glob("*/assets.csv"))
        self.assertTrue(lists)
        for file in lists:
            self.assertEqual(asset_list.find_problems(asset_list.read_assets(file), ai_media=False), [], file)


if __name__ == "__main__":
    unittest.main()
