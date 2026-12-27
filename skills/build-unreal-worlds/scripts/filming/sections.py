"""Renders a long film in sections, each in an editor that has just started. A crash then costs one section, and never the night."""

import shutil
import time

from PIL import Image

from filming.rendering import BEING_MADE, CameraPath, MaterialIsBroken, frame_files, render_and_wait
from monitor import CardWatch
from ue import INSIDE, Editor, SomeonePlays, WrongProject

LEAD_IN = 0.5  # seconds before each section that are rendered and thrown away: after a start, shapes are coarse and people stand in their rest pose
TRIES = 3  # for one section


def next_section(there, count, longest):
    """The first frames that are missing, as (first, end) with the end left out. None when the film is whole."""
    first = next((i for i in range(count) if i not in there), None)
    if first is None:
        return None
    end = first + 1
    while end < min(count, first + longest) and end not in there:
        end += 1
    return first, end


def refuse_frames_of_another_film(project, shot, size):
    """What an earlier run finished is used again, so it has to come from the same camera path and have the same size."""
    files = frame_files(project, shot)
    if not files:
        return
    with Image.open(files[0]) as picture:
        width = picture.width
    if min(file.stat().st_mtime for file in files) < CameraPath(project).file.stat().st_mtime:
        fault = "are older than the camera path"
    elif width != size:
        fault = f"are not {size} pixels wide"
    else:
        return
    raise SystemExit(
        f"The frames in {project.film_work / shot} {fault}. Remove them, or give this film another name. Nothing was rendered."
    )


def keep_finished_frames(project, shot, first):
    """Moves the frames of a finished section to the others, without its lead-in."""
    for file in frame_files(project, shot + BEING_MADE):
        if int(file.stem) >= first:
            file.replace(project.film_work / shot / file.name)


def render_in_sections(project, shot, size, samples, seconds):
    """Every frame of the camera path that is not there yet. The same command goes on where an earlier run has ended."""
    path = CameraPath(project).read()
    count, fps = len(path["x"]), path["fps"]
    refuse_frames_of_another_film(project, shot, size)
    finished, section = project.film_work / shot, project.film_work / (shot + BEING_MADE)
    for folder in (finished, section):
        folder.mkdir(parents=True, exist_ok=True)
        for note in ("stop.txt", "done.txt"):
            (folder / note).unlink(missing_ok=True)
    try:
        with CardWatch(project.recordings, f"render {shot} at {size} in sections"):
            render_missing_frames(project, shot, count, size, samples, max(1, round(seconds * fps)), round(LEAD_IN * fps))
    finally:
        shutil.rmtree(section, ignore_errors=True)
        (finished / "stop.txt").unlink(missing_ok=True)
    (finished / "done.txt").write_text("True")
    print(f"All {count} frames are in {finished}")


def render_missing_frames(project, shot, count, size, samples, longest, lead_in):
    editor, asked_to_stop, failures = Editor(project), project.film_work / shot / "stop.txt", 0
    clock_is_checked = False
    while missing := next_section({int(file.stem) for file in frame_files(project, shot)}, count, longest):
        first, end = missing
        start, began = max(0, first - lead_in), time.monotonic()
        try:
            editor.restart()
            if not clock_is_checked:
                editor.run_file(INSIDE / "check_film_clock.py")
                clock_is_checked = True
            if not asked_to_stop.exists():
                render_and_wait(project, shot + BEING_MADE, end - start, size, samples, start, end)
                keep_finished_frames(project, shot, first)
                failures = 0
                print(f"Frames {first} to {end - 1} of {count} are kept, after {(time.monotonic() - began) / 60:.0f} minutes.", flush=True)
        except (MaterialIsBroken, SomeonePlays, WrongProject):
            raise
        except SystemExit as problem:
            failures += 1
            if failures == TRIES:
                raise
            print(f"{problem}\nFrames {first} to {end - 1} did not come. They are tried again.", flush=True)
        if asked_to_stop.exists():
            raise SystemExit(f"{shot} was asked to stop. The same command goes on after its finished frames.")
