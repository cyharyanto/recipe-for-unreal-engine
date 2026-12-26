"""The editor reads the world's facts as they are now, from a copy that is never broken, however many scripts start at once."""

import concurrent.futures as cf
import dataclasses
import os
import pathlib
import tempfile
import unittest

from support import a_project


class WorldCopy(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.world = pathlib.Path(folder.name) / "world"
        self.write("world.json", "{}")
        self.write("editor/scene.py", "one")
        self.project = dataclasses.replace(a_project(pathlib.Path(folder.name) / "project"), world=str(self.world))

    def write(self, name, text):
        file = self.world / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def copied(self):
        copy = self.project.world_copy
        return {str(f.relative_to(copy)): f.read_text() for f in copy.rglob("*") if f.is_file()}

    def test_it_follows_the_world_and_leaves_its_history_behind(self):
        self.write(".git/objects/ab", "history")
        self.project.refresh_world_copy()
        self.assertEqual(self.copied(), {"world.json": "{}", "editor/scene.py": "one"})
        self.write("editor/scene.py", "another")
        self.write("film.json", "[]")
        (self.world / "world.json").unlink()
        self.project.refresh_world_copy()
        self.assertEqual(self.copied(), {"editor/scene.py": "another", "film.json": "[]"})

    def test_an_edit_counts_even_when_length_and_date_stay_the_same(self):
        self.project.refresh_world_copy()
        file = self.world / "editor/scene.py"
        date = file.stat().st_mtime_ns
        file.write_text("two")
        os.utime(file, ns=(date, date))
        self.project.refresh_world_copy()
        self.assertEqual(self.copied()["editor/scene.py"], "two")

    def test_what_did_not_change_is_not_written_again(self):
        self.project.refresh_world_copy()
        before = (self.project.world_copy / "world.json").stat().st_ctime_ns
        self.project.refresh_world_copy()
        self.assertEqual((self.project.world_copy / "world.json").stat().st_ctime_ns, before)

    def test_scripts_that_start_at_once_leave_a_whole_copy(self):
        for i in range(60):
            self.write(f"place/{i}.json", str(i))
        with cf.ProcessPoolExecutor(8) as several:
            for job in [several.submit(self.project.refresh_world_copy) for _ in range(24)]:
                job.result()
        self.assertEqual(len(self.copied()), 62)


if __name__ == "__main__":
    unittest.main()
