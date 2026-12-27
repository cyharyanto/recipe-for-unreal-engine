"""What the editor forgot is found after a restart, and a comparison that could find nothing does not pass."""

import contextlib
import copy
import io
import json
import tempfile
import unittest
from unittest import mock

import support  # noqa: F401 - it lets the tests find the tools
import restart_check
from support import a_project

PHONE = {
    "place": [1.0, 2.0, 100.0],
    "turn": [0.0, 0.0, 0.6, 0.8],
    "size": [1.0, 1.0, 1.0],
    "collision": "NoCollision",
    "visible": True,
    "shape": "/Game/Phone.Phone",
    "materials": ["/Game/Glass.Glass", None],
}


class Forgotten(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(mock.patch.stopall)
        self.project = a_project(folder.name)
        self.level = {"editor": 1, "level": "/Game/World/World", "parts": {"Phone / Mesh": copy.deepcopy(PHONE)}}
        mock.patch.object(restart_check, "unreal_path", str).start()
        mock.patch.object(restart_check, "Editor", lambda _: mock.Mock(run_file=self.write)).start()

    def write(self, script, file):
        with open(file, "w") as out:
            json.dump(self.level, out)

    def after(self, **changes):
        """What the check says when the level looks like this after a restart. None when it is content."""
        self.level = {"editor": 1, "level": "/Game/World/World", "parts": {"Phone / Mesh": copy.deepcopy(PHONE)}}
        restart_check.COMMANDS["before"](self.project)
        self.level["editor"] = 2
        self.level["parts"]["Phone / Mesh"].update(changes)
        return self.compare()

    def compare(self):
        with contextlib.redirect_stdout(io.StringIO()) as told:
            try:
                restart_check.compare(self.project)
            except SystemExit as stop:
                return told.getvalue() + str(stop)

    def test_a_level_that_stayed_the_same_passes(self):
        self.assertIsNone(self.after())
        self.assertIsNone(self.after(place=[1.2, 2, 100], turn=[0, 0, -0.6, -0.8]))  # the same turn, written the other way

    def test_what_has_no_place_of_its_own_is_compared_in_the_rest(self):
        with mock.patch.dict(PHONE, place=None, turn=None):
            self.assertIsNone(self.after())
            self.assertIn("FAIL visible", self.after(visible=False))
            self.assertIn("FAIL place", self.after(place=[1, 2, 3]))

    def test_everything_that_can_be_forgotten_is_named_with_its_part(self):
        changes = {
            "place": [1, 2, 95],
            "turn": [0, 0, 0, 1],
            "size": [1, 1, 1.1],
            "collision": "QueryAndPhysics",
            "visible": False,
            "shape": None,
            "materials": ["/Game/Grey.Grey", None],
        }
        self.assertEqual(set(changes), set(PHONE))
        for quality, value in changes.items():
            said = self.after(**{quality: value})
            self.assertIn(f"FAIL {quality}: Phone / Mesh", said)
            self.assertIn("1 differences", said)

    def test_what_is_gone_and_what_is_new_is_named(self):
        self.after()
        self.level["parts"] = {"Bag / Mesh": PHONE}
        said = self.compare()
        self.assertIn("FAIL gone: Phone / Mesh", said)
        self.assertIn("FAIL new: Bag / Mesh", said)

    def test_a_comparison_that_could_find_nothing_does_not_pass(self):
        self.assertIn("Nothing was written down", self.compare())
        restart_check.COMMANDS["before"](self.project)
        self.assertIn("still the same editor", self.compare())
        self.level.update(editor=2, level="/Game/Other")
        self.assertIn("Another level", self.compare())
        self.level.update(editor=1, parts={})
        restart_check.COMMANDS["before"](self.project)
        self.level["editor"] = 2
        self.assertIn("no parts", self.compare())


if __name__ == "__main__":
    unittest.main()
