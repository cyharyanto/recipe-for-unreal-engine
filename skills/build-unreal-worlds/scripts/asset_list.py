#!/usr/bin/env python3
"""Reads and checks a world's assets.csv: where every piece of third-party or generated media comes from.

  asset_list.py FILE.csv [--no-ai-media]

Every asset names its source, author, licence and origin. Media that an AI model put out directly carries a label in
its own file, and keeps the way back: the tool, the original that it was derived from, and the prompt. Training AI on an
asset needs a recorded yes. The check reads what is declared; whether it is true is for the people who review it.
"""

import csv
import sys

COLUMNS = "name,kind,source,author,licence,origin,ai_tool,ai_source,ai_prompt,ai_label,ai_training,ai_training_consent,size,changes".split(
    ","
)
KINDS = {"texture", "model", "template", "font", "image", "video", "audio", "music", "animation", "other"}
ORIGINS = {
    "made": "captured, modelled, drawn, played or recorded by people",
    "code": "produced by a program that can be read and run again",
    "engine": "comes with the engine that the user installed",
    "ai-media": "an image, video, sound or movement that an AI model put out directly",
}


def read_assets(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def find_problems(rows, ai_media=True):
    """Every fault as one sentence. An empty list means the declaration is complete."""
    out, seen = [], set()
    for i, r in enumerate(rows, 2):
        name = r.get("name") or f"line {i}"
        missing = [c for c in COLUMNS if r.get(c) is None]
        if missing:
            out.append(f"{name}: the columns {', '.join(missing)} are missing")
            continue
        if name in seen:
            out.append(f"{name}: is listed twice")
        seen.add(name)
        out += [f"{name}: {c} is empty" for c in ("source", "author", "licence") if not r[c].strip()]
        if r["kind"] not in KINDS:
            out.append(f"{name}: kind {r['kind']!r} is not one of {', '.join(sorted(KINDS))}")
        if r["origin"] not in ORIGINS:
            out.append(f"{name}: origin {r['origin']!r} is not one of {', '.join(ORIGINS)}")
        if r["origin"] == "ai-media":
            if not ai_media:
                out.append(f"{name}: is AI media, and this place takes none")
            out += [f"{name}: AI media needs {c}" for c in ("ai_tool", "ai_source", "ai_prompt", "ai_label") if not r[c].strip()]
        if r["ai_training"] not in ("yes", "no"):
            out.append(f"{name}: ai_training is yes or no")
        if r["ai_training"] == "yes" and not r["ai_training_consent"].strip():
            out.append(f"{name}: training needs a link or note that shows who agreed, and to what")
    return out


def ai_media_notice(rows):
    """One line for the credits that names the AI media among these assets, or an empty string when there is none."""
    used = [f"{r['name']} ({r['ai_tool']})" for r in rows if r["origin"] == "ai-media"]
    return "AI-generated assets used: " + ", ".join(used) if used else ""


def write_credits(rows):
    """The text that goes with a film or a picture: every asset with its author, licence and source."""
    lines = [f"{r['name']} by {r['author']}, {r['licence']}, {r['source']}" for r in rows]
    return "\n".join(([ai_media_notice(rows), ""] if ai_media_notice(rows) else []) + lines) + "\n"


if __name__ == "__main__":
    if len(sys.argv) < 2 or "--help" in sys.argv:
        sys.exit(__doc__)
    found = find_problems(read_assets(sys.argv[1]), ai_media="--no-ai-media" not in sys.argv)
    print("\n".join(found) or "Every asset is declared.")
    sys.exit(bool(found))
