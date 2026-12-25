#!/usr/bin/env python3
"""Checks what this computer has and what a world needs, before anything is made. It only looks, and installs nothing.

  doctor.py                 what is needed to build a world
  doctor.py --contribute    also what is needed to change the recipe

Every line says what was found, and for what is missing how to get it. The list below is the one home of the
prerequisites: a tool that a script calls belongs here.
"""

import json
import pathlib
import re
import shutil
import subprocess
import sys

from new_project import OLDEST, PLUGINS, engine_version, newest_engine
from project import wsl_path

FREE_GB = 20  # the project of a small corner, its caches, its downloads, and room to film it
VIDEO_GB = 8  # advice and no limit, an estimate for a small corner: with less, keep the world and its films smaller
DISKS = ("NTFS", "ReFS")
FETCHED = "numpy, scipy, pillow, trimesh, shapely, mapbox_earcut and an ffmpeg of its own"

LOOK = r"""
$ErrorActionPreference = 'SilentlyContinue'
$drives = Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | ForEach-Object { @{ name = $_.DeviceID; free = [math]::Floor($_.FreeSpace / 1GB); kind = $_.FileSystem } }
$cards = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0*' | Where-Object { $_.DriverDesc } |
  ForEach-Object { @{ name = $_.DriverDesc; bytes = [long]$_.'HardwareInformation.qwMemorySize' } }
$plugins = @()
if ('ENGINE') { $plugins = Get-ChildItem 'ENGINE\Engine\Plugins' -Recurse -Depth 5 -Filter *.uplugin | ForEach-Object { $_.BaseName } }
@{ windows = [Environment]::OSVersion.Version.ToString(); drives = @($drives); cards = @($cards); plugins = @($plugins) } | ConvertTo-Json -Depth 4 -Compress
"""


def output_of(*command, timeout=120):
    """What a program prints, or an empty string when it is missing or fails."""
    if not shutil.which(command[0]):
        return ""
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=timeout).stdout.strip()
    except (subprocess.TimeoutExpired, OSError):
        return ""


def version_numbers(text):
    """(5, 9) for text that names version 5.9."""
    found = re.search(r"\d+(?:\.\d+)+|\d+", text)
    return tuple(int(x) for x in found[0].split(".")) if found else ()


def installed_engine():
    """(folder, version), or two Nones when no Unreal Engine is installed."""
    try:
        folder = newest_engine()
    except (SystemExit, OSError, subprocess.SubprocessError):
        return None, None
    return folder, engine_version(folder)


def needs_for_building():
    """What building a world needs: (thing, is it there, what was found, how to get it). None means: look yourself."""
    yield (
        "Python 3.10 or newer",
        sys.version_info >= (3, 10),
        sys.version.split()[0],
        "install python3 with the package manager of your Linux",
    )
    uv = output_of("uv", "--version")
    yield "uv", bool(uv), f"{uv}. It fetches {FETCHED} by itself", "https://docs.astral.sh/uv/getting-started/installation/"
    helpers = ("powershell.exe", "curl.exe", "wslpath")
    missing = [h for h in helpers if not shutil.which(h)]
    how = "work inside WSL2, with Windows programs allowed: https://learn.microsoft.com/windows/wsl/filesystems"
    yield "Windows programs from WSL", not missing, ", ".join(helpers), f"not reachable: {', '.join(missing)}. {how}"
    if missing:
        return

    folder, number = installed_engine()
    oldest = ".".join(map(str, OLDEST))
    good = bool(number and number >= OLDEST)
    yield (
        f"Unreal Engine {oldest} or newer",
        good,
        f"{number and '.'.join(map(str, number))} in {folder}",
        "install it with the Epic Games Launcher",
    )
    try:
        seen = json.loads(output_of("powershell.exe", "-NoProfile", "-Command", LOOK.replace("ENGINE", folder or "")) or "{}")
    except json.JSONDecodeError:
        seen = {}
    if good:
        lost = [p for p in PLUGINS if p not in seen.get("plugins", [])]
        yield (
            "Unreal's own plugins",
            not lost,
            ", ".join(PLUGINS),
            f"missing: {', '.join(lost)}. Verify the engine in the launcher",
        )
        templates = wsl_path(folder) / "Templates"
        needed = [templates / "TP_FirstPersonBP", templates / "TemplateResources/High/Characters/Content"]
        there = all(t.exists() for t in needed)
        yield "Unreal's first-person template", there, "found", "launcher: engine, Options, tick 'Templates and Feature Packs'"

    drives = {d["name"]: d for d in seen.get("drives", []) if d["kind"] in DISKS}
    roomy = [f"{n} {d['free']} GB" for n, d in drives.items() if d["free"] >= FREE_GB]
    yield f"{FREE_GB} GB free on a Windows drive", bool(roomy), ", ".join(roomy), "free some space, or use another drive"
    yield judge_graphics_card(seen.get("cards", []))


