"""What the tests have in common. Importing it lets them find the tools."""

import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).parent.parent
SCRIPTS = ROOT / "skills/build-unreal-worlds/scripts"
sys.path.insert(0, str(SCRIPTS))


def a_project(folder):
    from project import Project

    return Project(pathlib.Path(folder), "Mine", 8020, "C:\\UE")


def box(x, y, z):
    """The triangles of a box, from its extent along each axis in metres."""
    import trimesh

    return trimesh.creation.box(bounds=np.array([x, y, z]).T).triangles.astype("f4")
