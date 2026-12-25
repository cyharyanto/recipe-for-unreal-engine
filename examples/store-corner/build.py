#!/usr/bin/env python3
"""Builds the store corner in an Unreal project. Every step can be run again by itself.

  build.py --project /mnt/e/MyCorner             everything, in order
  build.py --project /mnt/e/MyCorner STEP...     only these steps
  build.py --out FOLDER check                    geometry and its checks only, without Unreal

Steps: fetch, generate, check, start, surfaces, meshes, scans, scene, plant, look, walk
"""

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = HERE.parents[1] / "skills" / "build-unreal-worlds" / "scripts"
sys.path.insert(0, str(TOOLS))
from project import Project
from ue import INSIDE, Editor

LIBRARIES = (TOOLS / "requirements.txt").read_text().split()
GENERATORS = ["greybox", "street", "shop", "store", "litter", "plants", "sign", "sound"]
MANIFESTS = [f"manifest_{part}.json" for part in ("street", "ground", "walk", "wall", "fence", "shop", "store", "litter")]


def start_python(project, *args):
    """Starts a script of this world with its libraries. With uv they stay out of your system; without it, install requirements.txt."""
    env = {**os.environ, "WORLD_DIR": str(HERE), "WORLD_PROJECT": str(project.folder), "PYTHONPATH": f"{TOOLS}{os.pathsep}{HERE / 'place'}"}
    have_uv = shutil.which("uv") is not None
    runner = ["uv", "run", "-q", *(w for lib in LIBRARIES for w in ("--with", lib)), "python"] if have_uv else [sys.executable]
    return subprocess.Popen(
        [*runner, *map(str, args)], env=env, cwd=HERE / "place", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )


def finish(job, name):
    """What the script printed. A script that failed stops the build."""
    text = job.communicate()[0]
    if job.returncode:
        raise SystemExit(f"{text}\n{name} failed.")
    return text


def generate_shapes(project):
    """Makes all meshes, plant lists, pictures and sounds from the world's facts. The generators run side by side."""
    project.generated_shapes.mkdir(parents=True, exist_ok=True)
    print(finish(start_python(project, "checks.py"), "checks.py").rstrip())
    jobs = [(g, start_python(project, f"{g}.py")) for g in GENERATORS]
    for name, job in jobs:
        finish(job, name)
    print("Generated:", ", ".join(GENERATORS))


def check_joins(project):
    job = start_python(project, TOOLS / "joins.py", project.generated_shapes, HERE / "joins.json")
    print(finish(job, "joins.py").rstrip())


def import_scans(editor, project):
    """Imports the scanned models one by one, and stops when a model's size is not the one the planting was made for."""
    expected = json.loads((HERE / "scan_sizes.json").read_text())
    for name in sorted({size["path"].split("/")[4] for size in expected.values()}):
        editor.run_file(INSIDE / "import_scans.py", name)
    found = json.loads((project.generated_shapes / "scan_sizes.json").read_text())
    for name, size in expected.items():
        got = found.get(name)
        if not got or max(abs(a - b) for k in ("lo", "hi") for a, b in zip(size[k], got[k])) > 0.002:
            raise SystemExit(f"{name} has another size than the planting was made for: {got}")
    print(f"All {len(expected)} scanned models have their expected size.")


def start_editor(editor):
    if not editor.is_open():
        editor.launch()
    editor.wait_until_ready()


def import_meshes(editor):
    editor.run_file(INSIDE / "import_meshes.py", "manifest_greybox.json", "GB_Wall")
    for manifest in MANIFESTS:
        editor.run_file(INSIDE / "import_meshes.py", manifest)


def build_level(editor):
    editor.run_file(HERE / "editor/scene.py", "CN_", "props", "CN_Plants")
    editor.run_file(INSIDE / "visitor.py")


def run_recipe_script(script, *arguments, project):
    """A script of the skill with libraries of its own, which uv fetches."""
    subprocess.run(["uv", "run", "-q", TOOLS / script, *arguments, "--project", project.folder], check=True)


STEPS = {  # in order; each gets the project and its editor
    "fetch": lambda project, editor: run_recipe_script("fetch_assets.py", HERE, project=project),
    "generate": lambda project, editor: generate_shapes(project),
    "check": lambda project, editor: check_joins(project),
    "start": lambda project, editor: start_editor(editor),
    "surfaces": lambda project, editor: editor.run_file(HERE / "editor/materials.py"),
    "meshes": lambda project, editor: import_meshes(editor),
    "scans": lambda project, editor: import_scans(editor, project),
    "scene": lambda project, editor: build_level(editor),
    "plant": lambda project, editor: editor.run_file(INSIDE / "plant.py"),
    "look": lambda project, editor: run_recipe_script("look.py", "built", "0_overview", "2_shop", "c_lamp", "c_pipe", project=project),
    "walk": lambda project, editor: editor.run_file(HERE / "editor/walk_test.py"),
}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("steps", nargs="*", metavar="STEP")
    p.add_argument("--project")
    p.add_argument("--out", type=pathlib.Path, help="a folder for generated files, when there is no Unreal project")
    a = p.parse_args()
    unknown = set(a.steps) - set(STEPS)
    if unknown:
        raise SystemExit(f"No such step: {', '.join(unknown)}. Steps: {', '.join(STEPS)}")
    if a.out:
        shapes_only = Project(a.out.resolve(), name="", port=0, engine="")
        generate_shapes(shapes_only)
        check_joins(shapes_only)
        return
    project = Project.find(a.project)
    editor = Editor(project)
    project.copy_world(HERE)
    for step in a.steps or STEPS:
        print(f"== {step}", flush=True)
        STEPS[step](project, editor)


if __name__ == "__main__":
    main()
