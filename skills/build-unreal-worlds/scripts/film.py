#!/usr/bin/env python3
# /// script
# dependencies = ["numpy", "scipy", "pillow", "imageio-ffmpeg"]
# ///
"""Films a walk through the world: one square camera, cut to 16:9 and 9:16 from the same frames.

  uv run film.py path WORLD [PLAN]   turn film.json, or another plan, into a camera path, check its pace, and put it in the level
  uv run film.py render NAME [preview]   render every frame; a preview takes about a minute, the film about two frames a second
  uv run film.py sheet NAME          a contact sheet with both formats side by side
  uv run film.py encode NAME WORLD   both films, copies under 30 MB for sending, and the credits; NAME+NAME joins shots with cuts
  uv run film.py check               size, length, sound, black or frozen frames, and things that pop in or out

Add --project FOLDER. In film.json, "path" holds [seconds, x, y] and "look" holds [seconds, x, y, z], in metres.
"hand" says how much the camera moves by itself: 1 in the hand, 0.2 steadied, 0 on a tripod. "ease" is how many seconds a start,
a stop or a turn is softened over. "shutter" is the part of each frame that the shutter is open: 0.5 as in films, more is softer.
"""

import json
import os
import pathlib
import re
import subprocess
import sys
import time

import numpy as np

import asset_list
import project as projects
from ue import Editor

EDITOR = pathlib.Path(__file__).parent / "editor"
FORMATS = {"16x9": "crop=iw:iw*9/16", "9x16": "crop=ih*9/16:ih"}
GRADE = (
    "curves=master='0/0.012 0.25/0.262 0.5/0.522 0.75/0.775 1/0.985',vibrance=intensity=-0.18:gbal=1.6,"
    "colorbalance=rm=.012:bm=-.012:rh=.01:bh=-.012"
)
LENS = "vignette=angle=0.22:dither=1,noise=c0s=3:c0f=t+u"
TO_VIDEO = (
    "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p,"
    "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"
)


def camera_path(film):
    """One camera pose per frame: smoothed, with soft footfalls and the slight unsteadiness of a hand, or none of it on a tripod."""
    from scipy.interpolate import PchipInterpolator as Curve
    from scipy.ndimage import gaussian_filter1d

    fps, hand, ease = film["fps"], film.get("hand", 1.0), film.get("ease", 0.5)
    path, look = np.array(film["path"], float), np.array(film["look"], float)
    t = np.arange(int(path[-1, 0] * fps)) / fps

    def smooth(values, seconds):
        return gaussian_filter1d(values, seconds * fps, axis=0, mode="nearest")

    place = smooth(Curve(path[:, 0], path[:, 1:])(t), 0.9 * ease)
    speed = np.hypot(*np.gradient(place, 1 / fps, axis=0).T)
    seen_from = np.c_[np.interp(look[:, 0], t, place[:, 0]), np.interp(look[:, 0], t, place[:, 1])]
    toward = look[:, 1:3] - seen_from
    yaw = smooth(Curve(look[:, 0], np.degrees(np.unwrap(np.arctan2(toward[:, 1], toward[:, 0]))))(t), ease)
    steps = np.cumsum(speed) / fps / 0.68  # one step is about 0.68 m
    walking = hand * gaussian_filter1d(np.clip(speed / 1.2, 0, 1), 0.3 * fps)
    rng = np.random.default_rng(7)

    def unsteady(seconds, degrees):
        n = gaussian_filter1d(rng.normal(size=len(t) + 400), seconds * fps)[200:-200]
        return hand * n / n.std() * degrees

    sway = np.sin(np.pi * steps) * walking
    side = 0.009 * sway
    pose = dict(
        x=place[:, 0] - side * np.sin(np.radians(yaw)),
        y=place[:, 1] + side * np.cos(np.radians(yaw)),
        bob=-0.011 * walking * np.cos(2 * np.pi * steps),
        yaw=yaw + unsteady(0.5, 0.22) + 0.12 * sway,
        target_z=smooth(Curve(look[:, 0], look[:, 3])(t), ease),
        target_d=smooth(Curve(look[:, 0], np.hypot(*toward.T))(t), ease),
        pitch_add=unsteady(0.45, 0.18) + 0.1 * walking * np.cos(2 * np.pi * steps + 0.6),
        roll=unsteady(0.7, 0.15) + 0.12 * sway,
    )
    turning = np.abs(np.gradient(yaw, 1 / fps))
    pace = f"{np.median(speed[speed > 0.4]):.2f}" if (speed > 0.4).any() else "under 0.4"
    print(
        f"{len(t)} frames, {len(t) / fps:.1f} s, {speed.sum() / fps:.1f} m. Pace {pace} m/s, "
        f"at most {speed.max():.2f}. Fastest turn {turning.max():.0f} degrees a second, at {t[turning.argmax()]:.1f} s."
    )
    return {
        **{k: v.tolist() for k, v in pose.items()},
        "fps": fps,
        "eye": film["eye"],
        "fov": film["fov_deg"],
        "shutter": film.get("shutter", 0.5),
    }


