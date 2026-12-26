#!/usr/bin/env bash
# Everything that can be checked without Unreal. CI runs exactly this.
set -uo pipefail
cd "$(dirname "$0")/.."
fail=0
bad() { printf 'FAIL: %s\n' "$1"; [ -z "${2:-}" ] || printf '%s\n' "$2"; fail=1; }

# In CI a missing tool is a failure: a check that did not run must not look like one that passed.
missing() { if [ -n "${CI:-}" ]; then bad "$1 was not checked ($2)"; else echo "skipped $1 ($2)"; fi; }
need=skills/build-unreal-worlds/scripts/requirements.txt
if [ -z "${CI:-}" ] && command -v uv >/dev/null; then py=(uv run -q --with-requirements "$need" python); else py=(python3); fi
if command -v ruff >/dev/null; then ruff=(ruff); elif command -v uvx >/dev/null; then ruff=(uvx -q ruff@0.15.16); else ruff=(); fi
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

echo "== tests, and the example's geometry"  # side by side, because none needs another
declare -A jobs
start() { local name="$1"; shift; "$@" >"$work/${name//\//_}.log" 2>&1 & jobs[$name]=$!; }
for t in tests/test_*.py; do start "$t" "${py[@]}" "$t"; done
start corner "${py[@]}" examples/store-corner/build.py --out "$work/corner" check
for name in "${!jobs[@]}"; do wait "${jobs[$name]}" || bad "$name" "$(cat "$work/${name//\//_}.log")"; done
tail -1 "$work/corner.log"

echo "== assets are declared"
for f in examples/*/; do
  [ -f "$f/assets.csv" ] || { bad "$f has no assets.csv"; continue; }
  python3 skills/build-unreal-worlds/scripts/asset_list.py "$f/assets.csv" --no-ai-media || bad "$f/assets.csv"
done

echo "== scripts and data can be read"
for f in scripts/*.sh; do bash -n "$f" || bad "$f"; done
python3 - <<'PY' || bad "data files"
import json, pathlib
for f in [pathlib.Path("package.json"), *pathlib.Path("examples").rglob("*.json"), *pathlib.Path("skills").rglob("*.json")]:
    json.loads(f.read_text(encoding="utf-8"))
PY
if ((${#ruff[@]})); then
  "${ruff[@]}" check -q . || bad "mistakes in Python"
  "${ruff[@]}" format -q --check . || bad "Python layout" "run: ruff format ."
else missing "Python layout" "pip install ruff"; fi

echo "== links and skill"
for l in CLAUDE.md .claude/skills/* .agents/skills/*; do { [ -L "$l" ] && [ -e "$l" ]; } || bad "$l is not a working link"; done
for d in skills/*/; do
  name="$(basename "$d")"
  grep -qx "name: $name" "$d/SKILL.md" || bad "the name in $d/SKILL.md differs from its folder"
  [ "$(wc -l <"$d/SKILL.md")" -lt 500 ] || bad "$d/SKILL.md is too long" "move details to references/"
  if command -v agentskills >/dev/null; then agentskills validate "$d" || bad "skill $d"; else missing "the skill format" "pip install skills-ref"; fi
done

echo "== recipe format"
if command -v introspection >/dev/null; then
  # The checker wants a deployment manifest. This recipe is not deployed, so it gets a temporary one.
  mkdir -p "$work/manifest/.introspection" "$work/manifest/recipe"
  printf 'name: unreal-engine\npath: recipe\ndescription: Check only\n' >"$work/manifest/.introspection/check.yaml"
  git ls-files -z --cached --others --exclude-standard | tar --null -T - -cf - | tar -C "$work/manifest/recipe" -xf -
  report="$(introspection check --non-interactive --work-dir "$work/manifest" 2>&1)" || bad "recipe format" "$report"
  tail -1 <<<"$report"
else missing "the recipe format" "npm install -g @introspection-ai/cli"; fi

echo "== only our own work, and nothing private"
files="$(git ls-files --cached --others --exclude-standard)"
# Engine files, models, textures, sound, film, fonts and archives stay out. The pictures in docs/images are our own renders.
found="$(grep -iE '\.(uasset|umap|uproject|pak|ini|glb|gltf|bin|fbx|obj|blend|usd[acz]?|png|jpe?g|tga|exr|hdr|tiff?|webp|gif|psd|wav|mp3|ogg|flac|mp4|mov|webm|avi|ttf|otf|dll|exe|zip|7z|npz)$' <<<"$files" | grep -vE '^docs/images/[a-z0-9-]+\.jpg$' || true)"
[ -z "$found" ] || bad "files that do not belong in public:" "$found"
R='/ro''ot/'; G='generated with'' \[?(claude|codex|chatgpt|copilot|cursor|gemini)|claude\.ai/code/''session'; C='co-author''ed-by:'; T='Security''Token='   # in parts, so that this file does not match itself
search() { git grep --untracked -nIiE "$1" -- . || true; }
found="$(git grep --untracked -nIE "(/home/[a-z][a-z0-9_-]*/|/Users/[A-Za-z][A-Za-z0-9_-]*/|[A-Z]:[\\\\/]+Users[\\\\/]+[A-Za-z]|$R)" || true)"
[ -z "$found" ] || bad "personal paths:" "$found"
found="$(search "($T|BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{20}|sk-[A-Za-z0-9_-]{20})")"
[ -z "$found" ] || bad "secrets:" "$found"
found="$(search "($G|$C)"; git log --format='%h %B' 2>/dev/null | grep -iE "($G|$C)"; printf '%s\n%s\n' "${PR_TITLE:-}" "${PR_BODY:-}" | grep -iE "($G|$C)" || true)"
[ -z "$found" ] || bad "agent attribution:" "$found"

echo "== the title and text of the pull request"
if [ -n "${PR_TITLE:-}" ]; then
  grep -qE '^(feat|fix|docs|refactor|test|chore|ci|perf)(\([a-z0-9-]+\))?!?: .{3,}' <<<"$PR_TITLE" || bad "the title is not a Conventional Commit" "$PR_TITLE"
  [ "$(wc -c <<<"${PR_BODY:-}")" -gt 80 ] || bad "the text of the pull request is empty, and it becomes the commit message"
  found="$(grep -nE '<!--|^\|.*\||!\[|<img' <<<"${PR_BODY:-}" || true)"
  [ -z "$found" ] || bad "comments, tables or pictures in the text of the pull request:" "$found"
else echo "no pull request here"; fi

if ((fail)); then echo "CHECKS FAILED"; exit 1; fi
echo "ALL CHECKS PASSED"
