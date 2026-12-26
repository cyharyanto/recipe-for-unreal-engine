"""An Unreal project that holds a world: its settings, and where everything in it lies.

The world's facts and rules live in a world folder, such as examples/store-corner. The Unreal project is a separate
folder that new_project.py makes. It holds everything heavy: downloads, meshes, the level, caches and captures.
"""

import dataclasses
import json
import os
import pathlib
import shutil
import subprocess

SETTINGS_FILE = "world.local.json"


@dataclasses.dataclass(frozen=True)
class Project:
    folder: pathlib.Path  # enough by itself for making the geometry, which needs no Unreal
    name: str = ""
    port: int = 0  # of the control server in this project's own editor
    engine: str = ""  # the engine's folder, as Windows writes it
    world: str = ""  # the world folder, which holds the facts

    @classmethod
    def open(cls, folder):
        folder = pathlib.Path(folder)
        settings = json.loads((folder / SETTINGS_FILE).read_text(encoding="utf-8"))
        return cls(folder, settings["name"], settings["port"], settings["engine"], settings.get("world", ""))

    @classmethod
    def find(cls, start=None):
        """The project in the folder `start`, else in WORLD_PROJECT, else in the folder you are in, or in one above it."""
        here = pathlib.Path(start or os.environ.get("WORLD_PROJECT") or os.getcwd()).resolve()
        for folder in (here, *here.parents):
            if (folder / SETTINGS_FILE).exists():
                return cls.open(folder)
        raise SystemExit(f"No Unreal project at {here}. Name it with --project or WORLD_PROJECT, or make one with new_project.py.")

    def save_settings(self):
        settings = {"name": self.name, "port": self.port, "engine": self.engine, "world": self.world}
        (self.folder / SETTINGS_FILE).write_text(json.dumps(settings, indent=1), encoding="utf-8")

    def use_world(self, folder):
        """Remembers which world folder this project shows. Returns the project that knows it."""
        folder = pathlib.Path(folder).resolve()
        if not (folder / "world.json").exists():
            raise SystemExit(f"There is no world.json in {folder}.")
        project = dataclasses.replace(self, world=str(folder))
        project.save_settings()
        return project

    def refresh_world_copy(self):
        """Gives the editor the facts as they are now. The world folder stays the original."""
        if self.world:
            shutil.rmtree(self.world_copy, ignore_errors=True)
            shutil.copytree(self.world, self.world_copy, ignore=shutil.ignore_patterns("__pycache__"))

    # Every place in the project that a tool outside the editor uses has its name here.

    @property
    def unreal_file(self):
        return self.folder / f"{self.name}.uproject"

    @property
    def source_assets(self):
        return self.folder / "Source_Assets"

    @property
    def generated_shapes(self):
        return self.source_assets / "gen"

    @property
    def textures(self):
        return self.source_assets / "textures"

    @property
    def sound(self):
        return self.source_assets / "sound"

    @property
    def world_copy(self):
        """The world's facts, where the editor can read them."""
        return self.folder / "Intermediate/World"

    @property
    def requests(self):
        """Messages on their way to the editor."""
        return self.folder / "Intermediate/ue"

    @property
    def editor_logs(self):
        return self.folder / "Saved/Logs"

    @property
    def film_work(self):
        return self.folder / "Intermediate/film"

    @property
    def films(self):
        return self.folder / "Captures/film"

    @property
    def step_pictures(self):
        return self.folder / "Captures/steps"

    @property
    def light_pictures(self):
        return self.folder / "Captures/gi"

    @property
    def recordings(self):
        """What monitor.py saw of the graphics card."""
        return self.folder / "Saved/Monitor"


def windows_path(path):
    """A WSL path as Windows programs know it."""
    return subprocess.check_output(["wslpath", "-w", str(path)], text=True).strip()


def wsl_path(path):
    """A Windows path as WSL knows it."""
    return pathlib.Path(subprocess.check_output(["wslpath", "-u", str(path)], text=True).strip())


def unreal_path(path):
    """A WSL path with forward slashes, which Unreal's Python prefers."""
    return windows_path(path).replace("\\", "/")


def unreal_folder(path):
    """The same for a folder, with the slash at the end that scripts in the editor count on."""
    return unreal_path(path).rstrip("/") + "/"
