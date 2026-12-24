#!/usr/bin/env python3
"""Drives one project's Unreal editor from WSL.

  ue.py launch                   start the editor for this project, on its own port
  ue.py wait [SECONDS]           wait until it answers and has no slow task running
  ue.py run FILE.py [ARGS...]    run a Python file inside the editor
  ue.py exec 'CODE'              run a snippet
  ue.py tool NAME '{json}'       call a control-server tool directly
  ue.py quit                     save everything and close the editor

Add --project FOLDER, or set WORLD_PROJECT. Every script gets PROJECT (the project folder), WORLD (the world folder,
copied into the project) and ARGS. A script runs only while nobody is playing in the editor.
"""

import base64
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import project as projects

RUN_PYTHON = "editor_toolset.toolsets.python_scripting.PythonScriptingTools"

# Runs inside the editor. The check for a play session comes first, for every script: work done during play is refused
# by the editor half-way, and the person who is playing would lose their session.
WRAPPER = """import io, contextlib, traceback, inspect, ast, base64, unreal
_ns = {"__name__": "__main__", "ARGS": %(args)r, "PROJECT": %(project)r, "WORLD": %(project)r + "Intermediate/World/", "call_tool": call_tool}
_out = io.StringIO()
_ok = True
with contextlib.redirect_stdout(_out):
    try:
        if unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor():
            raise RuntimeError("Someone is playing in the editor. Wait until they press Esc.")
        _code = compile(base64.b64decode(%(source)r).decode("utf-8"), %(name)r, "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        _result = eval(_code, _ns)
        if inspect.isawaitable(_result):
            await _result
    except BaseException:
        _ok = False
        print(traceback.format_exc())
("OK" if _ok else "FAILED") + chr(10) + _out.getvalue()
"""