def frames(project, name):
    return sorted((project / "Intermediate" / "film" / name).glob("[0-9]*.png"))


def render(project, name, preview):
    ready = project / "Intermediate/film/ready"
    if not ready.exists():
        raise SystemExit("The last camera path was refused or never made. Run: film.py path WORLD")
    count = len(json.loads((project / "Intermediate/film/path.json").read_text())["x"])
    folder = project / "Intermediate" / "film" / name
    size, samples = (960, 1) if preview else (1920, 12)
    Editor(project).run(EDITOR / "film_render.py", name, size, samples, 1, "tsr", 0, count)
    before, last, idle = time.time(), 0, 0
    while not (folder / "done.txt").exists():
        time.sleep(2)
        if time.time() - before > 60:
            now = len(frames(project, name))
            print(f"{now} of {count} frames", flush=True)
            idle = 0 if now > last else idle + 1
            if idle >= (1 if now else 4):  # the first frame waits for shaders, so it gets longer
                raise SystemExit("No new frame arrives. Look at the editor: it may still be in play mode, or the path was not made.")
            before, last = time.time(), now
    if (folder / "done.txt").read_text() != "True" or len(frames(project, name)) != count:
        raise SystemExit("The render ended without all its frames.")
    print(f"All {count} frames are in {folder}")


