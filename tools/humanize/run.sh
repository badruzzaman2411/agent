#!/usr/bin/env bash
# Rebuild humanized/ from the zip archives in the repository root.
#   ./tools/humanize/run.sh            (needs python3; pip install -r tools/humanize/requirements.txt)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
HERE="$ROOT/tools/humanize"
BUILD="${BUILD_DIR:-$ROOT/build/humanize}"
PY="${PYTHON:-python3}"

rm -rf "$BUILD"; mkdir -p "$BUILD/work"
for z in "$ROOT"/*.zip; do unzip -q -o "$z" -d "$BUILD/work"; done

"$PY" "$HERE/humanize_md.py" "$BUILD/work" "$BUILD/md" --report "$BUILD/report.json"
"$PY" "$HERE/manual_edits.py" "$BUILD/md"
"$PY" "$HERE/md2docx.py" "$BUILD/md" "$BUILD/docx" "$BUILD/work"

OUT="$ROOT/humanized"
rm -rf "$OUT/docx" "$OUT/md"; mkdir -p "$OUT"
cp -r "$BUILD/docx" "$OUT/docx"
cp -r "$BUILD/md" "$OUT/md"
cp "$BUILD/report.json" "$OUT/report.json"
(cd "$OUT/docx" && rm -f ../humanized-docx.zip && zip -q -r ../humanized-docx.zip .)
echo "done -> $OUT"
