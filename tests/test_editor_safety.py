"""The person's own editor and play session stay theirs, whatever a command asks for.

The stand-in below runs what ue.py really sends, with a pretended Unreal around it. So these tests see what would happen in an
editor, and hold for every way of asking."""

import ast
import asyncio
import contextlib
import io
import json
import sys
import tempfile
import types
import unittest
from unittest import mock

import support  # noqa: F401 - it lets the tests find the tools
import control_server
import ue
from support import a_project

OURS = "E:/Worlds/Mine/Mine.uproject"


class PretendedEditor:
    """Answers like Unreal's control server, and remembers what was done in it."""

    def __init__(self, project_file=OURS, playing=False, can_save=True):
        self.project_file, self.playing, self.can_save, self.done = project_file, playing, can_save, []

    def open_session(self):
        return "session", {"projectFile": self.project_file, "projectName": "Mine"}

    def call(self, session, tool, arguments, timeout):
        if tool != "call_tool":
            return "described", False
        source = arguments["arguments"]["script"]["content"]
        return json.dumps({"returnValue": asyncio.run(self.execute(source))}), False

    async def execute(self, source):
        async def call_tool(name, /, **values):
            self.done.append((name, values))
            return True

        unreal = mock.MagicMock()
        unreal.get_editor_subsystem.return_value.is_in_play_in_editor.return_value = self.playing
        unreal.touch = self.done.append
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages = lambda *_: self.done.append("save") or self.can_save
        unreal.SystemLibrary.quit_editor = lambda: self.done.append("quit")
        tree = ast.parse(source)
        names = {"call_tool": call_tool}
        body, last = ast.Module(tree.body[:-1], []), ast.Expression(tree.body[-1].value)
        with mock.patch.dict(sys.modules, {"unreal": unreal}):
            running = eval(compile(body, "sent", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT), names)
            if isinstance(running, types.CoroutineType):
                await running
            return eval(compile(last, "sent", "eval"), names)


