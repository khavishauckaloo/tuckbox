"""Desktop integration: autostart, menu entry, icon and removal.

There are two autostart methods:

    XDG autostart   ~/.config/autostart/tuckbox.desktop
    systemd user    ~/.config/systemd/user/tuckbox.service

wlroots compositors (Hyprland, Sway, Niri) read neither, so the user is
given a line for their config.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from . import config

AUTOSTART_DIR = config.CONFIG_DIR.parent / "autostart"
AUTOSTART_FILE = AUTOSTART_DIR / "tuckbox.desktop"

SYSTEMD_DIR = config.CONFIG_DIR.parent / "systemd" / "user"
SYSTEMD_UNIT = SYSTEMD_DIR / "tuckbox.service"

DESKTOP_DIR = config.DATA_DIR.parent / "applications"
DESKTOP_FILE = DESKTOP_DIR / "io.tuckbox.Tuckbox.desktop"

ICON_DIR = config.DATA_DIR.parent / "icons" / "hicolor" / "scalable" / "apps"
ICON_FILE = ICON_DIR / "io.tuckbox.Tuckbox.svg"

ICON_NAME = "io.tuckbox.Tuckbox"
FALLBACK_ICON_NAME = "edit-paste"

WLROOTS_HINTS = {
    "hyprland": 'exec-once = tuckbox daemon        # ~/.config/hypr/hyprland.conf',
    "sway": "exec tuckbox daemon                 # ~/.config/sway/config",
    "niri": 'spawn-at-startup "tuckbox" "daemon" # ~/.config/niri/config.kdl',
    "river": "riverctl spawn 'tuckbox daemon'    # your init script",
}


def launcher_argv(action: str = "daemon") -> list[str]:
    """The command that runs `action`, as a list, since paths may contain
    spaces. Uses an installed `tuckbox` if there is one, otherwise this
    checkout.
    """
    # Look next to the interpreter before PATH, which covers venv and pipx. Do
    # not resolve() the path: a venv's python is a symlink to the system one.
    sibling = Path(sys.executable).parent / "tuckbox"
    if sibling.is_file() and os.access(sibling, os.X_OK):
        return [str(sibling), action]

    found = shutil.which("tuckbox")
    if found:
        return [found, action]

    # A session started by systemd often has a bare PATH, so the usual
    # place for a `pip install --user` script is checked by hand before
    # falling back to a source tree that a packaged install does not have.
    user_bin = Path.home() / ".local" / "bin" / "tuckbox"
    if user_bin.is_file() and os.access(user_bin, os.X_OK):
        return [str(user_bin), action]

    entry = Path(__file__).resolve().parent.parent / "bin" / "tuckbox"
    if entry.is_file():
        return [sys.executable, str(entry), action]

    return [sys.executable, "-m", "tuckbox.cli", action]


def launcher_command(action: str = "daemon") -> str:
    """The same command as one string, quoted for a config file or a shell."""
    argv = launcher_argv(action)
    return shlex.join(argv)


def compositor() -> str | None:
    """Lowercase name of a wlroots-style compositor, if that's what's running."""
    for var in ("XDG_CURRENT_DESKTOP", "XDG_SESSION_DESKTOP", "DESKTOP_SESSION"):
        value = (os.environ.get(var) or "").lower()
        for name in WLROOTS_HINTS:
            if name in value:
                return name
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return "hyprland"
    if os.environ.get("SWAYSOCK"):
        return "sway"
    return None


def wlroots_hint() -> str | None:
    name = compositor()
    return WLROOTS_HINTS.get(name) if name else None


def has_systemd() -> bool:
    if not shutil.which("systemctl"):
        return False
    try:
        res = subprocess.run(
            ["systemctl", "--user", "is-system-running"],
            capture_output=True, timeout=4,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    # "degraded" and "starting" still mean a usable user manager.
    return res.returncode == 0 or b"running" in res.stdout or b"degraded" in res.stdout


# ------------------------------------------------------------------- files

DESKTOP_TEMPLATE = """\
[Desktop Entry]
Type=Application
Name=Tuckbox
GenericName=Snippet library
Comment=Search your snippets, emoji, templates and images
Exec={exec_cmd}
Icon={icon}
Terminal=false
Categories=Utility;TextTools;
Keywords=snippet;emoji;template;clipboard;expander;
StartupNotify=false
"""

AUTOSTART_TEMPLATE = DESKTOP_TEMPLATE + """\
X-GNOME-Autostart-enabled=true
X-KDE-autostart-after=panel
NoDisplay=true
"""

SYSTEMD_TEMPLATE = """\
[Unit]
Description=tuckbox resident picker
PartOf=graphical-session.target
After=graphical-session.target

