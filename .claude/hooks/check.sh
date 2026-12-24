#!/usr/bin/env bash
# Runs the static project check after edits; exit code 2 shows the errors to Claude.
cd "$CLAUDE_PROJECT_DIR" || exit 0
for py in python3 python; do
  # Really run it: on Windows "python3" can be a Microsoft Store stub.
  if "$py" -c "" >/dev/null 2>&1; then
    "$py" Scripts/check_project.py >&2 || exit 2
    exit 0
  fi
done
exit 0
