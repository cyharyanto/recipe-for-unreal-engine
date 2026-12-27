#!/usr/bin/env python3
"""What does Unreal forget when the project is opened again? Some things hold in the open editor, are saved without a word, and are
different after a restart. Run this before a long render, and when a new way of placing things comes into the world.

  python3 restart_check.py before      writes down how every part of the level stands
  python3 ue.py quit, ue.py launch and ue.py wait
  python3 restart_check.py after       compares, and names each part that is gone, new or different

Add --project FOLDER. Give a thing that was forgotten another way to be saved, and compare again.
"""

import collections
import json
import sys

from command_line import run_command
from project import unreal_path
from ue import INSIDE, Editor

NEAR = {"place": 0.5, "turn": 0.005, "size": 0.001}  # centimetres, parts of a quaternion, and a factor: what counts as the same
SHOWN = 40


def write_state(project, when):
    file = project.checks / f"level_{when}.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.unlink(missing_ok=True)  # an old state must not pass for this one
    Editor(project).run_file(INSIDE / "level_state.py", unreal_path(file))
    return json.loads(file.read_text(encoding="utf-8"))


def is_same(quality, one, other):
    if quality not in NEAR or one is None or other is None:
        return one == other
    signs = (1, -1) if quality == "turn" else (1,)  # a quaternion and its negative are the same turn
    return any(all(abs(a - sign * b) <= NEAR[quality] for a, b in zip(one, other)) for sign in signs)


def find_forgotten(before, after):
    """[(what kind of change, the part, what it says)] for each difference between two states."""
    found = [("gone", part, "") for part in before.keys() - after.keys()] + [("new", part, "") for part in after.keys() - before.keys()]
    for part in before.keys() & after.keys():
        for quality, was in before[part].items():
            if not is_same(quality, was, after[part][quality]):
                found.append((quality, part, f"was {was}, is {after[part][quality]}"))
    return sorted(found)


def compare(project):
    file = project.checks / "level_before.json"
    if not file.exists():
        raise SystemExit("Nothing was written down before the restart. Run: restart_check.py before")
    before, after = json.loads(file.read_text(encoding="utf-8")), write_state(project, "after")
    if before["editor"] == after["editor"]:
        raise SystemExit("This is still the same editor. Close it and start it again, then compare: ue.py quit, ue.py launch, ue.py wait")
    if before["level"] != after["level"]:
        raise SystemExit(f"Another level is open: {after['level']} in place of {before['level']}. Nothing was compared.")
    if not before["parts"]:
        raise SystemExit("The level had no parts when it was written down, so there is nothing to compare.")
    found = find_forgotten(before["parts"], after["parts"])
    for kind, part, change in found[:SHOWN]:
        print(f"FAIL {kind}: {part} {change}".rstrip())
    if found:
        kinds = ", ".join(f"{count} {kind}" for kind, count in collections.Counter(kind for kind, *_ in found).most_common())
        raise SystemExit(f"{len(found)} differences after the restart: {kinds}. The first {min(SHOWN, len(found))} are above.")
    print(f"All {len(before['parts'])} parts stand as they did before the restart.")


COMMANDS = {"before": lambda project: write_state(project, "before"), "after": compare}

if __name__ == "__main__":
    run_command(sys.argv[1:], COMMANDS, __doc__)
