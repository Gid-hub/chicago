#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [ -x "$SCRIPT_DIR/.venv/bin/python3" ]; then
    PYTHON="$SCRIPT_DIR/.venv/bin/python3"
else
    PYTHON="python3"
fi

EXTRA_FLAG="--keypad6"
for arg in "$@"; do
    if [ "$arg" = "--arcade" ] || [ "$arg" = "--keypad6" ]; then
        EXTRA_FLAG=""
        break
    fi
done

exec "$PYTHON" "$SCRIPT_DIR/src/chicago_1925.py" $EXTRA_FLAG "$@"
