"""The filmed walk keeps a human pace and starts and ends where its plan says."""

import contextlib
import io
import json
import os
import pathlib
import tempfile
import unittest
from unittest import mock

import numpy as np
from PIL import Image

import support
import film
from filming import camera, cutting, rendering, sections
from support import a_project
from ue import ScriptFailed, SomeonePlays


class Path(unittest.TestCase):
    def test_every_example_walks_at_a_human_pace(self):
        for file in (support.ROOT / "examples").glob("*/film.json"):
            plan = json.loads(file.read_text())
            p = camera.plan_camera(plan)
            speed = np.hypot(np.gradient(p["x"]), np.gradient(p["y"])) * p["fps"]
            self.assertLess(speed.max(), 1.6, file)
            self.assertTrue(30 <= len(p["x"]) / p["fps"] <= 60, file)
            self.assertLess(np.hypot(p["x"][-1] - plan["path"][-1][1], p["y"][-1] - plan["path"][-1][2]), 0.2, file)

    def test_the_same_plan_gives_the_same_walk(self):
        plan = json.loads((support.ROOT / "examples/store-corner/film.json").read_text())
        self.assertEqual(camera.plan_camera(plan), camera.plan_camera(plan))


class Tripod(unittest.TestCase):
    PLAN = {"fps": 30, "eye": 1.5, "fov_deg": 70, "path": [[0, 4, 2], [5, 2, 2]], "look": [[0, 0, 2, 1.5], [5, 0, 2, 1.5]]}

    def test_on_a_tripod_the_camera_stays_square_to_what_it_faces(self):
        p = camera.plan_camera({**self.PLAN, "hand": 0})
        for still in ("bob", "roll", "pitch_add"):
            self.assertEqual(np.ptp(p[still]), 0, still)
        self.assertLess(np.ptp(p["yaw"]), 1e-9)
        self.assertLess(np.ptp(p["y"]), 1e-9)

    def test_in_the_hand_it_moves_a_little(self):
        self.assertGreater(np.ptp(camera.plan_camera(self.PLAN)["yaw"]), 0.1)


class Spin(unittest.TestCase):
    INTO = {"into": [0, 0, 1], "from": 0.8, "fastest": 1.3, "until": 2.1, "turn": 270}
    OUT = {"out_of": [0, 0, 1], "from": -0.5, "fastest": 0, "until": 0.8, "turn": 270}

    def test_two_shots_make_one_movement(self):
        t = np.arange(0, 1.3, 0.001)
        a, b = camera.spin_progress(self.INTO, t), camera.spin_progress(self.OUT, np.arange(0, 1, 0.001))
        speed = np.diff(np.r_[a["spin_turn"], b["spin_turn"] + 270]) / 0.001
        self.assertLess(np.abs(np.diff(speed)).max(), 6)  # no jump at the cut
        self.assertAlmostEqual(t[np.argmax(speed[:1299])], 1.3, delta=0.01)
        self.assertEqual((a["spin_turn"][0], b["spin_turn"][-1]), (0, 0))

    def test_it_is_close_and_looks_straight_at_the_thing_at_the_cut(self):
        a, b = camera.spin_progress(self.INTO, np.array([1.3])), camera.spin_progress(self.OUT, np.array([0.0]))
        for p in (a, b):
            self.assertAlmostEqual(p["spin_near_part"][0], 1, places=3)
            self.assertAlmostEqual(p["spin_look"][0], 1, places=3)


class Rest(unittest.TestCase):
    PLAN = {"fps": 30, "eye": 1.6, "fov_deg": 70, "path": [[0, 0, 0], [10, 0, 0]], "look": [[0, 5, 0, 1.6], [10, 5, 0, 1.6]]}

    def test_somebody_who_stands_and_looks_moves_a_little_and_softly(self):
        p = camera.plan_camera({**self.PLAN, "hand": 0.2})
        self.assertTrue(0.01 < np.ptp(p["y"]) < 0.08)
        self.assertTrue(0.5 < np.ptp(p["yaw"]) < 2.5)
        self.assertLess(np.abs(np.diff(p["yaw"])).max() * 30, 3)

    def test_a_tripod_stands_still(self):
        p = camera.plan_camera({**self.PLAN, "hand": 0})
        self.assertEqual([np.ptp(p[k]) for k in ("x", "y", "bob", "yaw", "pitch_add", "roll")], [0] * 6)


