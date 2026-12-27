#!/usr/bin/env python3
"""What the person meant, as the measure for everything else. It lies in the world folder as intent.json.

  intent.py show WORLD             each of the person's words, who looks after it, and how it stands; fails while something is open
  intent.py brief WORLD            what a reviewer gets: first the cold questions alone, then the person's words with theirs
  intent.py verdict WORLD LINE holds|fails|unsure "WHY"     writes down what a reviewer or the person said about one line

Add --project FOLDER, or set WORLD_PROJECT. The file has five parts:

  world    is: what it is, in a sentence. rules: what holds there, in words, such as "nothing falls"
  aim      how good it is to be, as the person said when they were asked. now: what this version is for, such as "a sketch, to
           see whether the square is too large". in_the_end: what it is to become. limits: what it may take
  viewer   who is there, and how: who, moves (walks, flies or drifts), eye_m (the height of their eyes), nearest_m (how close
           they come to things), width_m (how wide they are)
  cold     questions for somebody who is told nothing yet
  lines    the person's words, each with an id. said: as they said it. reading: how it was understood.
           measured: what a program has to find, in words; the code for it is in the world's own scene_checks.py.
           reviewer: questions about what no program can measure

Without the file, a grown-up walks on the ground, and there is nothing to hold the result against.
"""

import dataclasses
import datetime
import json
import pathlib
import sys

from command_line import run_command

GROWN_UP = 1.65  # metres: the height of the eyes for which the tools were first made
SHOULDERS = 0.44  # metres: the width of that person
NOTICED = 0.010  # metres: the smallest gap that this person sees in passing
MOVES = ("walks", "flies", "drifts")
AIM = ("now", "in_the_end", "limits")
VERDICTS = ("holds", "fails", "unsure")
COLD = ("Where is this, and when? What tells you?", "What does it feel like to be there? Where does that break first?")


@dataclasses.dataclass(frozen=True)
class Viewer:
    who: str = "a grown-up"
    moves: str = "walks"
    eye_m: float = GROWN_UP
    nearest_m: float = 0.0  # when nobody says, as far as their eyes are from the ground
    width_m: float = 0.0  # when nobody says, in proportion to the height of a walker, and that of a person for the others

    @property
    def scale(self):
        """How near this viewer is to things, beside a grown-up on foot. The checks measure in this size."""
        return (self.nearest_m or self.eye_m) / GROWN_UP

    @property
    def notices(self):
        """The smallest gap or overlap that this viewer sees, in metres."""
        return NOTICED * self.scale

    @property
    def size(self):
        """How large the viewer's body is beside a grown-up. It decides the length of a step and the way that has to be free."""
        if self.width_m:
            return self.width_m / SHOULDERS
        return self.eye_m / GROWN_UP if self.moves == "walks" else 1.0


@dataclasses.dataclass(frozen=True)
class Intent:
    world: dict = dataclasses.field(default_factory=dict)
    viewer: Viewer = Viewer()
    cold: tuple = COLD
    lines: tuple = ()
    aim: dict = dataclasses.field(default_factory=dict)

    @classmethod
    def read(cls, folder):
        file = pathlib.Path(folder) / "intent.json"
        if not file.exists():
            return cls()
        told = json.loads(file.read_text(encoding="utf-8"))
        try:
            viewer = Viewer(**told.get("viewer", {}))
        except TypeError as error:
            raise SystemExit(f"{file}: viewer: {error}") from None
        intent = cls(told.get("world", {}), viewer, tuple(told.get("cold") or COLD), tuple(told.get("lines", ())), told.get("aim", {}))
        faults = intent.find_faults()
        if faults:
            raise SystemExit(f"{file}:\n" + "\n".join(faults))
        return intent

    def find_faults(self):
        out = []
        if self.viewer.moves not in MOVES:
            out.append(f"viewer: moves is {', '.join(MOVES)}, and not {self.viewer.moves!r}")
        if self.viewer.eye_m <= 0 or self.viewer.nearest_m < 0 or self.viewer.width_m < 0:
            out.append("viewer: a size is larger than nothing")
        out += [f"aim: {name} is none of {', '.join(AIM)}" for name in self.aim if name not in AIM]
        names = [line.get("id", "a line without an id") for line in self.lines]
        out += [f"{name}: is there twice" for name in sorted({name for name in names if names.count(name) > 1})]
        for name, line in zip(names, self.lines):
            out += [f"{name}: {key} is missing" for key in ("id", "said", "reading") if not line.get(key)]
        return out


def write_result(project, check, covered, findings):
    """A check leaves here what it looked at and what it found, so that a pass can be told from a look that never happened."""
    project.checks.mkdir(parents=True, exist_ok=True)
    result = {"when": now(), "covered": covered, "findings": findings}
    (project.checks / f"{check}.json").write_text(json.dumps(result, indent=1), encoding="utf-8")


def as_text(time):
    return datetime.datetime.fromtimestamp(time).isoformat()


def now():
    return datetime.datetime.now().isoformat()


def read_json(file, otherwise):
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else otherwise


