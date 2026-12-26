"""An option is read the same way by every command, and a forgotten value is named."""

import tempfile
import unittest

import support  # noqa: F401 - it lets the tests find the tools
from command_line import asks_for_help, run_command, take_option
from support import a_project


class Options(unittest.TestCase):
    def test_an_option_is_taken_out_wherever_it_stands(self):
        for words in (["--size", "2880", "spot", "a"], ["spot", "--size", "2880", "a"], ["spot", "a", "--size", "2880"]):
            self.assertEqual(take_option(words, "--size"), ("2880", ["spot", "a"]))
        self.assertEqual(take_option(["spot"], "--size", 1920), (1920, ["spot"]))

    def test_an_option_without_its_value_is_named(self):
        with self.assertRaisesRegex(SystemExit, "--project"):
            take_option(["run", "--project"], "--project")

    def test_naming_only_the_project_shows_the_help(self):
        self.assertTrue(asks_for_help(["--project", "/mnt/e/World"]))
        self.assertFalse(asks_for_help(["wait", "--project", "/mnt/e/World"]))

    def test_a_command_with_a_word_missing_or_too_many_says_how_to_use_it(self):
        ran = []
        commands = {"run": lambda project, file: ran.append(file)}
        with tempfile.TemporaryDirectory() as folder:
            a_project(folder).save_settings()
            for words in (["run"], ["run", "a", "b"], ["walk"]):
                with self.assertRaisesRegex(SystemExit, "how to use it"):
                    run_command([*words, "--project", folder], commands, "how to use it")
            run_command(["run", "a", "--project", folder], commands, "how to use it")
        self.assertEqual(ran, ["a"])


if __name__ == "__main__":
    unittest.main()
