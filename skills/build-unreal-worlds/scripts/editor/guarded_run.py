"""Runs inside the editor around every script that ue.py sends. ue.py puts the line REQUEST = '...' in front of it.

The check for a play session is made here, in the editor and in the same moment as the run. Work done during play is refused
by the editor half-way, and the person who is playing would lose their session. A script may start play itself, to test.
"""

import ast
import base64
import contextlib
import inspect
import io
import json
import sys
import traceback
import types
import unreal

_request = json.loads(base64.b64decode(REQUEST))
_reply = {"someone_plays": unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor(), "succeeded": False}
_output = io.StringIO()
if not _reply["someone_plays"]:
    with contextlib.redirect_stdout(_output):
        try:
            for _name, _source in _request["modules"].items():  # afresh each time, so that an edited one is never stale
                sys.modules[_name] = types.ModuleType(_name)
                exec(compile(_source, _name + ".py", "exec"), sys.modules[_name].__dict__)
            _names = {"__name__": "__main__", "call_tool": call_tool}
            _names |= {"PROJECT": _request["project"], "WORLD": _request["world"], "ARGS": _request["arguments"]}
            _code = compile(_request["source"], _request["name"], "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
            _result = eval(_code, _names)
            if inspect.isawaitable(_result):
                await _result
            _reply["succeeded"] = True
        except BaseException:
            print(traceback.format_exc())
_reply["output"] = _output.getvalue()
base64.b64encode(json.dumps(_reply).encode()).decode()
