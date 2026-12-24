#!/usr/bin/env bash
# Build a .deb for Debian and Ubuntu.
#
# Deliberately hand-rolled rather than dh-python: Tuckbox is a single
# pure-Python package with no pip dependencies, so the whole job is
# copying a directory into dist-packages and writing a control file.
# Needs only dpkg-deb, which is on every Debian-family machine.
set -euo pipefail

cd "$(dirname "$0")/.."
ROOT=$(pwd)
VERSION=$(python3 - <<'VER'
import pathlib, re
text = pathlib.Path("tuckbox/__init__.py").read_text()
match = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', text, re.M)
if not match:
    raise SystemExit("could not find __version__ in tuckbox/__init__.py")
print(match.group(1))
VER
)
ARCH=all
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT

PKG="$STAGE/tuckbox_${VERSION}_${ARCH}"
SITE="$PKG/usr/lib/python3/dist-packages"

mkdir -p "$PKG/DEBIAN" "$SITE" "$PKG/usr/bin" \
         "$PKG/usr/share/applications" \
         "$PKG/usr/share/icons/hicolor/scalable/apps" \
         "$PKG/usr/share/doc/tuckbox"

cp -r tuckbox "$SITE/tuckbox"
find "$SITE/tuckbox" -name '__pycache__' -prune -exec rm -rf {} + 2>/dev/null || true

cat > "$PKG/usr/bin/tuckbox" <<'LAUNCH'
#!/usr/bin/env python3
import sys
from tuckbox.cli import main
sys.exit(main())
LAUNCH
chmod 0755 "$PKG/usr/bin/tuckbox"

cp packaging/io.tuckbox.Tuckbox.desktop "$PKG/usr/share/applications/"
sed -i 's|^Exec=.*|Exec=tuckbox manage|' \
    "$PKG/usr/share/applications/io.tuckbox.Tuckbox.desktop"

python3 - \
  "$PKG/usr/share/icons/hicolor/scalable/apps/io.tuckbox.Tuckbox.svg" \
  "$ROOT" <<'ICON'
import sys
sys.path.insert(0, sys.argv[2])
from tuckbox import integration
with open(sys.argv[1], "w") as fh:
    fh.write(integration.ICON_SVG)
ICON

cp README.md LICENSE "$PKG/usr/share/doc/tuckbox/"
gzip -9n "$PKG/usr/share/doc/tuckbox/README.md"

cat > "$PKG/DEBIAN/control" <<CONTROL
Package: tuckbox
Version: $VERSION
Section: utils
Priority: optional
Architecture: $ARCH
Maintainer: Khavish Auckaloo <a.khavish.personal@gmail.com>
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-4.0
Recommends: wl-clipboard | xclip, python3-openpyxl, libnotify-bin,
 desktop-file-utils
Suggests: ydotool, wtype, xdotool
Homepage: https://github.com/khavishauckaloo/tuckbox
Description: Searchable snippet library with a global hotkey picker
 Tuckbox keeps the short text you retype — signatures, addresses, account
 numbers, commands, emoji, templates and small files — and puts it one key
 combination away. Press the hotkey in any application, type part of what
 you want, and it goes on your clipboard, or straight into the window you
 were using.
 .
 Entries are stored in a single SQLite file on your own machine. Tuckbox
 has no account, no sync and makes no network connections.
CONTROL

# A system package is removed with apt, not by the app's own uninstaller.
# Leaving a marker is cheaper than the app guessing from its own path.
mkdir -p "$PKG/usr/share/tuckbox"
echo "deb" > "$PKG/usr/share/tuckbox/install-method"

# Each maintainer script prints what it is doing, and tells the person who
# ran sudo through a desktop notification when it can. Never fatal.
maintainer_script() {   # name, body
    {
        cat <<'HEAD'
#!/bin/sh
set -e
say() { echo "Tuckbox: $*"; }
notify() {
    [ -n "${SUDO_USER:-}" ] && command -v notify-send >/dev/null 2>&1 || return 0
    command -v runuser >/dev/null 2>&1 || return 0
    bus="/run/user/$(id -u "$SUDO_USER")/bus"
    [ -S "$bus" ] || return 0
    timeout 5 runuser -u "$SUDO_USER" -- env \
        "DBUS_SESSION_BUS_ADDRESS=unix:path=$bus" \
        notify-send -a Tuckbox "$1" >/dev/null 2>&1 || true
}
HEAD
        printf '%s\n' "$2"
        echo "exit 0"
    } > "$PKG/DEBIAN/$1"
    chmod 0755 "$PKG/DEBIAN/$1"
}

maintainer_script preinst 'say "installation started"
notify "Tuckbox installation started"
say "copying the program to /usr/lib/python3/dist-packages/tuckbox"
say "adding /usr/bin/tuckbox, the menu entry and the icon"'

maintainer_script postinst 'if [ "$1" = "configure" ]; then
    say "updating the application menu"
    update-desktop-database -q /usr/share/applications 2>/dev/null || true
    say "updating the icon cache"
    gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor 2>/dev/null || true
    say "installation finished. Run: tuckbox setup"
    notify "Tuckbox installation finished"
fi'

maintainer_script prerm 'if [ "$1" = "remove" ]; then
    say "uninstallation started"
    notify "Tuckbox uninstallation started"
    say "removing these files:"
    dpkg -L tuckbox | sed "s/^/    /"
fi'

maintainer_script postrm 'if [ "$1" = "remove" ] || [ "$1" = "purge" ]; then
    say "updating the application menu"
    update-desktop-database -q /usr/share/applications 2>/dev/null || true
    say "uninstallation finished. Your library was not touched."
    notify "Tuckbox uninstallation finished"
fi'

find "$PKG" -type d -exec chmod 0755 {} +
find "$PKG/usr/lib" "$PKG/usr/share" -type f -exec chmod 0644 {} +
chmod 0755 "$PKG/usr/bin/tuckbox"

mkdir -p "$ROOT/dist"
dpkg-deb --build --root-owner-group "$PKG" \
         "$ROOT/dist/tuckbox_${VERSION}_${ARCH}.deb" >/dev/null
echo "dist/tuckbox_${VERSION}_${ARCH}.deb"
