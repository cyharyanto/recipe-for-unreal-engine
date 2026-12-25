#!/usr/bin/env python3
# /// script
# dependencies = ["numpy", "scipy", "pillow", "imageio-ffmpeg"]
# ///
"""Films a walk through the world: one square camera, cut to 16:9 and 9:16 from the same frames.

  uv run film.py path WORLD [PLAN]   turn film.json, or another plan, into a camera path, check its pace, and put it in the level
  uv run film.py render NAME preview   a draft in game quality, nearly as fast as it plays: for movement, story and timing
  uv run film.py spot NAME SECOND...   those moments in full quality and cut into close views: for every part
  uv run film.py render NAME [SIZE]    the film itself, about two frames a second at 1920; 3840 gives 4K and takes some four times as long
  uv run film.py sheet NAME          a contact sheet with both formats side by side
  uv run film.py encode NAME WORLD   both films, copies under 30 MB for sending, and the credits; NAME+NAME joins shots with cuts
  uv run film.py check               size, length, sound, black or frozen frames, and things that pop in or out

Add --project FOLDER. In film.json, "path" holds [seconds, x, y] and "look" holds [seconds, x, y, z], in metres.
In place of "look", "gaze" holds [from, until, x, y, z]: the eyes rest on that point while the feet walk, and turn to the next one in between.
"hand" says how much the camera moves by itself: 1 in the hand, 0.2 steadied, 0 on a tripod. "rest" says how alive somebody is who
stands and looks: 1 is a person, who shifts weight and breathes, and 0 is a post. It is 1 unless the camera is on a tripod. "ease" is how many seconds a start,
a stop or a turn is softened over. "shutter" is the part of each frame that the shutter is open: 0.5 as in films, more is softer.
"spin" is one way to carry the viewer from one shot into the next: the camera flies into a thing or out of it while it turns: {"into": [x, y, z]} or {"out_of": [x, y, z]},
with "from", "fastest" and "until" in seconds of this shot, "turn" in degrees and "near" in metres; "along" [x, y, z] is the side from which the thing is met head-on. Give both shots the same times, as seen
from their cut, with "fastest" on the cut: then it is one movement, and nothing jumps.
"""

import json
import pathlib
import sys

from command_line import asks_for_help, take_option, take_project
from filming.camera import plan_camera
from filming.cutting import encode_films, find_film_faults, save_contact_sheet
from filming.rendering import DRAFT, FULL, CameraPath, render_close_views, render_shot


def plan_and_place_path(project, world, plan="film.json"):
    CameraPath(project).put_in_level(plan_camera(json.loads((pathlib.Path(world) / plan).read_text())))


def render_frames(project, shot, *how):
    size, samples = DRAFT if "preview" in how else FULL
    if "preview" not in how:
        size = next((int(word) for word in how if word.isdigit()), size)
    render_shot(project, shot, size, samples)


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
    "sheet": save_contact_sheet,
    "encode": encode_shots,
    "check": report_film_faults,
}


def main(arguments):
    if asks_for_help(arguments):
        print(__doc__)
        return
    project, (command, *rest) = take_project(arguments)
    if command not in COMMANDS:
        raise SystemExit(f"Unknown command {command!r}.\n{__doc__}")
    COMMANDS[command](project, *rest)


if __name__ == "__main__":
    main(sys.argv[1:])