class InAProject(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.project = a_project(folder.name)
        self.project.save_settings()
        self.script = self.project.folder / "step.py"
        self.script.write_text("import unreal\nunreal.touch('step')\nprint('done', ARGS)")
        as_windows = lambda path: "E:\\Worlds\\Mine" + str(path).removeprefix(folder.name).replace("/", "\\")
        mock.patch("project.windows_path", as_windows).start()
        mock.patch("ue.windows_path", as_windows).start()
        self.addCleanup(mock.patch.stopall)

    def ask(self, there, *words):
        """What a person or an agent types, sent to a pretended editor. Returns the message or code with which it stopped, if it did."""
        with mock.patch("ue.ControlServer", lambda *_: there), contextlib.redirect_stdout(io.StringIO()):
            try:
                ue.main([*words, "--project", str(self.project.folder)])
            except SystemExit as stop:
                return stop.code


class Safety(InAProject):
    def changing(self):
        """Every command that changes something in an open editor."""
        return {
            "run": [str(self.script)],
            "exec": ["import unreal\nunreal.touch('snippet')"],
            "tool": ["Some.Toolset.StopPIE"],
            "quit": [],
        }

    HARMLESS = {"launch", "wait", "tools", "world"}  # they start an editor of their own, only look, or change nothing in one

    def test_every_command_is_known_here(self):
        """A new command has to be put in one of the two groups, and so to the test."""
        self.assertEqual(set(ue.COMMANDS), set(self.changing()) | self.HARMLESS)

    def test_each_command_works_in_our_own_project(self):
        for command, words in self.changing().items():
            there = PretendedEditor()
            self.assertFalse(self.ask(there, command, *words), command)
            self.assertTrue(there.done, command)

    def test_while_somebody_plays_no_command_does_anything(self):
        for command, words in self.changing().items():
            there = PretendedEditor(playing=True)
            self.assertIn("Someone is playing", str(self.ask(there, command, *words)), command)
            self.assertEqual(there.done, [], command)

    def test_another_project_is_left_alone_even_with_our_name(self):
        for elsewhere in ("D:/Games/Mine/Mine.uproject", None):
            for command, words in self.changing().items():
                there = PretendedEditor(project_file=elsewhere)
                self.assertIn("Nothing was run", str(self.ask(there, command, *words)), command)
                self.assertEqual(there.done, [], command)

    def test_no_other_file_talks_to_the_editor_directly(self):
        for file in [*support.ROOT.glob("skills/**/*.py"), *support.ROOT.glob("examples/**/*.py")]:
            if file.name not in ("ue.py", "control_server.py"):
                for way in ("ControlServer", "._server", "_open_session", "/mcp"):
                    self.assertNotIn(way, file.read_text(encoding="utf-8"), file)

    def test_waiting_ends_at_once_when_it_cannot_help(self):
        for there, problem in ((PretendedEditor(playing=True), ue.SomeonePlays), (PretendedEditor("D:/Other.uproject"), ue.WrongProject)):
            with mock.patch("ue.time.sleep") as slept, self.assertRaises(problem):
                ue.Editor(self.project, there).wait_until_ready(30)
            slept.assert_not_called()

    def test_an_editor_that_could_not_save_stays_open(self):
        there = PretendedEditor(can_save=False)
        self.assertIn("stays open", str(self.ask(there, "quit")))
        self.assertEqual(there.done, ["save"])

    def test_a_restart_leaves_alone_who_plays_and_what_it_did_not_start(self):
        windows = mock.patch.object(ue, "ask_windows", side_effect=lambda command: "4711" if "Get-Cim" in command else "")
        with windows as asked, mock.patch("ue.time.sleep"), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(ue.SomeonePlays):
                ue.Editor(self.project, PretendedEditor(playing=True)).restart()
            asked.assert_not_called()
            silent = PretendedEditor()
            silent.open_session = mock.Mock(side_effect=ue.EditorNotAnswering("no answer"))
            with self.assertRaisesRegex(ue.EditorNotAnswering, "4711"):
                ue.Editor(self.project, silent).restart(closing=0)
        self.assertFalse([c for (c,), _ in asked.call_args_list if "Stop-Process" in c or "Start-Process" in c])

    def test_an_editor_that_is_still_loading_gets_no_second_one_beside_it(self):
        for there, started in (("4711", 0), ("", 1)):
            answers = lambda command: there if "Get-Cim" in command else "4712"
            with mock.patch.object(ue, "ask_windows", side_effect=answers) as asked, contextlib.redirect_stdout(io.StringIO()):
                ue.Editor(self.project, PretendedEditor()).launch()
            self.assertEqual(sum("Start-Process" in command for (command,), _ in asked.call_args_list), started)

    def test_after_a_crash_of_our_own_editor_no_question_waits_at_the_next_start(self):
        question = self.project.folder / "Saved/Autosaves/PackageRestoreData.json"
        question.parent.mkdir(parents=True)
        question.write_text("{}")
        there, running = PretendedEditor(), [4711]
        there.open_session = mock.Mock(side_effect=[ue.EditorNotAnswering("it hangs"), ("session", {"projectFile": OURS})])

        def windows(command):
            if "Stop-Process" in command:
                running.clear()
            return "\n".join(map(str, running)) if "Get-Cim" in command else "4712"

        editor = ue.Editor(self.project, there)
        editor.started = 4711
        with mock.patch.object(ue, "ask_windows", windows), mock.patch("ue.time.sleep"), contextlib.redirect_stdout(io.StringIO()):
            editor.restart(closing=0)
        self.assertEqual((editor.started, question.exists()), (4712, False))
        self.assertEqual([f.name for f in question.parent.iterdir()], ["PackageRestoreData.after_crash.json"])


class Scripts(InAProject):
    def test_a_failed_script_stops_the_job(self):
        self.script.write_text("raise ValueError('no such mesh')")
        with self.assertRaisesRegex(ue.ScriptFailed, "step.py"):
            ue.Editor(self.project, PretendedEditor()).run_file(self.script)

    def test_an_answer_that_is_not_from_our_script_counts_as_a_failure(self):
        there = PretendedEditor()
        there.call = lambda *_, **__: ("The editor is busy.", False)
        self.assertEqual(ue.Editor(self.project, there).run_script("print(1)"), ue.ScriptResult("The editor is busy.", False))

    def test_a_script_gets_its_arguments_and_the_shared_module(self):
        source = "import in_editor\nprint(PROJECT, WORLD, ARGS, in_editor.VIEW)"
        result = ue.Editor(self.project, PretendedEditor()).run_script(source, arguments=[1, "b"])
        self.assertEqual(result.output.strip(), "E:/Worlds/Mine/ E:/Worlds/Mine/Intermediate/World/ ['1', 'b'] View_")


class Memory(InAProject):
    def windows(self, promised_gb):
        """A pretended Windows with 64 GB of memory, which can promise 120."""

        def tell(whole):
            whole._obj[1:5] = [int(gb * 2**30) for gb in (64, 20, 120, 120 - promised_gb)]

        def tell_own(_, own, size):
            own._obj[9] = 95 * 2**30

        kernel = mock.MagicMock(GlobalMemoryStatusEx=tell, K32GetProcessMemoryInfo=tell_own)
        kernel.GetCurrentProcess.return_value = 1
        return mock.patch("ctypes.windll", mock.Mock(kernel32=kernel), create=True)

    def test_every_script_tells_when_the_memory_runs_out_and_only_then(self):
        for promised_gb, told in ((119, True), (60, False)):
            with self.windows(promised_gb), contextlib.redirect_stderr(io.StringIO()) as beside:
                self.assertFalse(self.ask(PretendedEditor(), "run", str(self.script)))
            self.assertEqual("promised 119 of the 120 GB" in beside.getvalue() and "holds 95 GB" in beside.getvalue(), told)

    def test_a_script_runs_where_memory_cannot_be_asked(self):
        with contextlib.redirect_stderr(io.StringIO()) as beside:
            self.assertFalse(self.ask(PretendedEditor(), "run", str(self.script)))
        self.assertEqual(beside.getvalue(), "")


class Replies(unittest.TestCase):
    def test_a_reply_is_found_plain_or_among_events_and_a_cut_off_one_counts_as_none(self):
        self.assertEqual(control_server.reply_in("Content-Type: application/json", '{"result": 1}'), {"result": 1})
        events = 'data: {"method": "progress"}\n\ndata: {"result": 2}\n'
        self.assertEqual(control_server.reply_in("Content-Type: text/event-stream", events), {"result": 2})
        self.assertIsNone(control_server.reply_in("", ""))
        self.assertIsNone(control_server.reply_in("", '{"result": '))


class Facts(InAProject):
    def test_a_script_reads_the_facts_as_they_are_now(self):
        world = self.project.folder / "my world"
        world.mkdir()
        facts = world / "world.json"
        facts.write_text("1")
        self.assertIsNone(self.ask(None, "world", str(world)))
        self.script.write_text("import unreal\nimport pathlib\nunreal.touch(pathlib.Path(WORLD, 'world.json').read_text())")
        there = PretendedEditor()
        with mock.patch("ue.unreal_folder", lambda path: f"{path}/"):
            self.ask(there, "run", str(self.script))
            facts.write_text("2")
            self.ask(there, "run", str(self.script))
        self.assertEqual(there.done, ["1", "2"])

    def test_a_folder_without_facts_is_no_world(self):
        self.assertIn("no world.json", self.ask(None, "world", str(self.project.folder)))


if __name__ == "__main__":
    unittest.main()
