"""Has the editor render frames, and waits for them. The graphics card is watched all the while."""

import json
import shutil
import time

from PIL import Image

from monitor import CardWatch
from project import unreal_path
from ue import INSIDE, Editor

FULL, DRAFT = (1920, 12), (960, 1)  # size of the square frame, and samples per frame
CLOSE_VIEW_SAMPLES = 8
PATIENCE = 90  # seconds: how long a render may take to end when it is asked to
BROKEN_MATERIAL = "Failed to compile Material /"  # then its path, a dot, and its name again
BEING_MADE = "_section"  # after the name of a shot: the folder that exists while the shot is rendered in sections


class MaterialIsBroken(SystemExit):
    """Trying again does not help. Somebody has to mend it."""


class CameraPath:
    """The planned path on its way into the level. Only one that touched nothing there may be rendered."""

    def __init__(self, project):
        self.file, self.accepted = project.film_work / "path.json", project.film_work / "ready"
        self.editor = Editor(project)

    def put_in_level(self, poses):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.accepted.unlink(missing_ok=True)
        self.file.write_text(json.dumps(poses))
        self.editor.run_file(INSIDE / "check_moving_materials.py")
        self.editor.run_file(INSIDE / "film_sequence.py", unreal_path(self.file))
        self.accepted.touch()

    def read(self):
        if not self.accepted.exists():
            raise SystemExit("The last camera path was refused or never made. Run: film.py path WORLD")
        return json.loads(self.file.read_text())


class EditorLog:
    """What the project's editor writes from now on. While a render runs, it names every material that it cannot compile."""

    def __init__(self, project):
        logs = sorted(project.editor_logs.glob(f"{project.name}*.log"), key=lambda file: file.stat().st_mtime)
        self.file = logs[-1] if logs else None
        self.start = self.file.stat().st_size if logs else 0
        if not logs:
            print(f"There is no editor log in {project.editor_logs}, so broken materials will not be noticed.")

    def stop_at_broken_material(self):
        if not self.file:
            return
        with self.file.open("rb") as file:
            file.seek(self.start)
            text = file.read()
        whole_lines = text[: text.rfind(b"\n") + 1]
        self.start += len(whole_lines)
        reports = whole_lines.decode("utf-8", "replace").split(BROKEN_MATERIAL)[1:]
        broken = sorted({"/" + report.split(".")[0] for report in reports})
        if broken:
            raise MaterialIsBroken(
                f"Unreal cannot compile {', '.join(broken)} and draws a plain material instead. {self.file} says why. "
                "Mend the material, and render again."
            )


def frame_files(project, shot):
    return sorted((project.film_work / shot).glob("[0-9]*.png"))


def start_render(project, shot, size, samples, *which):
    """Returns the file that appears when the render has ended, and says whether it went well."""
    folder = project.film_work / shot
    folder.mkdir(parents=True, exist_ok=True)
    Editor(project).run_file(INSIDE / "film_render.py", unreal_path(folder), size, samples, *which)
    return folder / "done.txt"


def stop_render(project, shot):
    """Asks a render to end, and waits until it has. The editor stays open, and the frames so far stay in their folder."""
    folder, section = project.film_work / shot, project.film_work / (shot + BEING_MADE)
    if section.exists():
        for each in (folder, section):  # the first tells that no other section starts, the second ends this one
            (each / "stop.txt").touch()
        return print(f"{shot} ends within moments, or as soon as the editor has started. The sections that are finished stay.")
    ended = folder / "done.txt"
    if not folder.exists() or ended.exists():
        return print(f"No render of {shot} is running.")
    (folder / "stop.txt").touch()
    until = time.monotonic() + PATIENCE
    while not ended.exists():
        if time.monotonic() > until:
            (folder / "stop.txt").unlink(missing_ok=True)
            return print(f"The render of {shot} did not answer. Press Esc in the editor, or look whether it still runs.")
        time.sleep(1)
    print(f"The render of {shot} has ended early.")


def describe_progress(frames, count, frames_since, seconds):
    """How far a render is, and how long it still takes at the pace of the last `seconds`, in which `frames_since` frames came."""
    if not frames_since:
        return f"{frames} of {count} frames"
    return f"{frames} of {count} frames, about {seconds / frames_since * (count - frames) / 60:.0f} minutes to go at this pace"


def wait_for_render(project, shot, count, ended, log, idle=90, first=240):
    """Waits until all frames are there. Stops when a material is broken, or when no frame arrives for `idle` seconds,
    or `first` seconds before the first one, which waits for shaders."""
    seen, since, told, told_frames = 0, time.monotonic(), time.monotonic(), 0
    while not ended.exists():
        time.sleep(2)
        log.stop_at_broken_material()
        now, frames = time.monotonic(), len(frame_files(project, shot))
        if frames > seen:
            seen, since = frames, now
        if now - since > (idle if seen else first):
            raise SystemExit("No new frame arrives. Look at the editor: it may still be in play mode, or the path was not made.")
        if now - told > 60:
            print(describe_progress(seen, count, seen - told_frames, now - told), flush=True)
            told, told_frames = now, seen
    log.stop_at_broken_material()
    if ended.read_text() != "True" or len(frame_files(project, shot)) != count:
        raise SystemExit("The render ended without all its frames. Look at the editor's log.")


def render_and_wait(project, shot, count, size, samples, *which):
    log = EditorLog(project)  # opened first, so that it holds everything the render says
    ended = start_render(project, shot, size, samples, *which)
    try:
        wait_for_render(project, shot, count, ended, log)
    except (SystemExit, KeyboardInterrupt):
        if not ended.exists():
            stop_render(project, shot)  # nobody waits for it any more, and it would keep the card and the editor busy
        raise


def render_shot(project, shot, size, samples):
    """Every frame of the camera path."""
    count = len(CameraPath(project).read()["x"])
    with CardWatch(project.recordings, f"render {shot} at {size}"):
        render_and_wait(project, shot, count, size, samples, 0, count)
    print(f"All {count} frames are in {project.film_work / shot}")


def render_close_views(project, shot, seconds, size):
    """Single moments as the film will show them, cut into nine views each, so that small faults have nowhere to hide."""
    fps = CameraPath(project).read()["fps"]
    moments = sorted({round(float(s) * fps) for s in seconds})
    stills = f"{shot}_spot"
    with CardWatch(project.recordings, f"close views of {shot} at {size}"):
        render_and_wait(project, stills, len(moments), size, CLOSE_VIEW_SAMPLES, "stills", *moments)
    views = project.films / stills
    shutil.rmtree(views, ignore_errors=True)  # an old view must not pass for a new one
    views.mkdir(parents=True)
    for file in frame_files(project, stills):
        cut_in_nine(file, views, f"{int(file.stem) / fps:05.1f}s")
    print(f"{9 * len(moments)} close views in {views}. Look at each one, and ask of every part what holds it and what it touches.")


def cut_in_nine(picture, folder, name):
    """Rows 1 to 3 from the top, columns a to c from the left."""
    whole = Image.open(picture).convert("RGB")
    side = whole.width // 3
    for row in range(3):
        for column in range(3):
            x, y = column * side, row * side
            whole.crop((x, y, x + side, y + side)).save(folder / f"{name}_{row + 1}{'abc'[column]}.jpg", quality=92)
