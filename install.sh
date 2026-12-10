#!/bin/sh
# Backward-compatible entry point: every option and safety check lives in install.py.
# Usage: ./install.sh --target <dir> [--copy | --symlink] [--force] [--dry-run]
# Run ./install.sh --help (or python3 install.py --help) for flat layouts and packs.
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1; then
    exec "$candidate" "$SCRIPT_DIR/install.py" "$@"
  fi
done
printf 'install.sh: Python 3.11+ is required (python3 not found on PATH).\n' >&2
exit 1
