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
import os
import pathlib
import re
import subprocess
import sys
import time

import numpy as np

import asset_list
import project as projects
from monitor import Watch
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
    rest = film.get("rest", 1.0 if hand else 0.0)
    path = np.array(film["path"], float)
    t = np.arange(int(path[-1, 0] * fps)) / fps

    def smooth(values, seconds):
        return gaussian_filter1d(values, seconds * fps, axis=0, mode="nearest")

    place = smooth(Curve(path[:, 0], path[:, 1:])(t), 0.9 * ease)
    speed = np.hypot(*np.gradient(place, 1 / fps, axis=0).T)
    if "gaze" in film:
        yaw, target_z, target_d = gaze(np.array(film["gaze"], float), t, place)
    else:
        look = np.array(film["look"], float)
        seen_from = np.c_[np.interp(look[:, 0], t, place[:, 0]), np.interp(look[:, 0], t, place[:, 1])]
        toward = look[:, 1:3] - seen_from
        yaw = smooth(Curve(look[:, 0], np.degrees(np.unwrap(np.arctan2(toward[:, 1], toward[:, 0]))))(t), ease)
        target_z = smooth(Curve(look[:, 0], look[:, 3])(t), ease)
        target_d = smooth(Curve(look[:, 0], np.hypot(*toward.T))(t), ease)
    steps = np.cumsum(speed) / fps / 0.68  # one step is about 0.68 m
    walking = hand * gaussian_filter1d(np.clip(speed / 1.2, 0, 1), 0.3 * fps)
    rng = np.random.default_rng(7)

    def unsteady(seconds, degrees):
        n = gaussian_filter1d(rng.normal(size=len(t) + 400), seconds * fps)[200:-200]
        return hand * n / n.std() * degrees

    def drift(seconds, size):
        n = gaussian_filter1d(rng.normal(size=len(t) + 800), seconds * fps)[400:-400]
        return standing * n / n.std() * size

    sway = np.sin(np.pi * steps) * walking
    standing = rest * gaussian_filter1d(1 - np.clip(speed / 0.8, 0, 1), 0.35 * fps)  # nobody stands like a post
    weight, lean = drift(0.8, 0.010), drift(0.9, 0.006)  # metres: from one leg to the other, and to and fro
    breath = 0.003 * standing * np.sin(2 * np.pi * t / 3.7)
    side = 0.009 * sway + weight
    ahead = np.radians(yaw)
    pose = dict(
        x=place[:, 0] - side * np.sin(ahead) + lean * np.cos(ahead),
        y=place[:, 1] + side * np.cos(ahead) + lean * np.sin(ahead),
        bob=-0.011 * walking * np.cos(2 * np.pi * steps) + breath,
        yaw=yaw + unsteady(0.5, 0.22) + 0.12 * sway + drift(0.55, 0.32),
        target_z=target_z,
        target_d=target_d,
        pitch_add=unsteady(0.45, 0.18) + 0.1 * walking * np.cos(2 * np.pi * steps + 0.6) + drift(0.6, 0.22),
        roll=unsteady(0.7, 0.15) + 0.12 * sway + drift(0.9, 0.14),
    )
    turning = np.abs(np.gradient(yaw, 1 / fps))
    pace = f"{np.median(speed[speed > 0.4]):.2f}" if (speed > 0.4).any() else "under 0.4"
    print(
        f"{len(t)} frames, {len(t) / fps:.1f} s, {speed.sum() / fps:.1f} m. Pace {pace} m/s, "
        f"at most {speed.max():.2f}. Fastest turn {turning.max():.0f} degrees a second, at {t[turning.argmax()]:.1f} s."
    )
    if "spin" in film:
        pose |= spin(film["spin"], t)
    return {
        **{k: v.tolist() for k, v in pose.items()},
        "spin_at": (film.get("spin") or {}).get("into") or (film.get("spin") or {}).get("out_of"),
        "spin_near": (film.get("spin") or {}).get("near", 0.3),
        "spin_along": (film.get("spin") or {}).get("along"),
        "fps": fps,
        "eye": film["eye"],
        "fov": film["fov_deg"],
        "shutter": film.get("shutter", 0.5),
    }


def spin(plan, t):
    """How far the turn, the approach and the look have come in every frame. One curve from rest to rest, fastest at the cut."""
    start, peak, end = plan["from"], plan["fastest"], plan["until"]
    part = (peak - start) / (end - start)
    if not 0.2 <= part <= 0.8:
        raise SystemExit("The spin is fastest too close to one of its ends. Keep 'fastest' between a fifth and four fifths of the way.")
    a = 2.0
    b = a * (1 - part) / part  # u^a (1-u)^b is highest at a / (a + b)
    u = np.linspace(0, 1, 4001)
    speed = u**a * (1 - u) ** b
    done = np.r_[0, np.cumsum((speed[1:] + speed[:-1]) / 2)]
    done /= done[-1]
    at = lambda x: np.interp((x - start) / (end - start), u, done)
    s, middle = at(t), float(at(np.array(peak)))
    soft = lambda x: np.clip(x, 0, 1) ** 3 * (10 - 15 * np.clip(x, 0, 1) + 6 * np.clip(x, 0, 1) ** 2)
    if "into" in plan:
        return dict(
            spin_turn=plan["turn"] * s, spin_near_part=np.clip(s / middle, 0, 1), spin_look=soft((t - start) / (0.75 * (peak - start)))
        )
    return dict(
        spin_turn=plan["turn"] * (s - 1),
        spin_near_part=np.clip((1 - s) / (1 - middle), 0, 1),
        spin_look=soft((end - t) / (0.6 * (end - peak))),
    )


