#!/usr/bin/env bash
# Run the tests away from your desktop: an empty home folder, a virtual
# screen and a private message bus. Extra arguments go to unittest.
set -euo pipefail
cd "$(dirname "$0")/.."

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp" 2>/dev/null || true' EXIT
mkdir -m 700 "$tmp/home" "$tmp/run"

env -i PATH="$PATH" LANG="${LANG:-C.UTF-8}" HOME="$tmp/home" \
    XDG_RUNTIME_DIR="$tmp/run" GTK_A11Y=none \
    xvfb-run -a dbus-run-session -- \
    python3 -W ignore::DeprecationWarning -m unittest discover -s tests "$@"
