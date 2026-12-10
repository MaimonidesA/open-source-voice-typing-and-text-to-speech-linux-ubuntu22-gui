#!/usr/bin/env bash
# Adds "Voice Studio" to the GNOME app grid and Activities search, which is
# how to bring its window back after closing it (closing only hides it).
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$DEST"
python3 - "$REPO" "$DEST" <<'PY'
from pathlib import Path
import sys
repo, destination = map(Path, sys.argv[1:])
# Desktop Exec has its own quoting rules, independent of the shell.
script = str(repo / "voice_studio.py").replace("%", "%%")
for character in ('\\', '"', '`', '$'):
    script = script.replace(character, '\\' + character)
script = ('"' + script + '"').replace('\\', '\\\\')
template = (repo / "voice-studio.desktop.in").read_text()
(destination / "voice-studio.desktop").write_text(template.replace("@SCRIPT@", script))
PY
update-desktop-database "$DEST" >/dev/null 2>&1 || true
echo "Installed $DEST/voice-studio.desktop"