def gaze(points, t, place):
    """As people look about: the eyes hold one point while the body walks past it, then the head turns to the next."""
    away = points[:, None, 2:4] - place[None]  # from every place on the way to every point
    yaw, far, height = np.degrees(np.arctan2(away[..., 1], away[..., 0])), np.hypot(away[..., 0], away[..., 1]), points[:, 4]
    out = [np.unwrap(np.radians(yaw[0])) * 180 / np.pi, far[0], np.full(len(t), height[0])]
    for k in range(1, len(points)):
        u = np.clip((t - points[k - 1, 1]) / max(points[k, 0] - points[k - 1, 1], 1e-6), 0, 1)
        w = u**3 * (10 - 15 * u + 6 * u * u)  # a turn that starts and ends softly
        start = np.searchsorted(t, points[k - 1, 1])
        turn = np.unwrap(np.radians(yaw[k])) * 180 / np.pi
        turn += 360 * np.round((out[0][min(start, len(t) - 1)] - turn[min(start, len(t) - 1)]) / 360)  # the short way round
        out = [out[0] * (1 - w) + turn * w, out[1] * (1 - w) + far[k] * w, out[2] * (1 - w) + height[k] * w]
    return out[0], out[2], out[1]


def frames(project, name):
    return sorted((project / "Intermediate" / "film" / name).glob("[0-9]*.png"))


def spot(project, name, seconds, size=1920):
    with Watch(project, f"close views of {name} at {size}"):
        _spot(project, name, seconds, size)


def _spot(project, name, seconds, size):
    """Single moments as the film will show them, cut into nine views each, so that small faults have nowhere to hide."""
    from PIL import Image

    fps = json.loads((project / "Intermediate/film/path.json").read_text())["fps"]
    wanted = [round(float(s) * fps) for s in seconds]
    folder = project / "Intermediate/film" / f"{name}_spot"
    Editor(project).run(EDITOR / "film_render.py", folder.name, size, 8, 1, "tsr", "stills", *wanted)
    until = time.time() + 120 + 40 * len(wanted)
    while not (folder / "done.txt").exists():
        if time.time() > until:
            raise SystemExit("The close views did not arrive. Look at the editor.")
        time.sleep(2)
    out = project / "Captures/film" / folder.name
    out.mkdir(parents=True, exist_ok=True)
    for file in frames(project, folder.name):
        m = Image.open(file).convert("RGB")
        step = m.width // 3
        for i in range(9):
            x, y = i % 3 * step, i // 3 * step
            m.crop((x, y, x + step, y + step)).save(out / f"{int(file.stem) / fps:05.1f}s_{i // 3 + 1}{'abc'[i % 3]}.jpg", quality=92)
    print(f"{9 * len(wanted)} close views in {out}. Look at each one, and ask of every part what holds it and what it touches.")


def render(project, name, preview, large=1920):
    with Watch(project, f"render {name} at {960 if preview else large}"):
        _render(project, name, preview, large)


def _render(project, name, preview, large):
    ready = project / "Intermediate/film/ready"
    if not ready.exists():
        raise SystemExit("The last camera path was refused or never made. Run: film.py path WORLD")
    count = len(json.loads((project / "Intermediate/film/path.json").read_text())["x"])
    folder = project / "Intermediate" / "film" / name
    size, samples = (960, 1) if preview else (large, 12)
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
        command += ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(master)]
        jobs.append(subprocess.Popen(command))
    if max([j.wait() for j in jobs]):
        raise SystemExit("Encoding failed.")
    rate = f"{int(27.5 * 8388.608 / length) - 170}k"
    jobs = []
    for shape in FORMATS:
        start = [ffmpeg(), "-v", "error", "-y", "-i", str(out / f"walk_{shape}.mp4"), "-c:v", "libx264", "-preset", "slow", "-b:v", rate]
        start += ["-vf", f"scale='min(iw,{1920 if shape == '16x9' else 1080})':-2"]
        start += ["-pix_fmt", "yuv420p", "-threads", threads, "-passlogfile", str(project / "Intermediate/film" / f"pass_{shape}")]
        first = start + ["-pass", "1", "-an", "-f", "null", "/dev/null"]
        second = start + ["-pass", "2", "-c:a", "copy", "-movflags", "+faststart", str(share / f"walk_{shape}.mp4")]
        code = "import subprocess,sys,json;[subprocess.run(c,check=True) for c in json.loads(sys.argv[1])]"
        jobs.append(subprocess.Popen([sys.executable, "-c", code, json.dumps([first, second])]))
    if max([j.wait() for j in jobs]):
        raise SystemExit("Making the smaller copies failed.")
    print(f"{out}/walk_16x9.mp4 and walk_9x16.mp4, copies for sending in share/, credits in credits.txt.")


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
        if not any(f"{w * k}x{h * k}" in report for k in (1, 2)):
            faults.append(f"{shape} is not {w} by {h}, or twice that")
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
        Editor(project).run(EDITOR / "whole.py")
        Editor(project).run(EDITOR / "film_sequence.py")
        ready.touch()  # only a path that passed its check may be rendered
    elif command == "render":
        size = next((int(a) for a in argv[2:] if a.isdigit()), 1920)
        render(project, argv[1], "preview" in argv[2:], size)
    elif command == "spot":
        if len(argv) < 3:
            raise SystemExit("Name the moments to look at, in seconds: film.py spot NAME 2 14.5 30")
        size = 1920
        if "--size" in argv:
            i = argv.index("--size")
            size, argv = int(argv[i + 1]), argv[:i] + argv[i + 2 :]
        spot(project, argv[1], argv[2:], size)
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
