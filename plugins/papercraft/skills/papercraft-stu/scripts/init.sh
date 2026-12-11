#!/usr/bin/env bash
# Set up the current folder as a studio project for this skill (idempotent: run again after a plugin update,
# since the plugin then lives in a new folder). Usage: bash <skill>/scripts/init.sh [project dir]
set -euo pipefail
skill="$(cd "$(dirname "$0")/.." && pwd)"
root="$(cd "${1:-.}" && pwd)"
mkdir -p "$root/episodes" "$root/library/characters" "$root/library/sets"

cat > "$root/studio" <<EOF
#!/usr/bin/env bash
# The animation studio's command line: ./studio --help   (written by $skill/scripts/init.sh)
here="\$(cd "\$(dirname "\$0")" && pwd)"
export STUDIO_ROOT="\${STUDIO_ROOT:-\$here}"
skill="\${STUDIO_SKILL:-$skill}"
if [ ! -f "\$skill/scripts/studio.py" ]; then
  echo "skill not found at \$skill (plugin updated or moved?): run its scripts/init.sh in this folder again" >&2; exit 1
fi
if [ ! -x "\$here/.venv/bin/python" ]; then
  echo "missing .venv: run \$skill/scripts/init.sh in this folder" >&2; exit 1
fi
exec "\$here/.venv/bin/python" "\$skill/scripts/studio.py" "\$@"
EOF
chmod +x "$root/studio"

command -v uv >/dev/null || { echo "uv is required: https://docs.astral.sh/uv/" >&2; exit 1; }
command -v ffmpeg >/dev/null || echo "warning: ffmpeg is not on PATH (needed for voice, animatic, render, post)" >&2
[ -x "$root/.venv/bin/python" ] || uv venv "$root/.venv" --python 3.12
uv pip install --quiet --python "$root/.venv/bin/python" pyyaml jsonschema edge-tts playwright==1.65.3 pillow numpy
"$root/.venv/bin/python" -m playwright install chromium
gi="$root/.gitignore"
for l in .venv/ .studio-skill; do grep -qxF "$l" "$gi" 2>/dev/null || echo "$l" >> "$gi"; done
cd "$root" && ./studio doctor