def judge_graphics_card(cards):
    """The card with the most memory, of any maker. Its size is advice, so a small one never counts as missing."""
    thing = f"A graphics card with ray tracing, {VIDEO_GB} GB or more advised"
    if not cards:
        return thing, None, "Windows named none", "look in the Device Manager"
    best = max(cards, key=lambda c: c["bytes"])
    size = best["bytes"] / 1024**3
    if not size:
        return thing, None, best["name"], "its memory could not be read; compare it with its maker's page"
    if size < VIDEO_GB - 0.5:
        return thing, None, f"{best['name']}, {size:.0f} GB", "start with a small place, and film at a smaller size"
    return thing, True, f"{best['name']}, {size:.0f} GB. Whether it has ray tracing is on its maker's page", ""


def needs_for_contributing():
    """What changing the recipe needs besides. CI has all of it, so a missing one is found there at the latest."""
    root = pathlib.Path(__file__).resolve().parents[3]
    ci = root / ".github/workflows/ci.yml"
    pins = ci.read_text(encoding="utf-8") if ci.exists() else ""
    pin = lambda name: (re.search(re.escape(name) + r"[=@]+([\d.]+)", pins) or [None, "latest"])[1]
    node = re.search(r'node-version: "(\d+)"', pins)
    git = output_of("git", "--version")
    yield (
        "git 2.42 or newer",
        version_numbers(git) >= (2, 42),
        git,
        "needed for this repository's SHA-256 history: https://git-scm.com/downloads",
    )
    yield "GitHub's gh", bool(output_of("gh", "--version")), output_of("gh", "--version").split("\n")[0], "https://cli.github.com"
    have = output_of("node", "--version")
    yield f"Node {node[1] if node else ''}".strip(), version_numbers(have) >= (int(node[1]) if node else 0,), have, "https://nodejs.org"
    for tool, package, get in (
        ("ruff", "ruff", "uv tool install ruff=={}"),
        ("agentskills", "skills-ref", "uv tool install skills-ref=={}"),
        ("introspection", "@introspection-ai/cli", "npm install -g @introspection-ai/cli@{}"),
    ):
        yield tool, bool(shutil.which(tool)), f"CI uses {pin(package)}", get.format(pin(package))


def print_checks(checks):
    """Prints a line for each check and returns the names of what is missing."""
    lost = []
    for thing, there, found, how in checks:
        state, text = {True: ("ok     ", found), False: ("MISSING", how), None: ("look   ", f"{found}; {how}")}[there]
        print(f"{state} {thing}: {text}", flush=True)
        if there is False:
            lost.append(thing)
    return lost


def main(argv):
    if set(argv) - {"--contribute"}:
        print(__doc__)
        return 0
    lost = print_checks(needs_for_building())
    if "--contribute" in argv:
        print("\nTo change the recipe:")
        lost += print_checks(needs_for_contributing())
    print(f"\nMissing: {', '.join(lost)}." if lost else "\nThis computer has what it needs.")
    return bool(lost)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