def sheet(project, name):
    from PIL import Image, ImageDraw

    files = frames(project, name)
    shown = files[:: max(1, len(files) // 24)]
    h, cell = 270, 640
    out = Image.new("RGB", (cell * 3, (h + 6) * -(-len(shown) // 3)))
    for i, file in enumerate(shown):
        m = Image.open(file).convert("RGB")
        n, cut = m.width, m.width * 7 // 32
        x, y = i % 3 * cell, i // 3 * (h + 6)
        out.paste(m.crop((0, cut, n, n - cut)).resize((480, h), Image.LANCZOS), (x, y))
        out.paste(m.crop((cut, 0, n - cut, n)).resize((152, h), Image.LANCZOS), (x + 482, y))
        ImageDraw.Draw(out).text((x + 4, y + 4), file.stem, fill=(255, 0, 0))
    target = project / "Captures" / "film" / f"{name}_sheet.jpg"
    target.parent.mkdir(parents=True, exist_ok=True)
    out.save(target, quality=88)
    print(target)


def join(project, names):
    """Several shots as one numbered row of frames. The files are hard links, so they take no extra space."""
    shots = [frames(project, n) for n in names]
    empty = [n for n, files in zip(names, shots) if not files]
    if empty:
        raise SystemExit(f"No frames for {', '.join(empty)}. Run: film.py render NAME")
    name = "joined"
    folder = project / "Intermediate/film" / name
    folder.mkdir(parents=True, exist_ok=True)
    for old in frames(project, name):
        old.unlink()
    for i, file in enumerate(f for files in shots for f in files):
        os.link(file, folder / f"{i:05d}.png")
    return name


def ffmpeg():
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def encode(project, name, world):
    film, rows = json.loads((world / "film.json").read_text()), asset_list.read(world / "assets.csv")
    faults = asset_list.problems(rows)
    if faults:
        raise SystemExit("\n".join(faults))
    label = asset_list.notice(rows)
    if "+" in name:
        name = join(project, name.split("+"))
    out, share = project / "Captures/film", project / "Captures/film/share"
    share.mkdir(parents=True, exist_ok=True)
    (out / "credits.txt").write_text(asset_list.credits(rows), encoding="utf-8")
    length = len(frames(project, name)) / film["fps"]
    lift = "null"
    if "brighten" in film:  # a camera opens up in the shade: [start in, fully in, start out, fully out, gamma added]
        a, b, c, d, gamma = film["brighten"]
        lift = f"eq=gamma='1+{gamma}*clip((t-{a})/{b - a},0,1)*clip(({d}-t)/{d - c},0,1)':eval=frame"
    sound = f"atrim=0:{length},loudnorm=I=-27:TP=-3:LRA=11,aresample=48000,afade=t=in:d=0.8,afade=t=out:st={length - 1.5}:d=1.5"
    threads = str(max(2, (os.cpu_count() or 4) // 3))
    jobs = []
    for shape, crop in FORMATS.items():
        master = out / f"walk_{shape}.mp4"
        command = [
            ffmpeg(),
            "-v",
            "error",
            "-y",
            "-framerate",
            str(film["fps"]),
            "-i",
            str(project / "Intermediate/film" / name / "%05d.png"),
        ]
        command += [
            "-i",
            str(project / "Source_Assets/sound/ambience.wav"),
            "-vf",
            ",".join([crop, GRADE, TO_VIDEO, lift, LENS]),
            "-af",
            sound,
        ]
        command += [
            "-t",
            str(length),
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            "17",
            "-maxrate",
            "40M",
            "-bufsize",
            "60M",
            "-threads",
            threads,
        ]
        command += ["-c:a", "aac", "-b:a", "192k", "-metadata", f"comment={label}", "-movflags", "+faststart", str(master)]
        jobs.append(subprocess.Popen(command))
    if max([j.wait() for j in jobs]):
        raise SystemExit("Encoding failed.")
    rate = f"{int(27.5 * 8388.608 / length) - 170}k"
    jobs = []
    for shape in FORMATS:
        start = [ffmpeg(), "-v", "error", "-y", "-i", str(out / f"walk_{shape}.mp4"), "-c:v", "libx264", "-preset", "slow", "-b:v", rate]
        start += ["-pix_fmt", "yuv420p", "-threads", threads, "-passlogfile", str(project / "Intermediate/film" / f"pass_{shape}")]
        first = start + ["-pass", "1", "-an", "-f", "null", "/dev/null"]
        second = start + ["-pass", "2", "-c:a", "copy", "-movflags", "+faststart", str(share / f"walk_{shape}.mp4")]
        code = "import subprocess,sys,json;[subprocess.run(c,check=True) for c in json.loads(sys.argv[1])]"
        jobs.append(subprocess.Popen([sys.executable, "-c", code, json.dumps([first, second])]))
    if max([j.wait() for j in jobs]):
        raise SystemExit("Making the smaller copies failed.")
    print(f"{out}/walk_16x9.mp4 and walk_9x16.mp4, copies for sending in share/, credits in credits.txt.", label)


def check(project):
    """Returns the faults. Prints what was measured, and the places where something may have popped in or out."""
    faults = []
    for shape, (w, h) in {"16x9": (1920, 1080), "9x16": (1080, 1920)}.items():
        file = str(project / "Captures/film" / f"walk_{shape}.mp4")
        tests = ["-vf", "blackdetect=d=0.03,freezedetect=n=-70dB:d=0.1", "-af", "volumedetect", "-f", "null", "-"]
        report = subprocess.run([ffmpeg(), "-i", file, *tests], capture_output=True, text=True).stderr
        small = ["-vf", "scale=480:270:flags=area,format=gray", "-f", "rawvideo", "-"]
        raw = subprocess.run([ffmpeg(), "-v", "error", "-i", file, *small], capture_output=True).stdout
        a = np.frombuffer(raw, np.uint8).reshape(-1, 270, 480).astype(np.float32)
        if f"{w}x{h}" not in report:
            faults.append(f"{shape} is not {w} by {h}")
        faults += [f"{shape}: {line}" for line in re.findall(r"black_start.*|freeze_start.*", report)]
        if "mean_volume" not in report:
            faults.append(f"{shape} has no sound")
        moved = np.abs(np.diff(a, axis=0))[:, :264].reshape(-1, 22, 12, 40, 12).mean((2, 4))
        jump = moved[1:-1] - np.maximum(moved[:-2], moved[2:])
        worst = sorted({int(f) + 2 for f in np.unravel_index(np.argsort(jump.ravel())[-12:], jump.shape)[0]})
        volume = re.findall(r"(?:mean|max)_volume.*", report)
        print(f"{shape}: {len(a)} frames, {' '.join(volume)}. Look at frames {worst}: something near moved fast there, or popped.")
    return faults


def main(argv):
    folder = None
    if "--project" in argv:
        i = argv.index("--project")
        folder = argv[i + 1]
        argv = argv[:i] + argv[i + 2 :]
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return
    project, command = projects.find(folder), argv[0]
    if command == "path":
        pose = camera_path(json.loads((pathlib.Path(argv[1]) / (argv[2] if len(argv) > 2 else "film.json")).read_text()))
        target = project / "Intermediate/film/path.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        ready = target.with_name("ready")
        ready.unlink(missing_ok=True)
        target.write_text(json.dumps(pose))
        Editor(project).run(EDITOR / "film_sequence.py")
        ready.touch()  # only a path that passed its check may be rendered
    elif command == "render":
        render(project, argv[1], "preview" in argv[2:])
    elif command == "sheet":
        sheet(project, argv[1])
    elif command == "encode":
        encode(project, argv[1], pathlib.Path(argv[2]))
    elif command == "check":
        faults = check(project)
        print("\n".join("FAIL " + f for f in faults) or "Both films are sound.")
        sys.exit(bool(faults))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
