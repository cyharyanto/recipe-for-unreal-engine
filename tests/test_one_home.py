"""What has to be written twice says the same both times."""

import re
import unittest

import support


PINNED = dict(line.split("==") for line in (support.SCRIPTS / "requirements.txt").read_text().split())


class OneHome(unittest.TestCase):
    def test_both_kinds_of_harness_get_the_same_critic(self):
        text = (support.ROOT / ".claude/agents/scene-critic.md").read_text().split("---\n", 2)[2]
        recipe = (support.ROOT / "agents/scene-critic.yaml").read_text().split("content: |\n", 1)[1]
        self.assertEqual([line.strip() for line in text.split("\n") if line], [line.strip() for line in recipe.split("\n") if line])

    def test_a_tool_that_runs_alone_gets_the_versions_that_the_checks_use(self):
        for file in support.SCRIPTS.glob("*.py"):
            for listed in re.findall(r"^# dependencies = \[(.*)\]$", file.read_text(), re.M):
                for name, version in re.findall(r'"([\w-]+)(?:==([\w.]+))?"', listed):
                    self.assertTrue(version, f"{file.name}: {name} has no version")
                    self.assertEqual(version, PINNED.get(name, version), f"{file.name}: {name}")

    def test_the_doctor_names_every_library(self):
        import doctor

        for name in PINNED:
            self.assertIn(name, doctor.FETCHED)


if __name__ == "__main__":
    unittest.main()