class Gaze(unittest.TestCase):
    PLAN = {"fps": 30, "eye": 1.6, "fov_deg": 70, "hand": 0, "ease": 0.1, "path": [[0, 0, 0], [6, 6, 0]]}

    def angle_to(self, p, x, y):
        return np.degrees(np.arctan2(y - np.array(p["y"]), x - np.array(p["x"])))

    def test_the_eyes_stay_on_their_point_while_the_feet_walk(self):
        p = camera.plan_camera({**self.PLAN, "gaze": [[0, 3, 5, 4, 1.5], [4, 6, 12, 0, 1.5]]})
        self.assertLess(np.abs(np.array(p["yaw"]) - self.angle_to(p, 5, 4))[:90].max(), 0.01)
        self.assertLess(np.abs(np.array(p["yaw"]) - self.angle_to(p, 12, 0))[121:].max(), 0.01)

    def test_the_head_turns_the_short_way(self):
        p = camera.plan_camera({**self.PLAN, "gaze": [[0, 1, -5, 0.5, 1.5], [3, 6, -5, -0.5, 1.5]]})
        self.assertLess(np.ptp(p["yaw"]), 30)


class Join(unittest.TestCase):
    def shots(self, project, **counts):
        for name, count in counts.items():
            (project.film_work / name).mkdir(parents=True)
            for i in range(count):
                (project.film_work / name / f"{i:05d}.png").write_text(f"{name}{i}")

    def test_shots_follow_each_other_in_the_order_given(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = a_project(tmp)
            self.shots(project, a=2, b=3)
            cutting.join_shots(project, ["a", "b"])
            joined = rendering.frame_files(
                project, cutting.join_shots(project, ["b", "a"])
            )  # a second, shorter or other film replaces the first
            self.assertEqual([f.read_text() for f in joined], ["b0", "b1", "b2", "a0", "a1"])
            self.assertEqual(joined[-1].name, "00004.png")

    def test_a_shot_without_frames_is_named(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(SystemExit, "missing"):
            self.shots(a_project(tmp), a=1)
            cutting.join_shots(a_project(tmp), ["a", "missing"])


class Render(unittest.TestCase):
    def test_a_path_that_touches_something_is_not_filmed_even_after_a_good_one(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(rendering, "unreal_path", str):
            path = rendering.CameraPath(a_project(folder))
            path.editor = mock.Mock()
            path.put_in_level({"x": [0, 1]})
            self.assertEqual(path.read(), {"x": [0, 1]})
            path.editor.run_file.side_effect = lambda file, *_: self.refuse(file)
            with self.assertRaises(ScriptFailed):
                path.put_in_level({"x": [2]})
            with self.assertRaisesRegex(SystemExit, "refused"):
                path.read()

    def refuse(self, file):
        if file.name == "film_sequence.py":
            raise ScriptFailed("The camera would touch something")

    def test_a_render_that_failed_or_lost_frames_is_no_success(self):
        for said, frames in (("False", 2), ("True", 1)):
            with tempfile.TemporaryDirectory() as tmp:
                project = a_project(tmp)
                shot = project.film_work / "take"
                shot.mkdir(parents=True)
                for i in range(frames):
                    (shot / f"{i:05d}.png").touch()
                (shot / "done.txt").write_text(said)
                with self.assertRaisesRegex(SystemExit, "without all its frames"):
                    rendering.wait_for_render(project, "take", 2, shot / "done.txt", mock.Mock())

    def test_a_slip_of_the_pen_starts_no_render(self):
        with mock.patch.object(film, "render_shot") as render:
            for word in ("previw", "4k", ""):
                with self.assertRaisesRegex(SystemExit, "Nothing was rendered"):
                    film.render_frames("project", "take", word)
            render.assert_not_called()
            with mock.patch.object(film, "render_in_sections") as in_sections:
                for words in (("--in-sections", "0"), ("--in-sections", "2m"), ("previw", "--in-sections", "20"), ("1920", "20")):
                    with self.assertRaisesRegex(SystemExit, "Nothing was rendered"):
                        film.render_frames("project", "take", *words)
                in_sections.assert_not_called()
                film.render_frames("project", "take", "preview", "--in-sections", "20")
                in_sections.assert_called_with("project", "take", *rendering.DRAFT, 20)
            for how, size, samples in (((), *rendering.FULL), (("preview",), *rendering.DRAFT), (("3840",), 3840, rendering.FULL[1])):
                film.render_frames("project", "take", *how)
                render.assert_called_with("project", "take", size, samples)

    def test_close_views_of_an_earlier_scene_are_gone(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = a_project(tmp)
            old = project.films / "take_spot/002.0s_1a.jpg"
            old.parent.mkdir(parents=True)
            old.touch()
            frame = project.film_work / "take_spot/00900.png"
            frame.parent.mkdir(parents=True)
            Image.new("RGB", (90, 90)).save(frame)
            path = mock.Mock(read=lambda: {"fps": 30})
            with mock.patch.multiple(
                rendering, CameraPath=lambda _: path, CardWatch=mock.MagicMock(), start_render=mock.Mock(), wait_for_render=mock.Mock()
            ):
                rendering.render_close_views(project, "take", ["30"], 90)
            self.assertEqual({view.name.split("_")[0] for view in old.parent.iterdir()}, {"030.0s"})

    def test_a_reviewer_gets_the_whole_walk_in_order_and_no_hint_of_the_place(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as elsewhere:
            project = a_project(tmp)
            (project.film_work / "take").mkdir(parents=True)
            for n in range(100):
                Image.new("RGB", (32, 32)).save(project.film_work / f"take/{n:05d}.png")
            with mock.patch.object(cutting, "CameraPath", lambda _: mock.Mock(read=lambda: {"fps": 10})):
                said = io.StringIO()
                with contextlib.redirect_stdout(said):
                    cutting.save_walk(project, "take", elsewhere, "0.5")
                self.assertIn("20 of 20 moments from 0.0 to 9.5 s", said.getvalue())
                self.assertEqual(sorted(f.name for f in pathlib.Path(elsewhere).iterdir()), [f"walk_{i:03d}.jpg" for i in (1, 2, 3, 4)])
                with contextlib.redirect_stdout(said):
                    cutting.save_walk(project, "take", elsewhere, "0.2", "4", "5")
                self.assertIn("6 of 6 moments from 4.0 to 5.0 s", said.getvalue())
                self.assertEqual(len(list(pathlib.Path(elsewhere).iterdir())), 1, "sheets of an earlier look do not stay")
                with self.assertRaisesRegex(SystemExit, "lies in the project"):
                    cutting.save_walk(project, "take", project.folder / "sheets")
                pathlib.Path(elsewhere, "holiday.jpg").touch()
                with self.assertRaisesRegex(SystemExit, "holds other files"):
                    cutting.save_walk(project, "take", elsewhere)

    def test_a_shot_without_frames_has_no_contact_sheet(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(SystemExit, "no frames yet"):
            cutting.save_contact_sheet(a_project(tmp), "typo")

    def test_a_path_that_was_refused_is_not_filmed(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(SystemExit, "path"):
            rendering.render_shot(a_project(folder), "take", 960, 1)

    def test_it_tells_how_long_the_rest_takes(self):
        self.assertIn("about 90 minutes to go", rendering.describe_progress(120, 5520, 60, 60))
        self.assertEqual(rendering.describe_progress(0, 5520, 0, 60), "0 of 5520 frames")


class InSections(unittest.TestCase):
    """A film of 100 frames at 10 a second, in sections of 4 seconds. The editor below draws small pictures, as bright as the number of its start."""

    COUNT, SIZE = 100, 8

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(mock.patch.stopall)
        self.project, self.asked, self.troubles = a_project(folder.name), [], []
        self.finished = self.project.film_work / "night"
        self.project.film_work.mkdir(parents=True)
        path = rendering.CameraPath(self.project)
        path.file.write_text(json.dumps({"x": [0] * self.COUNT, "fps": 10}))
        path.accepted.touch()
        os.utime(path.file, (1, 1))
        self.editor = mock.Mock()
        self.told = io.StringIO()
        mock.patch.multiple(sections, Editor=lambda _: self.editor, CardWatch=mock.MagicMock(), render_and_wait=self.draw).start()

    def draw(self, project, shot, count, size, samples, first, end):
        self.asked.append((first, end))
        trouble = self.troubles.pop(0) if self.troubles else None
        for frame in range(first, first + 3 if trouble else end):
            Image.new("L", (size, size), len(self.asked)).save(project.film_work / shot / f"{frame:05d}.png")
        if trouble:
            raise trouble

    def film(self):
        with contextlib.redirect_stdout(self.told):
            sections.render_in_sections(self.project, "night", self.SIZE, 1, 4)

    def frames(self):
        return [int(file.stem) for file in rendering.frame_files(self.project, "night")]

    def start_that_drew(self, frame):
        with Image.open(self.finished / f"{frame:05d}.png") as picture:
            return picture.getpixel((0, 0))

    def test_the_whole_film_is_there_and_each_section_had_an_editor_that_was_just_started(self):
        self.film()
        self.assertEqual(self.frames(), list(range(self.COUNT)))
        self.assertEqual(self.asked, [(0, 40), (35, 80), (75, 100)])  # half a second earlier, except at the beginning
        self.assertEqual(self.editor.restart.call_count, 3)
        self.editor.run_file.assert_called_once_with(rendering.INSIDE / "check_film_clock.py")
        self.assertEqual(sorted(f.name for f in self.project.film_work.iterdir() if f.is_dir()), ["night"])

    def test_the_pictures_right_after_a_start_are_not_in_the_film(self):
        self.film()
        self.assertEqual([self.start_that_drew(frame) for frame in (34, 35, 39, 40, 79, 80)], [1, 1, 1, 2, 2, 3])

    def test_a_crash_costs_one_section(self):
        self.troubles = [None, SystemExit("No new frame arrives."), None]
        self.film()
        self.assertEqual(self.asked, [(0, 40), (35, 80), (35, 80), (75, 100)])
        self.assertEqual(self.frames(), list(range(self.COUNT)))
        self.assertIn("tried again", self.told.getvalue())

    def test_it_gives_up_in_the_end_and_the_same_command_goes_on_from_there(self):
        self.troubles = [None] + [SystemExit("No new frame arrives.")] * sections.TRIES
        with self.assertRaisesRegex(SystemExit, "No new frame"):
            self.film()
        self.assertEqual(self.frames(), list(range(40)))
        self.asked.clear()
        self.film()
        self.assertEqual(self.asked, [(35, 80), (75, 100)])
        self.assertEqual(self.frames(), list(range(self.COUNT)))

    def test_what_another_try_cannot_mend_ends_the_night_at_once(self):
        for trouble in (rendering.MaterialIsBroken("cannot compile /Game/Tiles"), SomeonePlays("Someone is playing")):
            self.asked.clear()
            self.troubles = [trouble]
            with self.assertRaises(type(trouble)):
                self.film()
            self.assertEqual(len(self.asked), 1)

    def test_a_frame_that_was_lost_is_made_again_and_no_other(self):
        self.film()
        (self.finished / "00050.png").unlink()
        self.asked.clear()
        self.film()
        self.assertEqual(self.asked, [(45, 51)])
        self.assertEqual(self.frames(), list(range(self.COUNT)))

    def test_it_ends_when_it_is_asked_to_and_keeps_what_is_finished(self):
        def ask(*_):
            if len(self.asked) == 1:
                with contextlib.redirect_stdout(self.told):
                    rendering.stop_render(self.project, "night")

        self.editor.restart.side_effect = ask
        with self.assertRaisesRegex(SystemExit, "asked to stop"):
            self.film()
        self.assertEqual((self.asked, self.frames()), ([(0, 40)], list(range(40))))
        self.editor.restart.side_effect = None
        self.film()  # no order to stop is left behind
        self.assertEqual(self.frames(), list(range(self.COUNT)))

    def test_frames_of_another_film_do_not_pass_for_this_one(self):
        self.film()
        self.asked.clear()
        with mock.patch.object(self, "SIZE", 16), self.assertRaisesRegex(SystemExit, "not 16 pixels wide"):
            self.film()
        os.utime(rendering.CameraPath(self.project).file)
        for frame in self.finished.glob("*.png"):
            os.utime(frame, (5, 5))
        with self.assertRaisesRegex(SystemExit, "older than the camera path"):
            self.film()
        self.assertEqual(self.asked, [])

    def test_whatever_moves_in_a_material_reads_the_clock_of_the_film(self):
        """With a clock of its own it would jump where two sections join."""
        for file in [*support.SCRIPTS.glob("editor/*.py"), *support.ROOT.glob("examples/**/*.py")]:
            if file.name != "in_editor.py":
                self.assertNotRegex(file.read_text(encoding="utf-8"), r"""add_node\([^()]*["']Time["']""", file)


class BrokenMaterial(unittest.TestCase):
    LINE = "[2026.12.26-06.15.45:812][984]LogShaderCompilers: Warning: Failed to compile Material {} for platform PCD3D_SM6, Default Material will be used in game.\n"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.project = a_project(folder.name)
        self.project.editor_logs.mkdir(parents=True)
        self.file = self.project.editor_logs / "Mine_2.log"
        self.write(self.LINE.format("/Game/Old.Old"))

    def write(self, text):
        with self.file.open("a") as file:
            file.write(text)

    def test_a_render_stops_and_names_the_material(self):
        def start(project, shot, *_):
            self.write(self.LINE.format("/Game/World/Materials/MI_Tiles.MI_Tiles") * 3)
            return project.film_work / shot / "done.txt"  # which never comes

        with mock.patch.object(rendering, "start_render", start), mock.patch.object(rendering.time, "sleep"):
            with self.assertRaisesRegex(SystemExit, "compile /Game/World/Materials/MI_Tiles and"):
                rendering.render_and_wait(self.project, "take", 5, 960, 1, 0, 5)

    def test_a_render_that_nobody_waits_for_is_ended(self):
        def start(project, shot, *_):
            folder = project.film_work / shot
            folder.mkdir(parents=True)
            self.write(self.LINE.format("/Game/Broken.Broken"))
            return folder / "done.txt"

        def editor(_):  # it looks from time to time, ends when it is asked to, and says so
            for asked in self.project.film_work.glob("*/stop.txt"):
                asked.unlink()
                (asked.parent / "done.txt").write_text("False")

        with mock.patch.object(rendering, "start_render", start), mock.patch.object(rendering.time, "sleep", editor):
            with self.assertRaisesRegex(SystemExit, "/Game/Broken"):
                rendering.render_and_wait(self.project, "take", 5, 960, 1, 0, 5)
        self.assertEqual([f.name for f in (self.project.film_work / "take").iterdir()], ["done.txt"])

    def test_a_render_that_does_not_answer_leaves_no_order_behind(self):
        (self.project.film_work / "take").mkdir(parents=True)
        with mock.patch.object(rendering, "PATIENCE", 0):
            rendering.stop_render(self.project, "take")
        self.assertEqual(list((self.project.film_work / "take").iterdir()), [])

    def test_what_was_broken_before_the_render_and_is_mended_does_not_count(self):
        log = rendering.EditorLog(self.project)
        self.write("LogMovieRenderPipeline: all is well\n")
        log.stop_at_broken_material()

    def test_a_line_that_is_still_being_written_is_read_when_it_is_whole(self):
        log, line = rendering.EditorLog(self.project), self.LINE.format("/Game/New.New")
        self.write(line[:95])
        log.stop_at_broken_material()
        self.write(line[95:])
        with self.assertRaisesRegex(SystemExit, "/Game/New"):
            log.stop_at_broken_material()


if __name__ == "__main__":
    unittest.main()
