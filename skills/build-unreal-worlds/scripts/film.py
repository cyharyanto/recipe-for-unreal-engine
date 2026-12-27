#!/usr/bin/env python3
# /// script
# dependencies = ["numpy==2.5.5", "scipy==1.18.1", "pillow==13.0.0", "imageio-ffmpeg==0.8.2"]
# ///
"""Films a walk through the world: one square camera, cut to 16:9 and 9:16 from the same frames.

  uv run film.py path WORLD [PLAN]   turn film.json, or another plan, into a camera path, check its pace, and put it in the level
  uv run film.py render NAME preview   a draft in game quality, nearly as fast as it plays: for movement, story and timing
  uv run film.py spot NAME SECOND...   those moments in full quality and cut into close views: for every part
  uv run film.py render NAME [SIZE]    the film itself, about two frames a second at 1920; 3840 gives 4K and takes some four times as long
  uv run film.py render NAME [SIZE] --in-sections SECONDS   the same for a long film: the editor starts afresh before each section, finished
                                     ones are kept, and the same command goes on after a crash. Add preview for a draft
  uv run film.py stop NAME           end a render early; the editor stays open. For close views the name is NAME_spot
  uv run film.py sheet NAME          a contact sheet with both formats side by side
  uv run film.py walk NAME FOLDER [EVERY [FROM TO]]   for a reviewer: the pictures in order, EVERY 1.5 seconds; 0.2 shows steps and hands
  uv run film.py encode NAME WORLD   both films, copies under 30 MB for sending, and the credits; NAME+NAME joins shots with cuts
  uv run film.py check               size, length, sound, black or frozen frames, and things that pop in or out

Add --project FOLDER. In film.json, "path" holds [seconds, x, y], with z for whoever flies, and "look" holds [seconds, x, y, z], in metres. The skill's
references/filming.md explains every other field: gaze, hand, rest, ease, shutter, brighten and spin.
"""

import json
import pathlib
import sys

from command_line import run_command, take_option
from filming.camera import plan_camera
from filming.cutting import encode_films, find_film_faults, save_contact_sheet, save_walk
from filming.rendering import DRAFT, FULL, CameraPath, render_close_views, render_shot, stop_render
from filming.sections import render_in_sections
from intent import Intent


def plan_and_place_path(project, world, plan="film.json"):
    film = json.loads((pathlib.Path(world) / plan).read_text())
    CameraPath(project).put_in_level(plan_camera(film, Intent.read(world).viewer))


def render_frames(project, shot, *words):
    section, words = take_option(words, "--in-sections")
    how = " ".join(words) if words else "full"
    if how not in ("full", "preview") and not how.isdigit():  # a slip of the pen must not start the longest job there is
        raise SystemExit(f"{how!r} is neither preview nor a size in pixels, such as 3840. Nothing was rendered.")
    size, samples = DRAFT if how == "preview" else FULL
    size = int(how) if how.isdigit() else size
    if section is None:
        return render_shot(project, shot, size, samples)
    if not section.isdigit() or not int(section):
        raise SystemExit(f"{section!r} is no length for a section. Give it in whole seconds, such as 20. Nothing was rendered.")
    render_in_sections(project, shot, size, samples, int(section))


def render_spots(project, shot, *words):
    size, seconds = take_option(words, "--size", FULL[0])
    if not seconds:
        raise SystemExit("Name the moments to look at, in seconds: film.py spot NAME 2 14.5 30")
    render_close_views(project, shot, seconds, int(size))


def encode_shots(project, shots, world):
    encode_films(project, shots.split("+"), pathlib.Path(world))


def report_film_faults(project):
    faults = find_film_faults(project)
    print("\n".join("FAIL " + fault for fault in faults) or "Both films are sound.")
    sys.exit(bool(faults))


COMMANDS = {
    "path": plan_and_place_path,
    "render": render_frames,
    "spot": render_spots,
    "stop": stop_render,
    "sheet": save_contact_sheet,
    "walk": save_walk,
    "encode": encode_shots,
    "check": report_film_faults,
}


def main(arguments):
    run_command(arguments, COMMANDS, __doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
