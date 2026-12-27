#!/usr/bin/env python3
"""Drives one project's Unreal editor from WSL.

  ue.py launch                   start the editor for this project, on its own port
  ue.py wait [SECONDS]           wait until it answers and has no slow task running
  ue.py world FOLDER             name the world folder whose facts the editor's scripts read, once for each project
  ue.py run FILE.py [ARGS...]    run a Python file inside the editor
  ue.py exec 'CODE' [ARGS...]    run a snippet
  ue.py tools [TOOLSET]          list the editor's own toolsets, or the tools in one of them
  ue.py tool NAME '{json}'       call one of those tools, such as EditorToolset.EditorAppToolset.IsPIERunning
  ue.py quit                     save everything and close the editor

Add --project FOLDER, or set WORLD_PROJECT. Every script gets PROJECT (the project folder), WORLD (the world folder,
copied into the project) and ARGS, and can `import in_editor` for what such scripts have in common.

Every command that changes the editor is refused in another project, and does not start while somebody plays. All of them go
through Editor.run_script, where both are checked, and a new command goes the same way. A test that needs play mode starts it
in a script, and stops it in the same script.
"""

import base64
import dataclasses
import json
import pathlib
import subprocess
import sys
import time

from command_line import run_command
from control_server import ControlServer, EditorNotAnswering, EditorProblem, RequestRefused
from memory import describe_shortage
from project import unreal_folder, unreal_path, windows_path

INSIDE = pathlib.Path(__file__).parent / "editor"  # what runs inside the editor
RUN_PYTHON = {"toolset_name": "editor_toolset.toolsets.python_scripting.PythonScriptingTools", "tool_name": "execute_python"}
SAVE_ALL = """import unreal
if not unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True):
    raise RuntimeError("Unreal could not save everything. Its log says what.")
print("saved")"""
QUIT = "import unreal\nunreal.SystemLibrary.quit_editor()"
CALL_TOOL = "import json\nprint(json.dumps(await call_tool(ARGS[0], **json.loads(ARGS[1])), indent=1, default=str))"


def warn(text):
    """Beside the output of a script, which others may read as data."""
    if text:
        print(text, file=sys.stderr)


class WrongProject(EditorProblem):
    pass


class SomeonePlays(EditorProblem):
    pass


class ScriptFailed(EditorProblem):
    pass


@dataclasses.dataclass(frozen=True)
class ScriptResult:
    output: str  # what the script printed, and its error when it failed
    succeeded: bool


def ask_windows(command):
    return subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", command], text=True, cwd="/mnt/c").strip()


