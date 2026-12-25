"""The person's own editor and play session stay theirs, whatever a script asks for."""

import ast
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "skills/build-unreal-worlds/scripts"))
import ue


class Safety(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        settings = {"name": "Mine", "port": 8020, "engine": "C:\\UE"}
        (pathlib.Path(self.folder.name) / "world.local.json").write_text(json.dumps(settings))
        self.editor = ue.Editor(self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def answer(self, project):
        meta = {"com.epicgames.unrealengine/instance": {"projectName": project}}
        return mock.Mock(return_value=("s", {"result": {"_meta": meta}}))

    def test_an_editor_with_another_project_is_refused(self):
        self.editor.post = self.answer("TheirGame")
        with self.assertRaisesRegex(SystemExit, "TheirGame"):
            self.editor.connect()

    def test_our_own_project_is_accepted(self):
        self.editor.post = self.answer("Mine")
        self.assertEqual(self.editor.connect(), "s")

    def test_play_is_checked_before_any_script_starts(self):
        wrapper = ue.WRAPPER % {"args": [], "project": "E:/X/", "name": "x.py", "source": ""}
        ast.parse(wrapper.replace("await ", ""))
        self.assertLess(wrapper.index("is_in_play_in_editor"), wrapper.index("eval("))

    def test_a_failed_script_stops_the_job(self):
        self.editor.python = lambda *a: ("Traceback", False)
        with self.assertRaises(SystemExit):
            self.editor.run(__file__)


if __name__ == "__main__":
    unittest.main()
