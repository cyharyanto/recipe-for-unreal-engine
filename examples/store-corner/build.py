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
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = HERE.parents[1] / "skills" / "build-unreal-worlds" / "scripts"
sys.path.insert(0, str(TOOLS))
import project as projects
from ue import Editor

LIBRARIES = (TOOLS / "requirements.txt").read_text().split()
GENERATORS = ["greybox", "street", "shop", "store", "litter", "plants", "sign", "sound"]
MANIFESTS = "manifest_street.json,manifest_ground.json,manifest_walk.json,manifest_wall.json,manifest_fence.json,manifest_shop.json,manifest_store.json,manifest_litter.json"
STEPS = ["fetch", "generate", "check", "start", "surfaces", "meshes", "scans", "scene", "plant", "look", "walk"]


def python(folder, *args, wait=True):
    """Runs a generator with its libraries. With uv they stay out of your system; without it, install requirements.txt."""
    env = {**os.environ, "WORLD_DIR": str(HERE), "WORLD_PROJECT": str(folder), "PYTHONPATH": f"{TOOLS}{os.pathsep}{HERE / 'place'}"}
    have_uv = subprocess.run(["which", "uv"], capture_output=True).returncode == 0
    runner = ["uv", "run", "-q", *(w for lib in LIBRARIES for w in ("--with", lib)), "python"] if have_uv else [sys.executable]
    job = subprocess.Popen(
        [*runner, *map(str, args)], env=env, cwd=HERE / "place", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    return finish(job, args[0]) if wait else job


def finish(job, name):
    text = job.communicate()[0]
    if job.returncode:
        raise SystemExit(f"{text}\n{name} failed.")
    return text


def generate(folder):
    (folder / "Source_Assets/gen").mkdir(parents=True, exist_ok=True)
    print(python(folder, "checks.py").rstrip())
    jobs = [(g, python(folder, f"{g}.py", wait=False)) for g in GENERATORS]
    for name, job in jobs:
        finish(job, name)
    print("Generated:", ", ".join(GENERATORS))


def check(folder):
    print(python(folder, TOOLS / "kit/joins.py", folder / "Source_Assets/gen", HERE / "joins.json").rstrip())


def scans(editor, folder):
    """Imports the scanned models one by one, and stops when a model's size is not the one the planting was made for."""
    names = sorted({v["path"].split("/")[4] for v in json.loads((HERE / "scan_sizes.json").read_text()).values()})
    for name in names:
        editor.run(TOOLS / "editor/import_scans.py", name)
    expected = json.loads((HERE / "scan_sizes.json").read_text())
    found = json.loads((folder / "Source_Assets/gen/scan_sizes.json").read_text())
    for name, size in expected.items():
        got = found.get(name)
        if not got or max(abs(a - b) for k in ("lo", "hi") for a, b in zip(size[k], got[k])) > 0.002:
            raise SystemExit(f"{name} has another size than the planting was made for: {got}")
    print(f"All {len(expected)} scanned models have their expected size.")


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
        a.out.mkdir(parents=True, exist_ok=True)
        generate(a.out.resolve())
        check(a.out.resolve())
        return
    folder = projects.find(a.project)
    editor, inside = Editor(folder), TOOLS / "editor"
    editor.share_world(HERE)
    for step in a.steps or STEPS:
        print(f"== {step}", flush=True)
        if step == "fetch":
            subprocess.run(["uv", "run", "-q", TOOLS / "fetch_assets.py", HERE, "--project", folder], check=True)
        elif step == "generate":
            generate(folder)
        elif step == "check":
            check(folder)
        elif step == "start":
            try:
                editor.connect()
            except SystemExit:
                editor.launch()
            editor.wait()
        elif step == "surfaces":
            editor.run(HERE / "editor/materials.py")
        elif step == "meshes":
            editor.run(inside / "import_meshes.py", "manifest_greybox.json", "GB_Wall")
            for manifest in MANIFESTS.split(","):
                editor.run(inside / "import_meshes.py", manifest)
        elif step == "scans":
            scans(editor, folder)
        elif step == "scene":
            editor.run(HERE / "editor/scene.py", "CN_", "props", "CN_Plants")
            editor.run(inside / "visitor.py")
        elif step == "plant":
            editor.run(inside / "plant.py")
        elif step == "look":
            subprocess.run(
                ["uv", "run", "-q", TOOLS / "look.py", "built", "0_overview", "2_shop", "c_lamp", "c_pipe", "--project", folder], check=True
            )
        elif step == "walk":
            editor.run(HERE / "editor/walk_test.py")


if __name__ == "__main__":
    main()
