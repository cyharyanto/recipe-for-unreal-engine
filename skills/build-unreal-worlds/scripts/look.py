#!/usr/bin/env python3
# /// script
# dependencies = ["pillow==13.0.0"]
# ///
"""The look after every build step: from above, at eye level and close up, side by side in one picture.

  uv run look.py STEP ABOVE EYE CLOSE [MORE...] --project FOLDER

The names are views from the world's world.json. The single pictures lie beside the sheet, in full size.
"""

import sys

from PIL import Image

from command_line import take_option, take_project
from ue import INSIDE, Editor

SIZE = (960, 540)  # of one picture on the sheet


def take_pictures(project, step, views):
    """Returns the files, in the order of the views."""
    files = [project.step_pictures / step / f"{view}.png" for view in views]
    for old in files:
        old.unlink(missing_ok=True)  # an old picture must not pass for a new one
    Editor(project).run_file(INSIDE / "capture.py", f"steps/{step}", *views)
    absent = [file.stem for file in files if not file.exists()]
    if absent:
        raise SystemExit(
            f"No camera in the level is called {', '.join(absent)}. Add the view to world.json, and run the world's scene script again."
        )
    return files


def side_by_side(files):
    width, height = SIZE
    sheet = Image.new("RGB", (width * 2, height * -(-len(files) // 2)))
    for i, file in enumerate(files):
        sheet.paste(Image.open(file).convert("RGB").resize(SIZE, Image.LANCZOS), (i % 2 * width, i // 2 * height))
    return sheet


def main(arguments):
    if len(take_option(arguments, "--project")[1]) < 4:
        raise SystemExit(__doc__)
    project, (step, *views) = take_project(arguments)
    sheet = project.step_pictures / f"{step}.jpg"
    side_by_side(take_pictures(project, step, views)).save(sheet, quality=90)
    print(sheet)


if __name__ == "__main__":
    main(sys.argv[1:])
