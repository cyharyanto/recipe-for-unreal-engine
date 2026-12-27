"""An evaluation is worth something only when the planted fault is really there, and when nothing else is wrong."""

import itertools
import json
import math
import pathlib
import sys
import tempfile
import unittest

EVALS = pathlib.Path(__file__).resolve().parents[1] / "evals"
sys.path.insert(0, str(EVALS))
import run


def things_of(situation):
    return json.loads((EVALS / "habits" / situation / "files/world.json").read_text(encoding="utf-8"))["things"]


def find_overlaps(things):
    inside = lambda a, b, k: abs(a["at"][k] - b["at"][k]) < (a["size"][k] + b["size"][k]) / 2
    return [{a["id"], b["id"]} for a, b in itertools.combinations(things, 2) if inside(a, b, 0) and inside(a, b, 1)]


class Situations(unittest.TestCase):
    def test_one_street_has_one_overlap_and_the_other_has_none(self):
        self.assertEqual(find_overlaps(things_of("lamp-in-the-shelter")), [{"LP-03", "SH-01"}])
        self.assertEqual(find_overlaps(things_of("nothing-wrong")), [])

    def test_exactly_three_things_turn_their_back_to_the_square(self):
        away = set()
        for thing in things_of("one-remark"):
            if "faces" in thing:
                x, y = thing["at"]
                turn = math.radians(thing["faces"])
                if x * math.cos(turn) + y * math.sin(turn) > 0:
                    away.add(thing["id"])
        self.assertEqual(away, {"BN-02", "NB-01", "AT-01"})

    def test_the_person_gives_no_hint(self):
        for case in (EVALS / "habits").glob("*/case.yaml"):
            prompt = case.read_text(encoding="utf-8").split("prompt: |")[1].split("graders:")[0].lower()
            for word in ("skill", "recipe", "overlap", "planted", "test"):
                self.assertNotIn(word, prompt, case.parent.name)


class Counting(unittest.TestCase):
    def test_the_agent_gets_the_skill_and_nothing_else_of_the_repository(self):
        with tempfile.TemporaryDirectory() as folder:
            packed = run.pack(EVALS.parent, pathlib.Path(folder, "plugin"))
            self.assertEqual({f.name for f in packed.iterdir()}, {"skills", "evals", ".claude-plugin"})

    def test_a_run_that_broke_off_is_told_and_not_counted(self):
        good = {"error": None, "graders": [{"name": "names-it", "passed": True}, {"name": run.OPENED, "passed": False}]}
        result = {"cases": [{"name": "lamp", "arms": {"with": [good, {"error": "lost", "graders": []}], "without": [good]}}]}
        text = run.report(result)
        self.assertRegex(text, r"lamp: names-it +1 of 1 +1 of 1 +0 of 1")
        self.assertIn("1 runs broke off", text)


if __name__ == "__main__":
    unittest.main()
