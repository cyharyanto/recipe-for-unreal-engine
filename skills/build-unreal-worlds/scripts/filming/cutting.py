"""Makes films from square frames: joins shots, cuts both formats, encodes them, and checks the result."""

import dataclasses
import functools
import json
import os
import pathlib
import re
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

import asset_list
from filming.rendering import CameraPath, frame_files

GRADE = (
    "curves=master='0/0.012 0.25/0.262 0.5/0.522 0.75/0.775 1/0.985',vibrance=intensity=-0.18:gbal=1.6,"
    "colorbalance=rm=.012:bm=-.012:rh=.01:bh=-.012"
)
LENS = "vignette=angle=0.22:dither=1,noise=c0s=3:c0f=t+u"
TO_VIDEO = (
    "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p,"
    "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"
)
H264 = ["-c:v", "libx264", "-preset", "slow"]
FOR_SENDING_MB = 27.5  # what the smaller copies aim for; many messengers take 30


@dataclasses.dataclass(frozen=True)
class Format:
    name: str
    width: int
    height: int
    crop: str  # how ffmpeg cuts it from the square frame

    def box(self, side):
        """The same crop for a square picture of this side: left, top, right, bottom."""
        across, down = (side * self.width // max(self.width, self.height), side * self.height // max(self.width, self.height))
        x, y = (side - across) // 2, (side - down) // 2
        return x, y, side - x, side - y

    def film(self, folder):
        return folder / f"walk_{self.name}.mp4"


FORMATS = (Format("16x9", 1920, 1080, "crop=iw:iw*9/16"), Format("9x16", 1080, 1920, "crop=ih*9/16:ih"))


@functools.cache
def ffmpeg():
    """The program that uv brings along. It is looked for only when a film is made, so the rest works without it."""
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def rendered_frames(project, shot):
    files = frame_files(project, shot)
    if not files:
        raise SystemExit(f"{shot} has no frames yet. Render it first: film.py render {shot} preview")
    return files


def save_walk(project, shot, folder, every="1.5", start="0", end="inf"):
    """The film as somebody lives through it: one picture after the other in even steps of time, each with its second, six to a sheet.
    The folder and the names say nothing about the place, so that a reviewer can be asked where they are."""
    fps, folder = CameraPath(project).read()["fps"], pathlib.Path(folder).resolve()
    if folder.is_relative_to(project.folder.resolve()):
        raise SystemExit(f"{folder} lies in the project, and its name tells the reviewer what they are to find out. Name another folder.")
    if folder.exists() and any(not re.fullmatch(r"walk_\d+\.jpg", f.name) for f in folder.iterdir()):
        raise SystemExit(f"{folder} holds other files. Name a folder of its own for these sheets.")
    files = {int(file.stem): file for file in rendered_frames(project, shot)}
    apart = max(1, round(float(every) * fps))
    wanted = [n for n in range(round(float(start) * fps), max(files) + 1, apart) if n <= float(end) * fps]
    shown = [n for n in wanted if n in files]
    if not shown:
        raise SystemExit(f"{shot} has no frames from second {start} to {end}. It lasts {max(files) / fps:.1f} seconds.")
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.iterdir():
        old.unlink()
    wide = FORMATS[0]
    width, height = 780, 780 * wide.height // wide.width
    for at in range(0, len(shown), 6):
        sheet = Image.new("RGB", (2 * width + 6, 3 * height + 12))
        for i, n in enumerate(shown[at : at + 6]):
            x, y = i % 2 * (width + 6), i // 2 * (height + 6)
            with Image.open(files[n]) as frame:
                sheet.paste(frame.convert("RGB").crop(wide.box(frame.width)).resize((width, height), Image.LANCZOS), (x, y))
            draw = ImageDraw.Draw(sheet)
            draw.rectangle((x, y, x + 62, y + 20), fill=(0, 0, 0))
            draw.text((x + 6, y + 4), f"{n / fps:.1f} s", fill=(255, 255, 255))
        sheet.save(folder / f"walk_{at // 6 + 1:03d}.jpg", quality=90)
    print(
        f"{len(shown)} of {len(wanted)} moments from {shown[0] / fps:.1f} to {shown[-1] / fps:.1f} s, {apart / fps:.2g} s apart, in {folder}"
    )


def save_contact_sheet(project, shot):
    """Some twenty-four moments of a shot, each in both formats side by side."""
    files = rendered_frames(project, shot)
    shown = files[:: max(1, len(files) // 24)]
    cell_width, picture_height, cell_height = 640, 270, 276
    sheet = Image.new("RGB", (cell_width * 3, cell_height * -(-len(shown) // 3)))
    for i, file in enumerate(shown):
        frame = Image.open(file).convert("RGB")
        x, y = i % 3 * cell_width, i // 3 * cell_height
        across = x
        for shape in FORMATS:
            size = (picture_height * shape.width // shape.height, picture_height)
            sheet.paste(frame.crop(shape.box(frame.width)).resize(size, Image.LANCZOS), (across, y))
            across += size[0] + 2
        ImageDraw.Draw(sheet).text((x + 4, y + 4), file.stem, fill=(255, 0, 0))
    target = project.films / f"{shot}_sheet.jpg"
    target.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(target, quality=88)
    print(target)


def join_shots(project, shots):
    """Several shots as one numbered row of frames. The files are hard links, so they take no extra space."""
    rows = [frame_files(project, shot) for shot in shots]
    empty = [shot for shot, files in zip(shots, rows) if not files]
    if empty:
        raise SystemExit(f"No frames for {', '.join(empty)}. Run: film.py render NAME")
    joined = "joined"
    folder = project.film_work / joined
    folder.mkdir(parents=True, exist_ok=True)
    for old in frame_files(project, joined):
        old.unlink()
    for i, file in enumerate(file for files in rows for file in files):
        os.link(file, folder / f"{i:05d}.png")
    return joined


def encode_films(project, shots, world):
    """Both films in full quality, smaller copies for sending, and the credits of everything that is seen and heard."""
    plan, assets = json.loads((world / "film.json").read_text()), asset_list.read_assets(world / "assets.csv")
    faults = asset_list.find_problems(assets)
    if faults:
        raise SystemExit("\n".join(faults))
    shot = join_shots(project, shots) if len(shots) > 1 else shots[0]
    seconds = len(frame_files(project, shot)) / plan["fps"]
    if not seconds:
        raise SystemExit(f"No frames for {shot}. Run: film.py render NAME")
    copies = project.films / "share"
    copies.mkdir(parents=True, exist_ok=True)
    (project.films / "credits.txt").write_text(asset_list.write_credits(assets), encoding="utf-8")
    threads = str(max(2, (os.cpu_count() or 4) // 3))
    run_together("Encoding", [[master_command(project, shape, shot, plan, seconds, threads)] for shape in FORMATS])
    run_together("Making the smaller copies", [copy_commands(project, shape, copies, seconds, threads) for shape in FORMATS])
    print(f"{project.films}/walk_16x9.mp4 and walk_9x16.mp4, copies for sending in share/, credits in credits.txt.")


def master_command(project, shape, shot, plan, seconds, threads):
    sound = f"atrim=0:{seconds},loudnorm=I=-27:TP=-3:LRA=11,aresample=48000,afade=t=in:d=0.8,afade=t=out:st={seconds - 1.5}:d=1.5"
    picture = ",".join([shape.crop, GRADE, TO_VIDEO, brighten_filter(plan), LENS])
    return [
        *(ffmpeg(), "-v", "error", "-y"),
        *("-framerate", str(plan["fps"]), "-i", str(project.film_work / shot / "%05d.png")),
        *("-i", str(project.source_assets / "sound/ambience.wav")),
        *("-vf", picture, "-af", sound, "-t", str(seconds)),
        *(*H264, "-crf", "17", "-maxrate", "40M", "-bufsize", "60M", "-threads", threads),
        *("-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(shape.film(project.films))),
    ]


def brighten_filter(plan):
    """A camera opens up in the shade: "brighten" holds [start in, fully in, start out, fully out, gamma added]."""
    if "brighten" not in plan:
        return "null"
    a, b, c, d, gamma = plan["brighten"]
    return f"eq=gamma='1+{gamma}*clip((t-{a})/{b - a},0,1)*clip(({d}-t)/{d - c},0,1)':eval=frame"


def copy_commands(project, shape, folder, seconds, threads):
    """Two passes: the first measures the film, so that the second can meet its size."""
    kilobits = int(FOR_SENDING_MB * 8388.608 / seconds) - 170  # what remains beside the sound
    both = [ffmpeg(), "-v", "error", "-y", "-i", str(shape.film(project.films)), *H264, "-b:v", f"{kilobits}k"]
    both += ["-vf", f"scale='min(iw,{shape.width})':-2", "-pix_fmt", "yuv420p", "-threads", threads]
    both += ["-passlogfile", str(project.film_work / f"pass_{shape.name}")]
    return [
        [*both, "-pass", "1", "-an", "-f", "null", "/dev/null"],
        [*both, "-pass", "2", "-c:a", "copy", "-movflags", "+faststart", str(shape.film(folder))],
    ]


def run_together(what, rows):
    """Rows of commands side by side. Within a row each command waits for the one before."""
    run_row = "import subprocess,sys,json;[subprocess.run(c,check=True) for c in json.loads(sys.argv[1])]"
    jobs = [subprocess.Popen([sys.executable, "-c", run_row, json.dumps(row)]) for row in rows]
    if any([job.wait() for job in jobs]):
        raise SystemExit(f"{what} failed.")


def find_film_faults(project):
    """Returns the faults. Prints what was measured, and the places where something may have popped in or out."""
    faults = []
    for shape in FORMATS:
        film = str(shape.film(project.films))
        tests = ["-vf", "blackdetect=d=0.03,freezedetect=n=-70dB:d=0.1", "-af", "volumedetect", "-f", "null", "-"]
        report = subprocess.run([ffmpeg(), "-i", film, *tests], capture_output=True, text=True).stderr
        if not any(f"{shape.width * k}x{shape.height * k}" in report for k in (1, 2)):
            faults.append(f"{shape.name} is not {shape.width} by {shape.height}, or twice that")
        faults += [f"{shape.name}: {line}" for line in re.findall(r"black_start.*|freeze_start.*", report)]
        if "mean_volume" not in report:
            faults.append(f"{shape.name} has no sound")
        frames = small_grey_frames(film)
        volume = " ".join(re.findall(r"(?:mean|max)_volume.*", report))
        jumps = most_sudden_frames(frames)
        print(f"{shape.name}: {len(frames)} frames, {volume}. Look at frames {jumps}: something near moved fast there, or popped.")
    return faults


def small_grey_frames(film):
    """Every frame as a small grey picture: an array [frames, 270, 480]."""
    small = ["-vf", "scale=480:270:flags=area,format=gray", "-f", "rawvideo", "-"]
    raw = subprocess.run([ffmpeg(), "-v", "error", "-i", film, *small], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, 270, 480).astype(np.float32)


def most_sudden_frames(frames, count=12):
    """Where a patch of the picture changes far more than in the frames before and after."""
    moved = np.abs(np.diff(frames, axis=0))[:, :264].reshape(-1, 22, 12, 40, 12).mean((2, 4))
    jump = moved[1:-1] - np.maximum(moved[:-2], moved[2:])
    return sorted({int(f) + 2 for f in np.unravel_index(np.argsort(jump.ravel())[-count:], jump.shape)[0]})
