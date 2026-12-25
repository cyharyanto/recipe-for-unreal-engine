"""The line to Unreal's control server (Model Context Protocol over HTTP). It carries messages and decides nothing.

ue.Editor is the way to use it: there every command is checked before it runs.
"""

import json
import os
import subprocess
import tempfile

from project import windows_path

INSTANCE = "com.epicgames.unrealengine/instance"  # where the server tells which editor and project it belongs to
GREETING = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "world-recipe", "version": "1"}}


class EditorProblem(SystemExit):
    """Something between us and the editor. Nobody has to catch it: uncaught, it ends the job and tells the person why."""


class EditorNotAnswering(EditorProblem):
    pass


class RequestRefused(EditorProblem):
    pass


class ControlServer:
    def __init__(self, port, message_folder):
        self.port, self.message_folder = port, message_folder

    def open_session(self):
        """(session, what the editor says about itself)."""
        session, reply = self._send("initialize", GREETING, timeout=8)
        if not reply or "result" not in reply:
            raise EditorNotAnswering(f"The editor is not answering on port {self.port}. Start it with: ue.py launch")
        self._send("notifications/initialized", session=session, wants_reply=False)
        return session, reply["result"].get("_meta", {}).get(INSTANCE, {})

    def call(self, session, tool, arguments, timeout):
        """(the tool's text, whether it failed)."""
        _, reply = self._send("tools/call", {"name": tool, "arguments": arguments}, session, timeout)
        if not reply:
            raise EditorNotAnswering("The editor sent no reply. It is busy with something long, or it closed.")
        if "error" in reply:
            raise RequestRefused("The editor refused: " + json.dumps(reply["error"])[:4000])
        result = reply["result"]
        return "\n".join(part.get("text", "") for part in result.get("content", [])), result.get("isError", False)

    def _send(self, method, parameters=None, session=None, timeout=60, wants_reply=True):
        message = {"jsonrpc": "2.0", "method": method}
        message |= {"params": parameters} if parameters is not None else {}
        message |= {"id": 1} if wants_reply else {}
        self.message_folder.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", dir=self.message_folder, suffix=".json", delete=False) as file:
            json.dump(message, file)
        try:
            answer = self._post_file(file.name, session, timeout)
        finally:
            os.unlink(file.name)
        head, _, body = answer.replace("\r\n", "\n").partition("\n\n")
        return session_in(head) or session, reply_in(head, body)

    def _post_file(self, file, session, timeout):
        """Through Windows' own curl, because WSL's 127.0.0.1 is usually another computer's."""
        command = ["curl.exe", "-s", "-i", "-m", str(timeout), f"http://127.0.0.1:{self.port}/mcp"]
        command += ["-H", "Content-Type: application/json", "-H", "Accept: application/json, text/event-stream"]
        command += ["-H", f"Mcp-Session-Id: {session}"] if session else []
        command += ["--data-binary", "@" + windows_path(file)]
        return subprocess.run(command, capture_output=True, cwd="/mnt/c").stdout.decode("utf-8", "replace")


def session_in(head):
    for line in head.split("\n"):
        if line.lower().startswith("mcp-session-id"):
            return line.split(":", 1)[1].strip()
    return None


def reply_in(head, body):
    """The one reply, whether the server sent it plainly or as a stream of events. None when there is none."""
    try:
        if "event-stream" not in head.lower():
            return json.loads(body) if body.strip() else None
        events = [json.loads(line[5:]) for line in body.split("\n") if line.startswith("data:") and line[5:].strip()]
    except ValueError:  # cut off, because the editor closed or was too slow
        return None
    return next((e for e in events if "result" in e or "error" in e), None)
