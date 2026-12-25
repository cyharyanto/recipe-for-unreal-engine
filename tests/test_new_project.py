"""A new project gets every part of the walking template that the other parts refer to."""

import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "skills/build-unreal-worlds/scripts"))
import new_project


class Template(unittest.TestCase):
    def test_the_mannequin_and_the_input_come_with_the_walker(self):
        with tempfile.TemporaryDirectory() as tmp:
            templates, folder = pathlib.Path(tmp) / "Templates", pathlib.Path(tmp) / "Project"
            for file in (
                "TP_FirstPersonBP/Content/FirstPerson/Blueprints/walker",
                "TP_FirstPersonBP/Content/FirstPerson/Anims/anim",
                "TP_FirstPersonBP/Config/DefaultInput.ini",
                "TemplateResources/High/Input/Content/Actions/look",
                "TemplateResources/High/Characters/Content/Mannequins/Meshes/skeleton",
            ):
                (templates / file).parent.mkdir(parents=True, exist_ok=True)
                (templates / file).write_text("x")
            folder.mkdir()
            new_project.copy_template(templates, folder)
            for file in (
                "FirstPerson/Blueprints/walker",
                "FirstPerson/Anims/anim",
                "Input/Actions/look",
                "Characters/Mannequins/Meshes/skeleton",
            ):
                self.assertTrue((folder / "Content" / file).exists(), file)
            self.assertTrue((folder / "Config/DefaultInput.ini").exists())


if __name__ == "__main__":
    unittest.main()