class Editor:
    def __init__(self, folder):
        self.folder = pathlib.Path(folder)
        self.settings = projects.settings(folder)
        self.url = f"http://127.0.0.1:{self.settings['port']}/mcp"

    def post(self, body, session=None, timeout=60):
        """One request. It goes through Windows' own curl, because WSL's 127.0.0.1 is usually another computer's."""
        folder = self.folder / "Intermediate" / "ue"
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", dir=folder, suffix=".json", delete=False) as f:
            json.dump(body, f)
        command = ["curl.exe", "-s", "-i", "-m", str(timeout), self.url, "-H", "Content-Type: application/json"]
        command += [
            "-H",
            "Accept: application/json, text/event-stream",
            "--data-binary",
            "@" + projects.windows(f.name),
        ]
        if session:
            command += ["-H", f"Mcp-Session-Id: {session}"]
        try:
            reply = subprocess.run(command, capture_output=True, cwd="/mnt/c").stdout.decode("utf-8", "replace")
        finally:
            os.unlink(f.name)
        head, _, text = reply.replace("\r\n", "\n").partition("\n\n")
        for line in head.split("\n"):
            if line.lower().startswith("mcp-session-id"):
                session = line.split(":", 1)[1].strip()
        if "event-stream" in head.lower():
            events = [json.loads(line[5:]) for line in text.split("\n") if line.startswith("data:") and line[5:].strip()]
            text = json.dumps(next((e for e in events if "result" in e or "error" in e), {}))
        return session, (json.loads(text) if text.strip() else None)

    def connect(self):
        hello = {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "world-recipe", "version": "1"},
        }
        session, reply = self.post({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": hello}, timeout=8)
        if not reply:
            raise SystemExit(f"The editor is not answering on port {self.settings['port']}. Start it with: ue.py launch")
        open_now = reply["result"].get("_meta", {}).get("com.epicgames.unrealengine/instance", {}).get("projectName")
        if open_now != self.settings["name"]:
            raise SystemExit(
                f"Port {self.settings['port']} belongs to the project {open_now!r}, not {self.settings['name']!r}. Nothing was run."
            )
        self.post({"jsonrpc": "2.0", "method": "notifications/initialized"}, session)
        return session

    def tool(self, name, arguments, timeout=1500):
        request = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
        _, reply = self.post(request, self.connect(), timeout)
        if reply is None:
            raise SystemExit("The editor sent no reply. It is busy with something long, or it closed.")
        if "error" in reply:
            raise SystemExit("The editor refused: " + json.dumps(reply["error"])[:4000])
        result = reply["result"]
        return "\n".join(c.get("text", "") for c in result.get("content", [])), result.get("isError", False)

    def python(self, source, name="snippet", args=()):
        """Runs source in the editor. Returns (what it printed, whether it worked)."""
        values = {"args": list(args), "project": projects.for_unreal(self.folder), "name": name}
        script = WRAPPER % {**values, "source": base64.b64encode(source.encode()).decode()}
        arguments = {"script": {"content": script, "language": "Python"}}
        text, failed = self.tool("call_tool", {"toolset_name": RUN_PYTHON, "tool_name": "execute_python", "arguments": arguments})
        try:
            text = json.loads(text)["returnValue"]
        except (ValueError, KeyError, TypeError):
            pass
        ok = not failed and text.lstrip("'\"").startswith("OK")
        return text.partition("\n")[2] if ok else text, ok

    def run(self, file, *args):
        """Runs a file and stops the whole job when it fails, so that no later step builds on a broken one."""
        text, ok = self.python(pathlib.Path(file).read_text(encoding="utf-8"), pathlib.Path(file).name, args)
        print(text.rstrip())
        if not ok:
            raise SystemExit(f"{pathlib.Path(file).name} failed in the editor.")

    def launch(self):
        s = self.settings
        program = s["engine"] + r"\Engine\Binaries\Win64\UnrealEditor.exe"
        file = projects.windows(self.folder / f"{s['name']}.uproject")
        options = f"'-ModelContextProtocolStartServer','-ModelContextProtocolPort={s['port']}','-nosplash'"
        start = f"(Start-Process -PassThru '{program}' -ArgumentList '\"{file}\"',{options}).Id"
        print(
            "Editor started, process",
            subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", start], text=True, cwd="/mnt/c").strip(),
        )

    def wait(self, seconds=240):
        end = time.time() + seconds
        while time.time() < end:
            try:
                if self.python("print(1)")[1]:
                    print("The editor is ready.")
                    return
            except (SystemExit, ValueError):
                pass
            time.sleep(4)
        raise SystemExit("The editor did not become ready in time.")

    def share_world(self, world):
        """Gives the editor a copy of the world's facts. The world folder stays the original."""
        target = self.folder / "Intermediate" / "World"
        shutil.rmtree(target, ignore_errors=True)
        shutil.copytree(world, target, ignore=shutil.ignore_patterns("__pycache__"))


def main(argv):
    folder = None
    if "--project" in argv:
        i = argv.index("--project")
        folder = argv[i + 1]
        argv = argv[:i] + argv[i + 2 :]
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return
    editor = Editor(projects.find(folder))
    command, rest = argv[0], argv[1:]
    if command == "launch":
        editor.launch()
    elif command == "wait":
        editor.wait(float(rest[0]) if rest else 240)
    elif command == "run":
        editor.run(*rest)
    elif command == "exec":
        text, ok = editor.python(rest[0], args=rest[1:])
        print(text)
        sys.exit(not ok)
    elif command == "tool":
        text, failed = editor.tool(rest[0], json.loads(rest[1]) if len(rest) > 1 else {})
        print(text)
        sys.exit(failed)
    elif command == "quit":
        text, ok = editor.python("import unreal\nprint('saved', unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True))")
        print(text)
        if not ok:
            raise SystemExit("Saving failed, so the editor stays open.")
        try:
            editor.python("import unreal\nunreal.SystemLibrary.quit_editor()")
        except (SystemExit, ValueError):
            pass
    else:
        raise SystemExit(f"Unknown command {command!r}.\n{__doc__}")


if __name__ == "__main__":
    main(sys.argv[1:])