class Editor:
    def __init__(self, project, server=None):
        self.project, self.started = project, None  # the process of the editor that was started here
        self._server = server or ControlServer(project.port, project.requests)

    # The one way in: whatever changes something in the editor passes through run_script.

    def run_script(self, source, name="snippet", arguments=(), timeout=1500):
        """Runs Python in the editor. A script that fails is reported in the result; run_file stops the job for it."""
        request = {
            "source": source,
            "name": name,
            "arguments": [str(a) for a in arguments],
            "project": unreal_folder(self.project.folder),
            "world": unreal_folder(self.project.world_copy),
            "modules": {"in_editor": (INSIDE / "in_editor.py").read_text(encoding="utf-8")},
        }
        packed = base64.b64encode(json.dumps(request).encode()).decode()
        content = f"REQUEST = {packed!r}\n" + (INSIDE / "guarded_run.py").read_text(encoding="utf-8")
        script = {"script": {"content": content, "language": "Python"}}
        text, failed = self._server.call(self._open_session(), "call_tool", {**RUN_PYTHON, "arguments": script}, timeout)
        try:
            reply = json.loads(base64.b64decode(json.loads(text)["returnValue"].strip("'\"")))
        except (ValueError, KeyError, TypeError, AttributeError):  # Unreal tells in its own words why it did not run the script
            failed = True
        if failed:
            return ScriptResult(text, False)
        if reply["someone_plays"]:
            raise SomeonePlays("Someone is playing in the editor. Wait until they press Esc. Nothing was run.")
        if reply["memory"]:  # told here, because every job passes, also one that no recording watches
            warn(describe_shortage(**reply["memory"]))
        return ScriptResult(reply["output"], reply["succeeded"])

    def _open_session(self):
        """A session with the editor that has this very project open. Another project may share its name or its port."""
        session, instance = self._server.open_session()
        found, ours = instance.get("projectFile"), unreal_path(self.project.unreal_file)
        if not found:
            raise EditorNotAnswering(f"The editor on port {self.project.port} does not say which project it has open. Nothing was run.")
        if found.replace("\\", "/").lower() != ours.lower():
            raise WrongProject(f"Port {self.project.port} belongs to {found}, not to {ours}. Nothing was run.")
        return session

    def run_file(self, file, *arguments):
        """Runs a file and stops the whole job when it fails, so that no later step builds on a broken one."""
        file = pathlib.Path(file)
        self.project.refresh_world_copy()
        result = self.run_script(file.read_text(encoding="utf-8"), file.name, arguments)
        print(result.output.rstrip())
        if not result.succeeded:
            raise ScriptFailed(f"{file.name} failed in the editor.")

    def call_tool(self, name, arguments="{}"):
        return self.run_script(CALL_TOOL, name, [name, arguments])

    def save_and_quit(self):
        saved = self.run_script(SAVE_ALL, "save")
        print(saved.output.rstrip())
        if not saved.succeeded:
            raise ScriptFailed("Saving failed, so the editor stays open.")
        try:
            self.run_script(QUIT, "quit", timeout=60)
        except EditorNotAnswering:
            pass  # it closed before it could reply

    # What follows changes nothing in an open editor.

    def describe_tools(self, toolset=None):
        """The names of all toolsets, or what the tools of one of them do and take."""
        tool, arguments = ("describe_toolsets", {"toolset_names": [toolset], "include_schemas": True}) if toolset else ("list_toolsets", {})
        return self._server.call(self._open_session(), tool, arguments, timeout=60)[0]

    def is_open(self):
        try:
            self._open_session()
        except EditorNotAnswering:
            return False
        return True

    def launch(self):
        """Starts the editor, unless one with this project is there already. While it loads it does not answer, and a second one would
        take the same files and as much memory again."""
        if there := self.processes():
            print("An editor with this project is already there, process", *there)
            return
        program = self.project.engine + r"\Engine\Binaries\Win64\UnrealEditor.exe"
        options = f"'-ModelContextProtocolStartServer','-ModelContextProtocolPort={self.project.port}','-nosplash'"
        file = windows_path(self.project.unreal_file)
        start = f"(Start-Process -PassThru '{program}' -ArgumentList '\"{file}\"',{options}).Id"
        self.started = int(ask_windows(start))
        print("Editor started, process", self.started)

    def processes(self):
        """Every editor with this project, also one that hangs or is still closing."""
        file = windows_path(self.project.unreal_file).lower().replace("'", "''")
        ours = f"$_.CommandLine -and $_.CommandLine.ToLower().Replace('/', '\\').Contains('{file}')"
        editors = "Get-CimInstance Win32_Process -Filter \"Name='UnrealEditor.exe'\""
        return [int(number) for number in ask_windows(f"{editors} | Where-Object {{ {ours} }} | ForEach-Object {{ $_.ProcessId }}").split()]

    def restart(self, closing=200, starting=900):
        """Saves, closes the editor and starts it afresh. One that hangs is ended only when it was started here."""
        crashed = not self.is_open()
        if not crashed:
            self.save_and_quit()
        until = time.monotonic() + closing
        while left := self.processes():
            if time.monotonic() > until:
                if left != [self.started]:
                    raise EditorNotAnswering(
                        f"An editor with this project does not close, process {left}. Close it, and give the command again."
                    )
                print(f"The editor hangs. Process {self.started} is ended.")
                # It may have gone by itself in the meantime, which is no error.
                ask_windows(f"Stop-Process -Id {self.started} -Force -ErrorAction SilentlyContinue; exit 0")
                crashed = True
            time.sleep(4)
        if crashed and self.started:
            self.set_aside_restore_question()
        self.launch()
        self.wait_until_ready(starting)

    def set_aside_restore_question(self):
        """After a crash Unreal asks at its next start which packages to restore, and waits for the answer. Here everything had been saved.
        The question is only put aside: its list and the automatic copies stay in the folder."""
        question = self.project.folder / "Saved/Autosaves/PackageRestoreData.json"
        if question.exists():
            question.replace(question.with_name("PackageRestoreData.after_crash.json"))

    def wait_until_ready(self, seconds=240):
        """Waits out a start. A wrong project or somebody who plays will not pass by waiting, so those are told at once."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            try:
                if self.run_script("print('ready')").succeeded:
                    print("The editor is ready.")
                    return
            except (EditorNotAnswering, RequestRefused):
                pass
            time.sleep(4)
        raise EditorNotAnswering("The editor did not become ready in time.")


def print_and_exit(result):
    print(result.output)
    sys.exit(not result.succeeded)


COMMANDS = {
    "launch": Editor.launch,
    "world": lambda editor, folder: editor.project.use_world(folder),
    "wait": lambda editor, seconds=240: editor.wait_until_ready(float(seconds)),
    "run": Editor.run_file,
    "exec": lambda editor, code, *values: print_and_exit(editor.run_script(code, arguments=values)),
    "tools": lambda editor, toolset=None: print(editor.describe_tools(toolset)),
    "tool": lambda editor, name, values="{}": print_and_exit(editor.call_tool(name, values)),
    "quit": Editor.save_and_quit,
}


def main(arguments):
    run_command(arguments, COMMANDS, __doc__, given=Editor)


if __name__ == "__main__":
    main(sys.argv[1:])
