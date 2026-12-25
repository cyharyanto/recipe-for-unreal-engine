#!/usr/bin/env python3
# /// script
# dependencies = ["pillow"]
# ///
"""The look after every build step: from above, at eye level and close up, side by side in one picture.

  uv run look.py STEP ABOVE EYE CLOSE [MORE...] --project FOLDER

The names are views from the world's world.json. The single pictures lie beside the sheet, in full size.
"""

import pathlib
import sys

from PIL import Image

import project as projects
from ue import Editor


def main(argv):
    folder = None
    if "--project" in argv:
        i = argv.index("--project")
        folder = argv[i + 1]
        argv = argv[:i] + argv[i + 2 :]
    if len(argv) < 4:
        raise SystemExit(__doc__)
    step, views = argv[0], argv[1:]
    project = projects.find(folder)
    Editor(project).run(pathlib.Path(__file__).parent / "editor" / "capture.py", f"steps/{step}", *views)
    absent = [v for v in views if not (project / "Captures" / "steps" / step / f"{v}.png").exists()]
    if absent:
        raise SystemExit(
            f"No camera in the level is called {', '.join(absent)}. Add the view to world.json, and run the world's scene script again."
        )
    shots = [Image.open(project / "Captures" / "steps" / step / f"{v}.png").convert("RGB") for v in views]
    w, h = 960, 540
    sheet = Image.new("RGB", (w * 2, h * -(-len(shots) // 2)))
    for i, shot in enumerate(shots):
        sheet.paste(shot.resize((w, h), Image.LANCZOS), (i % 2 * w, i // 2 * h))
    out = project / "Captures" / "steps" / f"{step}.jpg"
    sheet.save(out, quality=90)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1:])
