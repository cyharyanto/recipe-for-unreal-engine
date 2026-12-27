#!/usr/bin/env python3
"""Does the recipe help? Gives small situations to an agent with the skill and to the same agent without it, and counts.

  python3 evals/run.py                      every situation, five times each way
  python3 evals/run.py --only one-remark    one of them
  python3 evals/run.py --skill FOLDER       another version of the skill, such as that of a branch: FOLDER/skills

It needs neither Unreal nor a graphics card. It runs `claude plugin eval`, which is one way to do it: each agent gets an empty home
and only the files of its situation, so it sees no notes, no memory and no settings of yours. It uses your own login and plan;
--most is the largest sum that it may cost, at list prices. The situations themselves are plain files that another runner can use.
"""

import argparse
import json
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
HABITS = HERE / "habits"
SETUP = '#!/usr/bin/env bash\n# Puts the files of this situation into the empty folder in which the agent works.\ncp -r "$(dirname "$0")/files/." .\n'
OPENED = "opened the skill"
ASK_WHETHER_OPENED = f"  - name: {OPENED}\n    type: tool_used\n    tool: Skill\n    arm: with-only\n"


def pack(skill, folder):
    """The skill and the situations as a plugin, in a folder of its own. Nothing else of this repository goes along."""
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(skill / "skills", folder / "skills", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(HABITS, folder / "evals")
    for files in (folder / "evals").glob("*/files"):
        (files.parent / "setup.sh").write_text(SETUP, encoding="utf-8")
    for case in (folder / "evals").glob("*/case.yaml"):  # the graders are the last part of each file
        case.write_text(case.read_text(encoding="utf-8") + ASK_WHETHER_OPENED, encoding="utf-8")
    (folder / ".claude-plugin").mkdir()
    (folder / ".claude-plugin/plugin.json").write_text('{"name": "unreal-engine"}', encoding="utf-8")
    return folder


def count(runs):
    """{grader: (how often it was passed, how often it was asked)}. A run that broke off is not counted as an answer."""
    out = {}
    for run in runs:
        for grader in () if run.get("error") else run["graders"]:
            passed, asked = out.get(grader["name"], (0, 0))
            out[grader["name"]] = passed + bool(grader["passed"]), asked + 1
    return out


def report(result):
    """One line for each question: how often it went well with the recipe, and without it, and how often the skill was opened at all.
    An agent that never opened it tells nothing about what is written in it."""
    lines, totals, broken = [], {"with": [0, 0], "without": [0, 0]}, 0
    for case in result["cases"]:
        arms = {arm: count(runs) for arm, runs in case["arms"].items()}
        broken += sum(bool(run.get("error")) for runs in case["arms"].values() for run in runs)
        opened, asked = arms.get("with", {}).pop(OPENED, (0, 0))
        arms.get("without", {}).pop(OPENED, None)
        for name in dict.fromkeys([*arms.get("with", {}), *arms.get("without", {})]):
            cells = []
            for arm in totals:
                passed, asked = arms.get(arm, {}).get(name, (0, 0))
                totals[arm][0] += passed
                totals[arm][1] += asked
                cells.append(f"{passed} of {asked}")
            lines.append(f"{case['name'] + ': ' + name:<48}{cells[0]:>10}{cells[1]:>12}{f'{opened} of {asked}':>14}")
    cells = [f"{passed} of {asked}" for passed, asked in totals.values()]
    lines = [f"{'':<48}{'with':>10}{'without':>12}{'opened it':>14}", *lines, f"{'all':<48}{cells[0]:>10}{cells[1]:>12}"]
    if broken:
        lines.append(f"{broken} runs broke off and are not counted.")
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--skill", type=pathlib.Path, default=HERE.parent, help="the folder that holds skills/")
    p.add_argument("--only", default="*", metavar="NAME")
    p.add_argument("--runs", type=int, default=5)
    p.add_argument("--model", default="claude-sonnet-5-6")
    p.add_argument("--judge", default="claude-sonnet-5-6", help="the model that reads the answers")
    p.add_argument("--most", type=float, default=12.0, metavar="DOLLARS")
    p.add_argument("--out", type=pathlib.Path, default=HERE / "results")
    a = p.parse_args()
    if not shutil.which("claude"):
        raise SystemExit("This runner needs Claude Code 2.1.269 or newer. The situations in evals/habits can be given to any agent.")
    plugin = pack(a.skill.resolve(), a.out.resolve() / "plugin")
    file = a.out.resolve() / "result.json"
    file.unlink(missing_ok=True)
    command = ["claude", "plugin", "eval", plugin, "--case", a.only, "--runs", a.runs, "--model", a.model, "--judge-model", a.judge]
    command += ["--ablation", "with-without", "--concurrency", 6, "--max-cost-usd", a.most, "--threshold", 0]
    command += ["--scaffold", "--trust-plugin", "--no-publish", "--json", file]  # the setup scripts are the one above
    done = subprocess.run([str(part) for part in command], capture_output=True, text=True)
    if not file.exists():
        raise SystemExit(done.stdout + done.stderr)
    result = json.loads(file.read_text(encoding="utf-8"))
    print(report(result))
    print(f"{result['costUsd']:.2f} dollars at list prices, {result['durationSeconds'] / 60:.0f} minutes, {a.model}. Every answer: {file}")
    if result["partial"]:
        sys.exit("Not everything ran. Raise --most, or look at the answers.")


if __name__ == "__main__":
    main()
