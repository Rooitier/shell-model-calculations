#!/bin/bash
# Double-click to start the shell-model interface (Mac and Linux). Close this window to stop it.
cd "$(dirname "$0")" || exit 1
PY="$PWD/tools/env/bin/python3"
[ -x "$PY" ] || PY=/usr/bin/python3
if [ ! -x kshell/bin/kshell.exe ]; then echo "Run the installer first (see README.md)."; read -r -p "Press Enter to close."; exit 1; fi
if [ -f tools/installed-in ] && [ "$(cat tools/installed-in)" != "$PWD" ]; then
  echo "This folder was moved after it was installed. Run the installer again; your calculations are kept."; read -r -p "Press Enter to close."; exit 1; fi
cd interface && exec "$PY" server.py "$@"
