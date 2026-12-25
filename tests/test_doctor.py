"""The doctor knows every program that the recipe calls, and tells what to do about each one that is missing."""

import contextlib
import io
import pathlib
import re
import sys
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).parent.parent
SCRIPTS = ROOT / "skills/build-unreal-worlds/scripts"
sys.path.insert(0, str(SCRIPTS))
import doctor

OWN = {"sys.executable", "ffmpeg()", "command", "c", "start"}  # this Python, the ffmpeg that uv brings, and lists built nearby


class Doctor(unittest.TestCase):
    def test_every_program_that_a_script_starts_is_on_its_list(self):
        known = (SCRIPTS / "doctor.py").read_text()
        for file in [*SCRIPTS.rglob("*.py"), *(ROOT / "examples").rglob("*.py")]:
            text = file.read_text()
            started = re.findall(r"subprocess\.\w+\(\s*\[\s*([\w.()]+|\"[^\"]+\")", text) + re.findall(r"command = \[\s*(\"[^\"]+\")", text)
            for program in {s.strip('"') for s in started} - OWN:
                self.assertTrue(f'"{program}"' in known, f"{file.name} starts {program}, and doctor.py does not check it")

    def test_every_tool_of_the_checks_is_on_its_list(self):
        used = set(re.findall(r"command -v (\w+)", (ROOT / "scripts/check.sh").read_text())) - {"uvx"}  # uvx comes with uv
        for program in used:
            self.assertIn(f'"{program}"', (SCRIPTS / "doctor.py").read_text())

    def test_the_libraries_it_names_are_those_that_are_fetched(self):
        for line in (SCRIPTS / "requirements.txt").read_text().split():
            self.assertIn(line.split("==")[0], doctor.FETCHED)

    def test_a_bare_computer_gets_advice_and_a_failure(self):
        with mock.patch.object(doctor.shutil, "which", return_value=None), contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(doctor.main([]), 1)
        self.assertRegex(said.getvalue(), r"MISSING uv: https://")
        self.assertRegex(said.getvalue(), r"MISSING Windows programs from WSL: not reachable: powershell.exe")

    def test_a_card_of_any_maker_is_read_and_a_small_one_gets_advice(self):
        gb = 1024**3
        self.assertIs(doctor.judge_graphics_card([{"name": "Built-in", "bytes": gb}, {"name": "Maker B 16", "bytes": 16 * gb}])[1], True)
        self.assertIn(
            "Maker B 16", doctor.judge_graphics_card([{"name": "Built-in", "bytes": gb}, {"name": "Maker B 16", "bytes": 16 * gb}])[2]
        )
        self.assertIsNone(doctor.judge_graphics_card([{"name": "Small", "bytes": 6 * gb}])[1])
        self.assertIsNone(doctor.judge_graphics_card([{"name": "Old", "bytes": 0}])[1])
        self.assertIsNone(doctor.judge_graphics_card([])[1])

    def test_what_cannot_be_read_is_shown_and_does_not_fail(self):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(doctor.print_checks([("a card", None, "Some card", "compare it")]), [])
        self.assertIn("look    a card: Some card; compare it", said.getvalue())


if __name__ == "__main__":
    unittest.main()