def last_change(world, but=()):
    """When the facts were last changed. A look at the world from before that says nothing about it as it is now."""
    files = [f for f in pathlib.Path(world).rglob("*") if f.is_file() and f.suffix != ".md" and f.name not in but]
    times = [f.stat().st_mtime for f in files if not any(p.startswith((".", "__")) for p in f.relative_to(world).parts)]
    return as_text(max(times, default=0))


def describe_line(line, result, verdicts, changed):
    """(whether it holds, how it stands in words) for one of the person's lines."""
    states = []
    if line.get("measured"):
        found = (result or {"findings": {}})["findings"].get(line["id"])
        if found is None:
            states.append((False, "program: not looked at yet"))
        elif result["when"] < changed:
            states.append((False, "program: the world has changed since it was looked at"))
        else:
            states.append((not found, f"program: {len(found) or 'no'} finding{'s' * (len(found) != 1)} in {result['covered']}"))
    if line.get("reviewer"):
        said = [v for v in verdicts if v["line"] == line["id"]]
        if not said:
            states.append((False, "reviewer: not asked yet"))
        elif said[-1]["when"] < changed:
            states.append((False, f"reviewer: said {said[-1]['verdict']} before the world changed"))
        else:
            states.append((said[-1]["verdict"] == "holds", f"reviewer: {said[-1]['verdict']}, {said[-1]['why']}"))
    if not states:
        states.append((False, "NOBODY LOOKS AFTER THIS"))
    return all(holds for holds, _ in states), "; ".join(text for _, text in states)


def describe_proof(proof, changed):
    """The same for the trial of the checks: a program that notices nothing also finds nothing."""
    if proof is None or proof["when"] < changed:
        return False, "The checks have not been tried on a broken scene since the world changed. Run: scene_check.py prove"
    missed = len(proof["findings"][""])
    return not missed, f"The checks were tried on {proof['covered']}, and missed {missed or 'none'}."


def describe_aim(aim):
    """(whether the person was asked how good it is to be, their answer in words)."""
    missing = [name for name in ("now", "in_the_end") if not aim.get(name)]
    if missing:
        return False, f"How good is it to be? Ask the person, and write it under aim in intent.json. Missing: {', '.join(missing)}"
    return True, "\n".join(f"{name.replace('_', ' ')}: {aim[name]}" for name in AIM if aim.get(name))


def show(project, world):
    intent = Intent.read(world)
    if not intent.lines:
        raise SystemExit("Nobody has written down yet what the person meant. Make intent.json in the world folder, and show it to them.")
    result, verdicts = read_json(project.checks / "scene.json", None), read_json(project.checks / "verdicts.json", [])
    changed, left = last_change(world), 0
    asked, text = describe_aim(intent.aim)
    print(text)
    for line in intent.lines:
        holds, state = describe_line(line, result, verdicts, changed)
        left += not holds
        print(f'{"holds" if holds else "OPEN "}  {line["id"]}: "{line["said"]}"\n         {state}')
    print(f"{len(intent.lines) - left} of {len(intent.lines)} lines hold.")
    tried = True
    if any(line.get("measured") for line in intent.lines):
        tried, text = describe_proof(read_json(project.checks / "proof.json", None), changed)
        print(text)
    sys.exit(bool(left) or not tried or not asked)


def write_brief(intent):
    """What the reviewer reads. The cold questions come first, because an answer that was given beforehand is worth nothing."""
    out = ["FIRST, with the pictures and nothing else:", *(f"  - {question}" for question in intent.cold)]
    out += ["", "THEN, when those are answered. This was asked for:", f"  The world: {intent.world.get('is', 'not described')}"]
    out += [f"  A rule that it keeps: {rule}" for rule in intent.world.get("rules", ())]
    out += [f"  The viewer: {intent.viewer.who}, who {intent.viewer.moves}"]
    if describe_aim(intent.aim)[0]:
        out += [
            f"  This version: {intent.aim['now']}. Judge it as that.",
            f"  In the end: {intent.aim['in_the_end']}. Keep apart what only this asks for.",
        ]
    for line in intent.lines:
        if line.get("reviewer"):
            out += ["", f'  {line["id"]}: "{line["said"]}"', *(f"    - {question}" for question in line["reviewer"])]
    return "\n".join([*out, "", "Answer each line with holds, fails or unsure, and name the picture and the place in it that shows it."])


def brief(_, world):
    print(write_brief(Intent.read(world)))


def verdict(project, world, line, said, why):
    if line not in [entry["id"] for entry in Intent.read(world).lines]:
        raise SystemExit(f"There is no line called {line!r} in intent.json.")
    if said not in VERDICTS:
        raise SystemExit(f"A verdict is {', '.join(VERDICTS)}, and not {said!r}.")
    project.checks.mkdir(parents=True, exist_ok=True)
    file = project.checks / "verdicts.json"
    entries = [*read_json(file, []), {"when": now(), "line": line, "verdict": said, "why": why}]
    file.write_text(json.dumps(entries, indent=1), encoding="utf-8")


if __name__ == "__main__":
    run_command(sys.argv[1:], {"show": show, "brief": brief, "verdict": verdict}, __doc__)