[Service]
Type=simple
ExecStart={exec_cmd}
Restart=on-failure
RestartSec=3

[Install]
WantedBy=graphical-session.target
"""

ICON_SVG = """\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
  <!-- a bordered dark tile, so it stands off a dark page or panel -->
  <rect x="2" y="2" width="60" height="60" rx="14" fill="#1e1e1e"
        stroke="#e5e7eb" stroke-width="3"/>
  <!-- things tucked inside -->
  <rect x="22" y="14" width="8" height="18" rx="2" fill="#a0a0a0"/>
  <rect x="34" y="10" width="8" height="22" rx="2" fill="#eeeeee"/>
  <!-- the box, with a prompt on its front -->
  <path d="M11 29h42v19a5 5 0 0 1-5 5H16a5 5 0 0 1-5-5z" fill="#e5e7eb"/>
  <path d="M20 36l6 5-6 5" fill="none" stroke="#111111" stroke-width="3.5"
        stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M31 46h11" stroke="#111111" stroke-width="3.5" stroke-linecap="round"/>
</svg>
"""


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def refresh_desktop_caches() -> None:
    """Tell the desktop that menu entries or icons changed.

    Without this the launcher can linger in the menu after removal, or fail
    to appear after install, until the next login.
    """
    jobs: list[tuple[str, list[str]]] = []
    for folder in menu_locations():
        jobs.append(("update-desktop-database", [str(folder)]))
    jobs.append(("gtk-update-icon-cache", ["-qtf", str(ICON_DIR.parents[2])]))
    standard_hicolor = Path.home() / ".local" / "share" / "icons" / "hicolor"
    if standard_hicolor != ICON_DIR.parents[2]:
        jobs.append(("gtk-update-icon-cache", ["-qtf", str(standard_hicolor)]))

    for tool, args in jobs:
        if shutil.which(tool):
            try:
                subprocess.run([tool, *args], capture_output=True, timeout=20)
            except (OSError, subprocess.SubprocessError):
                pass


def focus_policy() -> tuple[str, str | None]:
    """Whether the desktop lets an app bring itself to the front (GNOME's
    focus-new-windows). On 'strict' it cannot, so we report the setting.
    """
    try:
        out = subprocess.run(
            ["gsettings", "get", "org.gnome.desktop.wm.preferences",
             "focus-new-windows"],
            capture_output=True, text=True, timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return ("unknown", None)
    if out.returncode != 0:
        return ("unknown", None)

    value = out.stdout.strip().strip("'\"")
    if value == "strict":
        return (value, "your desktop is set to never let a window bring "
                       "itself to the front — the picker will open behind "
                       "what you are using. Change it with:\n"
                       "                      gsettings set "
                       "org.gnome.desktop.wm.preferences focus-new-windows "
                       "smart")
    return (value or "unknown", None)


def desktop_report() -> list[tuple[str, str]]:
    """List everything needed for the launcher to appear in the menu."""
    rows: list[tuple[str, str]] = []

    for folder in menu_locations():
        path = folder / DESKTOP_FILE.name
        rows.append((str(path), "written" if path.is_file() else "MISSING"))

    exec_line = menu_command()
    program = exec_line.split(" ")[0].strip('"')
    rows.append((f"runs {exec_line}",
                 "ok" if Path(program).exists()
                 else "MISSING - that path does not exist"))

    shortcut = desktop_shortcut_path()
    if shortcut is None:
        rows.append(("icon on your desktop",
                     "no Desktop folder on this system"))
    else:
        rows.append((f"icon on your desktop {shortcut}",
                     "written" if shortcut.is_file() else "MISSING"))

    rows.append((f"icon {ICON_FILE}",
                 "written" if ICON_FILE.is_file() else "MISSING"))

    share = str(DESKTOP_DIR.parent)
    home_data = os.environ.get("XDG_DATA_HOME") or str(
        Path.home() / ".local" / "share"
    )
    dirs = [d for d in os.environ.get("XDG_DATA_DIRS", "").split(":") if d]
    if not dirs or share in dirs or share == home_data:
        rows.append((f"menu reads {share}", "yes"))
    else:
        rows.append((f"menu reads {share}",
                     "NO - not in XDG_DATA_DIRS, so your menu will not "
                     "look there"))

    if not shutil.which("update-desktop-database"):
        rows.append(("update-desktop-database",
                     "missing - install desktop-file-utils so the menu "
                     "is told about new entries"))

    if shutil.which("desktop-file-validate") and DESKTOP_FILE.is_file():
        try:
            res = subprocess.run(
                ["desktop-file-validate", str(DESKTOP_FILE)],
                capture_output=True, text=True, timeout=15,
            )
            rows.append((
                "the file is valid",
                "yes" if res.returncode == 0
                else (res.stdout or res.stderr).strip().splitlines()[0],
            ))
        except (OSError, subprocess.SubprocessError):
            pass

    return rows


def desktop_entry_problem() -> str | None:
    """Why the launcher might not show up, if anything.

    The file can be written perfectly and still never appear: the menu
    only reads directories listed in XDG_DATA_DIRS, and some minimal
    setups leave the per-user one out.
    """
    if not DESKTOP_FILE.is_file():
        return f"the launcher was not written to {DESKTOP_FILE}"

    share = str(DESKTOP_DIR.parent)
    dirs = os.environ.get("XDG_DATA_DIRS", "")
    listed = [d for d in dirs.split(":") if d]
    home_data = os.environ.get("XDG_DATA_HOME") or str(
        Path.home() / ".local" / "share"
    )
    if listed and share not in listed and share != home_data:
        return (f"{share} is not in XDG_DATA_DIRS, so your menu may not "
                "look there")

    exec_path = menu_command().split()[0]
    if exec_path.startswith("/") and not Path(exec_path).exists():
        return f"the launcher points at {exec_path}, which is not there"
    return None


def desktop_command(action: str) -> str:
    """The command as a .desktop file or a systemd unit wants it.

    A path with a space in it has to be in double quotes, or the file is
    invalid and the entry is skipped without a word being said.
    """
    return " ".join(f'"{part}"' if " " in part else part
                    for part in launcher_argv(action))


def menu_command() -> str:
    """What the application-menu entry should run."""
    return desktop_command("manage")


def desktop_entry_is_current() -> bool:
    """Is the launcher there, and does it point at a tuckbox that exists?

    The second half matters. An entry written while running from an
    unpacked download keeps pointing into that folder, so deleting the
    download leaves a menu entry that does nothing at all when clicked.
    """
    for folder in menu_locations():
        if not (folder / DESKTOP_FILE.name).is_file():
            return False
    if not ICON_FILE.is_file():
        return False
    try:
        text = DESKTOP_FILE.read_text(encoding="utf-8")
    except OSError:
        return False

    for line in text.splitlines():
        if not line.startswith("Exec="):
            continue
        program = line[5:].split(" ")[0].strip('"')
        if not Path(program).exists():
            return False      # stale: rewrite it pointing somewhere real
        return line == f"Exec={menu_command()}"
    return False


def desktop_folder() -> Path | None:
    """The user's Desktop folder, whatever it is called here.

    It is not always ~/Desktop: the name is translated, and the folder
    can be moved or switched off entirely. xdg-user-dir knows; failing
    that, the same answer is in user-dirs.dirs.
    """
    if shutil.which("xdg-user-dir"):
        try:
            res = subprocess.run(["xdg-user-dir", "DESKTOP"],
                                 capture_output=True, text=True, timeout=10)
            if res.returncode == 0:
                found = Path(res.stdout.strip())
                # A desktop that is switched off reports the home folder.
                if found.is_dir() and found != Path.home():
                    return found
        except (OSError, subprocess.SubprocessError):
            pass

    dirs_file = Path(config.CONFIG_DIR).parent / "user-dirs.dirs"
    try:
        for line in dirs_file.read_text(encoding="utf-8").splitlines():
            if not line.startswith("XDG_DESKTOP_DIR="):
                continue
            raw = line.split("=", 1)[1].strip().strip('"')
            found = Path(raw.replace("$HOME", str(Path.home())))
            if found.is_dir() and found != Path.home():
                return found
    except OSError:
        pass

    fallback = Path.home() / "Desktop"
    return fallback if fallback.is_dir() else None


def desktop_shortcut_path() -> Path | None:
    folder = desktop_folder()
    return folder / DESKTOP_FILE.name if folder else None


def install_desktop_shortcut() -> Path | None:
    """Put an icon on the desktop. GNOME needs the file to be executable and
    marked trusted.
    """
    path = desktop_shortcut_path()
    if path is None:
        return None

    _write(path, DESKTOP_TEMPLATE.format(exec_cmd=menu_command(),
                                         icon=ICON_NAME))
    try:
        path.chmod(0o755)
    except OSError:
        return path

    if shutil.which("gio"):
        try:
            subprocess.run(
                ["gio", "set", str(path), "metadata::trusted", "true"],
                capture_output=True, timeout=10,
            )
        except (OSError, subprocess.SubprocessError):
            pass
    return path


def menu_locations() -> list[Path]:
    """Every folder the menu might read. If XDG_DATA_HOME is unusual, also
    write to ~/.local/share/applications.
    """
    places = [DESKTOP_DIR]
    standard = Path.home() / ".local" / "share" / "applications"
    if standard not in places:
        places.append(standard)
    return places


def install_desktop_entry(announce: bool = False) -> list[Path]:
    """Install the menu entry and icon. Returns the paths written."""
    written: list[Path] = []
    text = DESKTOP_TEMPLATE.format(exec_cmd=menu_command(), icon=ICON_NAME)

    _write(ICON_FILE, ICON_SVG)
    written.append(ICON_FILE)
    standard_icons = (Path.home() / ".local" / "share" / "icons" /
                      "hicolor" / "scalable" / "apps")
    if standard_icons != ICON_DIR:
        alt = standard_icons / ICON_FILE.name
        _write(alt, ICON_SVG)
        written.append(alt)

    for folder in menu_locations():
        path = folder / DESKTOP_FILE.name
        _write(path, text)
        try:
            path.chmod(0o644)   # some menus skip anything odd
        except OSError:
            pass
        written.append(path)

    shortcut = install_desktop_shortcut()
    if shortcut is not None:
        written.append(shortcut)

    refresh_desktop_caches()
    if announce:
        from . import notify

        notify.send(
            "Tuckbox installed",
            "It's in your application menu, under Tuckbox.",
        )
    return written


def ensure_desktop_entry() -> bool:
    """Create the launcher if it is missing or out of date. Returns True if
    written.

    Python wheels have no post-install step, so this runs on first start.
    """
    if desktop_entry_is_current():
        return False
    try:
        install_desktop_entry()
    except (OSError, subprocess.SubprocessError):
        return False
    return True


# --------------------------------------------------------------- autostart


@dataclass
class AutostartState:
    xdg: bool
    systemd: bool
    systemd_available: bool
    hint: str | None

    @property
    def enabled(self) -> bool:
        return self.xdg or self.systemd

    def describe(self) -> str:
        if not self.enabled:
            return "Tuckbox will not start on its own at login."
        parts = []
        if self.xdg:
            parts.append("desktop autostart")
        if self.systemd:
            parts.append("systemd user service")
        return "Starts at login via " + " and ".join(parts) + "."


def autostart_state() -> AutostartState:
    systemd_enabled = False
    available = has_systemd()
    if available and SYSTEMD_UNIT.is_file():
        try:
            res = subprocess.run(
                ["systemctl", "--user", "is-enabled", "tuckbox.service"],
                capture_output=True, timeout=5,
            )
            systemd_enabled = res.stdout.strip() == b"enabled"
        except (OSError, subprocess.SubprocessError):
            systemd_enabled = False
    return AutostartState(
        xdg=AUTOSTART_FILE.is_file(),
        systemd=systemd_enabled,
        systemd_available=available,
        hint=wlroots_hint(),
    )


def enable_autostart(use_systemd: bool | None = None) -> list[str]:
    """Turn on start-at-login. Returns human-readable notes about what it did."""
    notes = []
    cmd = desktop_command("daemon")

    _write(AUTOSTART_FILE, AUTOSTART_TEMPLATE.format(exec_cmd=cmd, icon=ICON_NAME))
    notes.append(f"wrote {AUTOSTART_FILE}")

    want_systemd = has_systemd() if use_systemd is None else use_systemd
    if want_systemd and has_systemd():
        _write(SYSTEMD_UNIT, SYSTEMD_TEMPLATE.format(exec_cmd=cmd))
        try:
            subprocess.run(["systemctl", "--user", "daemon-reload"],
                           capture_output=True, timeout=15)
            res = subprocess.run(
                ["systemctl", "--user", "enable", "tuckbox.service"],
                capture_output=True, timeout=15,
            )
            if res.returncode == 0:
                notes.append("enabled tuckbox.service")
            else:
                notes.append(
                    "systemd unit written but not enabled: "
                    + res.stderr.decode(errors="replace").strip()
                )
        except (OSError, subprocess.SubprocessError) as exc:
            notes.append(f"systemd unit written, enable failed: {exc}")

    hint = wlroots_hint()
    if hint:
        notes.append(
            "Your compositor ignores desktop autostart. Add this line to its "
            f"config instead:\n    {hint}"
        )
    return notes


def disable_autostart(stop_service: bool = True) -> list[str]:
    """Turn off start-at-login.

    `stop_service` is False when the caller *is* the service: stopping
    it would kill the process part-way through its own uninstall.
    """
    notes = []
    if AUTOSTART_FILE.is_file():
        AUTOSTART_FILE.unlink()
        notes.append(f"removed {AUTOSTART_FILE}")

    if SYSTEMD_UNIT.is_file():
        if has_systemd():
            steps = [["disable", "tuckbox.service"]]
            if stop_service:
                steps.append(["stop", "tuckbox.service"])
            for args in steps:
                try:
                    subprocess.run(["systemctl", "--user", *args],
                                   capture_output=True, timeout=15)
                except (OSError, subprocess.SubprocessError):
                    pass
        SYSTEMD_UNIT.unlink()
        notes.append("removed the systemd user service")
        if has_systemd():
            try:
                subprocess.run(["systemctl", "--user", "daemon-reload"],
                               capture_output=True, timeout=15)
            except (OSError, subprocess.SubprocessError):
                pass

    if not notes:
        notes.append("autostart was not enabled")
    return notes


# --------------------------------------------------------------- uninstall


@dataclass
class UninstallReport:
    removed: list[Path]
    backup: Path | None
    notes: list[str]
    package_left: bool = False


def installed_via_pip() -> bool:
    """True when tuckbox looks like a pip-installed package rather than a checkout."""
    here = Path(__file__).resolve()
    return "site-packages" in here.parts or "dist-packages" in here.parts


def removable_paths(keep_library: bool = False) -> list[Path]:
    """Everything uninstall would delete, in the order it would go."""
    paths = [AUTOSTART_FILE, SYSTEMD_UNIT, DESKTOP_FILE, ICON_FILE]
    if not keep_library:
        paths += [config.DATA_DIR, config.CONFIG_DIR, config.CACHE_DIR]
    return [p for p in paths if p.exists()]


def backup_destination() -> Path:
    stamp = time.strftime("%Y%m%d-%H%M")
    home = Path.home()
    target = home / f"tuckbox-backup-{stamp}.tuckbox"
    if os.access(home, os.W_OK):
        return target
    return Path(tempfile.gettempdir()) / target.name


#: How many steps uninstall() reports to its progress function.
UNINSTALL_STEPS = 7

#: The most files listed one by one for a folder that is being deleted.
LIST_LIMIT = 200


def _files_in(directory: Path) -> list[str]:
    """What is inside a folder, so it can be shown before it goes."""
    found = sorted(p for p in directory.rglob("*") if p.is_file())
    lines = [f"deleting {p}" for p in found[:LIST_LIMIT]]
    if len(found) > LIST_LIMIT:
        lines.append(f"and {len(found) - LIST_LIMIT} more file(s)")
    return lines


class BackupError(Exception):
    """The library could not be backed up, so nothing may be deleted."""


def backup_library(destination: Path | None = None) -> Path | None:
    """Export every entry to a .tuckbox pack before anything is deleted.

    Returns the path written, or None when there was nothing to save.
    Raises BackupError when there is something and it could not be saved:
    "nothing to save" and "failed to save" must never look alike.
    """
    if not config.DB_PATH.is_file():
        return None

    from .db import Database
    from .packs import export_pack

    target = destination or backup_destination()
    try:
        db = Database(config.DB_PATH)
        try:
            entries = db.all_entries()   # imported packs included
            if not entries:
                return None
            export_pack(db, target, entries=entries, name="tuckbox-backup")
        finally:
            db.close()
    except Exception as exc:  # noqa: BLE001 - whatever it was, stop
        try:
            target.unlink(missing_ok=True)      # half a backup is none
        except OSError:
            pass
        raise BackupError(
            f"Your library could not be backed up ({exc}), so nothing was "
            f"removed. Free some space and try again, or keep the library."
        ) from exc
    return target


def stop_running_instance(timeout: float = 10.0) -> bool:
    """Ask a resident tuckbox to exit, so files aren't deleted underneath it."""
    try:
        subprocess.run(
            launcher_argv("quit"),
            capture_output=True, timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return True


def remove_shortcuts() -> list[str]:
    """Unbind both shortcuts. They live in the desktop's settings, so deleting
    the app would leave them behind.
    """
    from . import shortcuts

    notes: list[str] = []
    for action, about in shortcuts.ACTIONS.items():
        try:
            had = shortcuts.current_binding(action)
        except Exception:                      # no gsettings, no GNOME
            had = ""
        try:
            shortcuts.unbind(action)
        except Exception as exc:               # noqa: BLE001
            notes.append(f"could not remove the {about['label']} "
                         f"shortcut - {exc}")
            continue
        if had:
            notes.append(f"removed the {about['label']} shortcut ({had})")
    if not notes:
        notes.append("no keyboard shortcuts were bound")
    return notes


def uninstall(
    keep_library: bool = False,
    backup: bool = True,
    remove_package: bool = True,
    self_running: bool = False,
    made_backup: Path | None = None,
    progress=None,
) -> UninstallReport:
    """Remove Tuckbox from this machine.

    Removes everything, including the library, after writing a backup unless
    `backup` is off. Set `self_running` when called from inside the app:
    stopping the running copy or its service would kill the uninstall half
    way.

    `progress(number, total, title, done)` is called as each step starts,
    with done=None, and again when it ends, with what it did.
    """
    from . import notify

    notes: list[str] = []
    removed: list[Path] = []
    package_left = False
    current = {"number": 0, "title": "", "from": 0}

    def tell(done) -> None:
        if progress is not None:
            progress(current["number"], UNINSTALL_STEPS, current["title"],
                     done)

    def finish_step() -> None:
        if current["number"]:
            tell(notes[current["from"]:])

    def step(title: str) -> None:
        finish_step()
        current.update(number=current["number"] + 1, title=title)
        current["from"] = len(notes)
        tell(None)

    notify.send("Tuckbox uninstall started", "Removing files and settings…")

    # First, before anything is touched: if this raises, nothing has been
    # removed. A caller that already made one passes it in.
    step("Backing up your library")
    backup_path = made_backup
    if backup_path is None and backup and not keep_library:
        try:
            backup_path = backup_library()
        except BackupError:
            notify.send("Tuckbox uninstall stopped",
                        "The backup failed, so nothing was removed.",
                        urgent=True)
            raise
    if backup_path is not None:
        notes.append(f"saved a backup of your library to {backup_path}")
    elif keep_library:
        notes.append("not needed, your library is being kept")
    else:
        notes.append("no backup made" if not backup
                     else "nothing in the library to back up")

    step("Stopping the running app")
    if self_running:
        notes.append("this window is the running copy, so it closes itself "
                     "at the end")
    elif stop_running_instance():
        notes.append("stopped the background process")
    else:
        notes.append("nothing was running")

    targets = removable_paths(keep_library)
    step("Turning off start at login")
    notes.extend(disable_autostart(stop_service=not self_running))

    step("Removing keyboard shortcuts")
    notes.extend(remove_shortcuts())

    step("Removing menu entries and icons")
    gone_paths = [f / DESKTOP_FILE.name for f in menu_locations()]
    on_desktop = desktop_shortcut_path()
    if on_desktop is not None:
        gone_paths.append(on_desktop)
    gone_paths.append(ICON_FILE)
    gone_paths.append(Path.home() / ".local" / "share" / "icons" /
                      "hicolor" / "scalable" / "apps" / ICON_FILE.name)
    for path in gone_paths:
        if path.is_file():
            path.unlink()
            removed.append(path)
            notes.append(f"removed {path}")
    refresh_desktop_caches()

    step("Keeping your library" if keep_library
         else "Deleting your library, settings and cache")
    if keep_library:
        notes.append(f"kept your library at {config.DB_PATH}")
    else:
        for directory in (config.DATA_DIR, config.CONFIG_DIR, config.CACHE_DIR):
            if directory.is_dir():
                notes.extend(_files_in(directory))
                shutil.rmtree(directory, ignore_errors=True)
                if directory.exists():
                    notes.append(f"could not delete all of {directory} - "
                                 f"close Tuckbox and delete it by hand")
                else:
                    removed.append(directory)
                    notes.append(f"deleted {directory}")

    for path in targets:
        if not path.exists() and path not in removed:
            removed.append(path)

    step("Removing the program")
    if not remove_package:
        notes.append("left installed, as asked")
    else:
        if installed_via_pip():
            ok, message = remove_package_now()
            notes.append(message)
            if not ok:
                package_left = True
        else:
            root = Path(__file__).resolve().parent.parent
            notes.append(
                "Tuckbox is running from a source checkout, so there is no "
                f"package to uninstall. Delete {root} when you're done."
            )

    finish_step()
    body = f"Removed {len(removed)} item(s)."
    if backup_path is not None:
        body += f" Your library was backed up to {backup_path.name}."
    notify.send("Tuckbox uninstall finished", body)

    return UninstallReport(removed=removed, backup=backup_path, notes=notes,
                           package_left=package_left)


def _pip_uninstall_attempts() -> list[list[str]]:
    """Ways to remove the package, in order. Some distributions block pip from
    uninstalling without an extra flag.
    """
    base = [sys.executable, "-m", "pip", "uninstall", "-y", "tuckbox"]
    attempts = [base, base + ["--break-system-packages"]]
    if shutil.which("pipx"):
        by_pipx = ["pipx", "uninstall", "tuckbox"]
        # pip alone would leave pipx's folder and command link behind.
        if _inside_pipx():
            attempts.insert(0, by_pipx)
        else:
            attempts.append(by_pipx)
    return attempts


def _inside_pipx() -> bool:
    return Path(sys.prefix).parts[-3:] == ("pipx", "venvs", "tuckbox")


# Written by the .deb, .rpm and PKGBUILD builds, so we can tell the user which
# package manager command to use.
SYSTEM_MARKER = Path("/usr/share/tuckbox/install-method")

_SYSTEM_REMOVE = {
    "deb": "sudo apt remove tuckbox",
    "rpm": "sudo dnf remove tuckbox",
    "arch": "sudo pacman -R tuckbox",
}


def system_package() -> str | None:
    """Which distribution package installed this, if one did."""
    try:
        method = SYSTEM_MARKER.read_text().strip().lower()
    except OSError:
        return None
    return method if method in _SYSTEM_REMOVE else None


def system_remove_command() -> str | None:
    kind = system_package()
    return _SYSTEM_REMOVE.get(kind) if kind else None


def remove_package_now() -> tuple[bool, str]:
    """Uninstall the package while running. This is safe on Linux and lets the
    result be reported.
    """
    command_for_user = system_remove_command()
    if command_for_user:
        return (False,
                "Tuckbox was installed by your distribution's package "
                f"manager, so remove it with:  {command_for_user}")

    tried: list[str] = []
    for command in _pip_uninstall_attempts():
        try:
            res = subprocess.run(command, capture_output=True, text=True,
                                 timeout=120)
        except (OSError, subprocess.SubprocessError) as exc:
            tried.append(f"{command[0]}: {exc}")
            continue
        if res.returncode == 0:
            return True, "removed the tuckbox package"
        detail = (res.stderr or res.stdout or "").strip().splitlines()
        tried.append(detail[-1] if detail else f"exit {res.returncode}")

    note = tried[-1] if tried else "no pip found"
    return False, ("could not remove the package automatically "
                   f"({note}). Run this yourself:  "
                   "pip uninstall tuckbox  "
                   "(add --break-system-packages if pip refuses)")


def schedule_package_removal() -> str:
    """Remove the package, reporting what actually happened."""
    _ok, message = remove_package_now()
    return message
