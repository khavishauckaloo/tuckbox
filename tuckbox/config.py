"""Paths and user settings."""

from __future__ import annotations

import json
import os
from pathlib import Path

APP_ID = "io.tuckbox.Tuckbox"


def _xdg(var: str, default: str) -> Path:
    return Path(os.environ.get(var) or Path.home() / default)


def _folders() -> tuple[Path, Path, Path]:
    """Where the library, settings and cache are kept: the XDG folders."""
    return (_xdg("XDG_DATA_HOME", ".local/share") / "tuckbox",
            _xdg("XDG_CONFIG_HOME", ".config") / "tuckbox",
            _xdg("XDG_CACHE_HOME", ".cache") / "tuckbox")


DATA_DIR, CONFIG_DIR, CACHE_DIR = _folders()

DB_PATH = DATA_DIR / "snips.db"
SETTINGS_PATH = CONFIG_DIR / "settings.json"

DEFAULTS = {
    # Auto-paste after copying. Off by default: it needs wtype (wlroots
    # compositors) or ydotool (GNOME/KDE, plus /dev/uinput access).
    "auto_paste": False,
    # Delay in ms between hiding the picker and sending the paste keystroke,
    # so focus has returned to the previous window first.
    "paste_delay_ms": 80,
    # Send Ctrl+Shift+V instead of Ctrl+V. Terminals need this.
    "paste_terminal_style": False,
    # Max rows shown in the picker.
    # Where a search looks. The key alone by default: all three
    # makes every query match more than the person meant.
    "search_fields": ["key"],
    "max_results": 40,
    # Close the picker as soon as something is copied.
    "close_on_select": True,
    # "paste": the next part arrives as you paste the one before it.
    # "shortcut": pressing the picker key hands over the next part.
    # One or the other: with both, a paste and a key press would each
    # advance, and a part would be skipped.
    "queue_advance": "paste",
    # When the last update check ran, so start-up does not ask GitHub
    # again every time a window opens.
    "update_checked_at": 0,
    # Show a tray icon while the resident process is running, so it is
    # visible that tuckbox is alive. Needs a tray host on the session.
    "show_tray": True,
    # Closing a window hides it to the tray instead of quitting.
    "close_to_tray": True,
    # No global shortcut by default, because no combination is free on every
    # desktop.
    "shortcut": "",
    # The library window can have a key of its own. Empty by default,
    # like the picker's: no combination is free on every desktop.
    "shortcut_library": "",
    # What `tuckbox ?key` does in a terminal: "insert" puts the command
    # on the next prompt and waits, "run" executes it straight away.
    "terminal_action": "insert",
    # Extra entry types the user has created.
    "custom_kinds": [],
    # Per-type text icons the user has chosen, keyed by type.
    "kind_icons": {},
    # Per-type uploaded image icons: type -> file name inside type-icons/.
    "kind_icon_files": {},
    # How the library list is ordered: key, created, created_asc, uses, used.
    "sort_order": "key",
    # Show the created date in lists.
    "show_dates": True,
}


def ensure_dirs() -> None:
    for d in (DATA_DIR, CONFIG_DIR, CACHE_DIR):
        d.mkdir(parents=True, exist_ok=True)


# Set when the settings file exists but cannot be read, so the window can say
# so.
LOAD_PROBLEM: str | None = None


def load_settings() -> dict:
    global LOAD_PROBLEM
    LOAD_PROBLEM = None
    settings = dict(DEFAULTS)
    if not SETTINGS_PATH.exists():
        return settings
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as fh:
            settings.update(json.load(fh))
    except ValueError as exc:
        LOAD_PROBLEM = (f"{SETTINGS_PATH} is not readable as settings "
                        f"({exc}); defaults are in use")
    except OSError as exc:
        LOAD_PROBLEM = (f"{SETTINGS_PATH} could not be opened ({exc}); "
                        f"defaults are in use")
    return settings


def save_settings(settings: dict) -> None:
    ensure_dirs()
    clean = {k: v for k, v in settings.items() if k in DEFAULTS}
    tmp = SETTINGS_PATH.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(clean, fh, indent=2)
    tmp.replace(SETTINGS_PATH)
