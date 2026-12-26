#!/usr/bin/env python3
# /// script
# dependencies = ["numpy==2.5.5", "pillow==13.0.0"]
# ///
"""Measures whether global illumination works: how much brighter the shade of one view is with it than without.

  uv run light_check.py VIEW --project FOLDER

VIEW is a name from the world's world.json. Choose one with shade in it, such as the wall under a roof. Both pictures stay
in Captures/gi of the project.
"""

import sys

import numpy as np
from PIL import Image

from command_line import asks_for_help, take_project
from ue import INSIDE, Editor

LEAST = 1.05  # the shade is at least this many times as bright with indirect light, or the light does not work


def shade(picture):
    """Which pixels are the darker half of a picture."""
    return picture <= np.median(picture)


def gain_in_shade(lit, unlit):
    """How many times brighter the places are that lie in the dark without indirect light. Pictures as arrays from 0 to 1."""
    dark = shade(unlit)
    return float(lit[dark].mean() / max(unlit[dark].mean(), 1e-6))


def brightness(file):
    return np.asarray(Image.open(file).convert("L"), float) / 255


def main(arguments):
    if asks_for_help(arguments):
        raise SystemExit(__doc__)
    project, (view, *_) = take_project(arguments)
    Editor(project).run_file(INSIDE / "light_on_and_off.py", view)
    lit, unlit = (brightness(project.light_pictures / f"{name}.png") for name in ("on", "off"))
    dark = shade(unlit)
    gain = gain_in_shade(lit, unlit)
    print(
        f"In the shade of {view}: {lit[dark].mean():.3f} with indirect light, {unlit[dark].mean():.3f} without, {gain:.2f} times as bright."
    )
    if gain < LEAST:
        raise SystemExit(
            "Indirect light makes no difference there. Look at the global illumination settings, or choose a view with more shade."
        )


if __name__ == "__main__":
    main(sys.argv[1:])
