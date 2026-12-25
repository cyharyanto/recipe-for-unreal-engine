"""Finds the Unreal project that a command is about, and holds its settings.

The world's facts and rules live in a world folder, such as examples/store-corner. The Unreal project is a separate
folder that new_project.py makes. It holds everything heavy: downloads, meshes, the level, caches and captures.
"""

import json
import os
import pathlib
import subprocess

SETTINGS = "world.local.json"


def find(start=None):
    """The project named by WORLD_PROJECT, or the folder you are in, or one above it."""
    here = pathlib.Path(start or os.environ.get("WORLD_PROJECT") or os.getcwd()).resolve()
    for folder in (here, *here.parents):
        if (folder / SETTINGS).exists():
            return folder
    raise SystemExit(f"No Unreal project at {here}. Name it with --project or WORLD_PROJECT, or make one with new_project.py.")


def settings(project):
    return json.loads((pathlib.Path(project) / SETTINGS).read_text(encoding="utf-8"))


def windows(path):
    """A WSL path as Windows programs know it."""
    return subprocess.check_output(["wslpath", "-w", str(path)], text=True).strip()


def for_unreal(path):
    """The same with forward slashes and one at the end, which Unreal's Python prefers."""
    return windows(path).replace("\\", "/").rstrip("/") + "/"
