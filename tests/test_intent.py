"""The person's words are the measure, and nothing may count as looked after when it is not. Whoever is there sets the scale."""

import json
import pathlib
import tempfile
import unittest

import numpy as np

import support
import intent
import joins
import microscope
from filming import camera
from intent import Intent, Viewer

ANT = Viewer("an ant", eye_m=0.002)
LINE = {"id": "alive", "said": "a lively street", "reading": "people and cars move", "measured": "nobody stands frozen", "reviewer": ["?"]}


def write(folder, **told):
    pathlib.Path(folder, "intent.json").write_text(json.dumps(told), encoding="utf-8")
    return Intent.read(folder)


class Words(unittest.TestCase):
    def test_a_world_without_the_file_is_seen_by_a_grown_up(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(Intent.read(folder).viewer.notices, 0.010)

    def test_what_is_missing_or_misspelt_is_named(self):
        with tempfile.TemporaryDirectory() as folder:
            for told, name in (
                ({"viewer": {"moves": "hops"}}, "hops"),
                ({"viewer": {"eyes": 2}}, "eyes"),
                ({"aim": {"later": "good"}}, "later"),
                ({"lines": [{"id": "alive", "said": "a lively street"}]}, "reading"),
                ({"lines": [LINE, LINE]}, "twice"),
            ):
                with self.subTest(name), self.assertRaisesRegex(SystemExit, name):
                    write(folder, **told)

    def test_the_reviewer_answers_cold_before_reading_what_was_meant(self):
        text = intent.write_brief(Intent(lines=(LINE,), cold=("Where is this?",)))
        self.assertLess(text.index("Where is this?"), text.index("a lively street"))

    def test_how_good_it_is_to_be_is_asked_for_and_told_to_the_reviewer(self):
        for aim in ({}, {"now": "a sketch"}, {"in_the_end": "a film"}):
            self.assertFalse(intent.describe_aim(aim)[0])
        aim = {"now": "a sketch", "in_the_end": "a film"}
        self.assertTrue(intent.describe_aim(aim)[0])
        text = intent.write_brief(Intent(lines=(LINE,), aim=aim))
        self.assertIn("a sketch", text)
        self.assertLess(text.index("Where is this"), text.index("a sketch"), "what it is meant to be is told after the cold questions")

    def test_a_line_holds_only_when_both_have_looked_since_the_last_change(self):
        result = {"when": "2026-01-02", "covered": "9 things", "findings": {"alive": []}}
        said = [{"line": "alive", "when": "2026-01-02", "verdict": "holds", "why": "it does"}]
        self.assertTrue(intent.describe_line(LINE, result, said, "2026-01-01")[0])
        for changed_result, verdicts, changed, words in (
            (None, said, "2026-01-01", "not looked at yet"),
            (result, [], "2026-01-01", "not asked yet"),
            (result, said, "2026-01-03", "changed"),
            (result | {"findings": {"alive": ["x"]}}, said, "2026-01-01", "1 finding "),
            (result, [said[0] | {"verdict": "fails"}], "2026-01-01", "fails"),
        ):
            holds, text = intent.describe_line(LINE, changed_result, verdicts, changed)
            self.assertFalse(holds, words)
            self.assertIn(words, text)

    def test_words_that_nobody_looks_after_are_shown(self):
        holds, text = intent.describe_line({"id": "calm", "said": "calm", "reading": "calm"}, None, [], "")
        self.assertEqual((holds, text), (False, "NOBODY LOOKS AFTER THIS"))

    def test_checks_that_were_never_tried_do_not_count(self):
        self.assertFalse(intent.describe_proof(None, "")[0])
        self.assertFalse(intent.describe_proof({"when": "2", "covered": "9", "findings": {"": ["blind"]}}, "1")[0])
        self.assertTrue(intent.describe_proof({"when": "2", "covered": "9", "findings": {"": []}}, "1")[0])


class Scale(unittest.TestCase):
    def test_the_join_check_measures_as_an_ant_sees(self):
        gap = 0.001
        parts = {
            "crumb": support.box((0, 0.002), (0, 0.002), (gap, gap + 0.002)),
            "leaf": support.box((-0.003, 0.003), (-0.003, 0.003), (-0.001, 0)),
        }
        rule = [{"piece": "crumb", "meets": "leaf"}]
        self.assertEqual(joins.find_broken_joins(parts, rule), [])
        self.assertEqual(len(joins.find_broken_joins(parts, rule, ANT.scale)), 1)

    def test_the_close_look_does_too(self):
        parts = {
            "leaf": support.box((-0.003, 0.003), (-0.003, 0.003), (-0.001, 0)),
            "crumb": support.box((0, 0.002), (0, 0.002), (0.0005, 0.0025)),
        }
        self.assertIn("crumb floats", microscope.look_closely(parts, scale=ANT.scale)[0])

    def test_a_film_moves_as_its_viewer_does(self):
        plan = {"fps": 30, "fov_deg": 70, "hand": 1, "look": [[0, 5, 0, 1], [6, 5, 0, 1]]}
        walk = camera.plan_camera({**plan, "path": [[0, 0, 0], [6, 0.008, 0]]}, ANT)
        self.assertEqual(walk["eye"], 0.002)
        self.assertLess(np.ptp(walk["bob"]), 0.0001)
        flight = camera.plan_camera({**plan, "path": [[0, 0, 0, 80], [6, 60, 0, 40]]}, Viewer("an eagle", "flies", 80))
        self.assertAlmostEqual(flight["z"][0], 80, delta=2)
        self.assertLess(flight["z"][-1], 45)
        self.assertLess(np.ptp(flight["bob"]), 0.02, "wings have no footfalls")
        with self.assertRaisesRegex(SystemExit, "z"):
            camera.plan_camera({**plan, "path": [[0, 0, 0], [6, 60, 0]]}, Viewer("an eagle", "flies", 80))


if __name__ == "__main__":
    unittest.main()
