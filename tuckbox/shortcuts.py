"""Setting the global shortcut.

Wayland apps cannot grab keys, so there are three routes:

1. GlobalShortcuts portal (GNOME 48+, KDE Plasma 6): the desktop asks you to
  confirm.
2. GNOME gsettings: adds a custom keybinding.
3. Compositor config (Hyprland, Sway, Niri, River): adds a line to the file.

Shortcuts are stored in GTK notation, such as "<Alt>F1".
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path

from . import integration

PORTAL_BUS = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"
PORTAL_IFACE = "org.freedesktop.portal.GlobalShortcuts"
REQUEST_IFACE = "org.freedesktop.portal.Request"

PORTAL_SESSION_IFACE = "org.freedesktop.portal.Session"
# Nothing is bound until the user chooses a shortcut.
DEFAULT_ACCEL = ""

GNOME_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
GNOME_CUSTOM = (
    "org.gnome.settings-daemon.plugins.media-keys.custom-keybinding"
)
GNOME_PATH = (
    "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/tuckbox/"
)

# Two things can be put on a key: the picker and the library window.
# Each gets its own keybinding slot so binding one never disturbs the
# other, and its own settings key.
ACTIONS = {
    "pick": {
        "path": GNOME_PATH,
        "name": "Tuckbox picker",
        "setting": "shortcut",
        "label": "picker",
        "portal_id": "open-picker",
        "marker": "tuckbox picker",
    },
    "manage": {
        "path": ("/org/gnome/settings-daemon/plugins/media-keys/"
                 "custom-keybindings/tuckbox-library/"),
        "name": "Tuckbox library",
        "setting": "shortcut_library",
        "label": "library window",
        "portal_id": "open-library",
        "marker": "tuckbox library",
    },
}


def action_path(action: str) -> str:
    return ACTIONS.get(action, ACTIONS["pick"])["path"]


def action_setting(action: str) -> str:
    return ACTIONS.get(action, ACTIONS["pick"])["setting"]


def _command_action(command: str) -> str | None:
    """Which Tuckbox action a keybinding's command runs, if any.

    Only commands that start Tuckbox itself count. Looking for the word
    anywhere would claim, and later delete, a shortcut that merely runs
    a script out of a folder called tuckbox-notes.
    """
    try:
        words = shlex.split(command or "")
    except ValueError:
        return None
    if not words:
        return None
    name = os.path.basename(words[0]).lower()
    if name in ("sh", "bash") and words[1:2] == ["-c"] and len(words) > 2:
        return _command_action(words[2])
    if name == "tuckbox":
        rest = words[1:]
    elif name.startswith("python") and len(words) > 1:
        if words[1] == "-m" and words[2:3] and words[2] in ("tuckbox",
                                                            "tuckbox.cli"):
            rest = words[3:]
        elif os.path.basename(words[1]).lower() == "tuckbox":
            rest = words[2:]
        else:
            return None
    else:
        return None

    verb = rest[0].lower() if rest else "manage"
    if verb in ("pick", "picker"):
        return "pick"
    if verb in ("manage", "library", "open"):
        return "manage"
    return None

_MOD_ORDER = ["Control", "Alt", "Shift", "Super"]
_GTK_MOD = re.compile(r"<([A-Za-z]+)>")
_FUNCTION_KEY = re.compile(r"^F([1-9]|1[0-9]|2[0-4])$")

# Keys that are safe to bind on their own, because they are not part of
# ordinary typing.
# Multi-letter key names GTK actually produces.
_KEY_WORDS = {
    "space", "tab", "return", "enter", "escape", "backspace", "delete",
    "home", "end", "page_up", "page_down", "up", "down", "left", "right",
    "insert", "menu", "print", "pause", "comma", "period", "slash",
    "semicolon", "apostrophe", "bracketleft", "bracketright", "backslash",
    "grave", "minus", "equal", "plus", "asterisk",
}

_STANDALONE = {
    "Print", "Pause", "Menu", "Scroll_Lock", "Insert",
    "XF86Tools", "XF86Launch1", "XF86HomePage", "XF86Search",
}


# ------------------------------------------------------------ accelerators


def parse_accel(accel: str) -> tuple[list[str], str] | None:
    """Split a GTK accelerator into (modifiers, key), or None if unusable."""
    if not accel:
        return None
    mods = [m.capitalize() for m in _GTK_MOD.findall(accel)]
    key = _GTK_MOD.sub("", accel).strip()
    if not key:
        return None

    normalised = []
    for mod in mods:
        if mod in ("Primary", "Ctrl", "Control"):
            normalised.append("Control")
        elif mod in ("Alt", "Mod1"):
            normalised.append("Alt")
        elif mod == "Shift":
            normalised.append("Shift")
        elif mod in ("Super", "Meta", "Mod4"):
            normalised.append("Super")
    ordered = [m for m in _MOD_ORDER if m in normalised]

    # Without a modifier the shortcut would fire while the user is simply
    # typing, so only keys that are not part of typing may stand alone.
    # Shift on its own is typing too: <Shift>a is a capital A.
    if not set(ordered) - {"Shift"} \
            and not (_FUNCTION_KEY.match(key) or key in _STANDALONE):
        return None
    # A single character with modifiers is fine. Anything longer has to be
    # a key name GTK actually produces, not an arbitrary word.
    if len(key) > 1:
        known = (
            _FUNCTION_KEY.match(key)
            or key in _STANDALONE
            or key.lower() in _KEY_WORDS
        )
        if not known:
            return None
    return ordered, key


def pretty(accel: str) -> str:
    """How the accelerator is shown to the user."""
    parsed = parse_accel(accel)
    if parsed is None:
        return "None set"
    mods, key = parsed
    names = {"Control": "Ctrl", "Alt": "Alt", "Shift": "Shift", "Super": "Super"}
    shown = key.upper() if len(key) == 1 else key.replace("_", " ").title()
    return " + ".join([names[m] for m in mods] + [shown])


def to_portal(accel: str) -> str:
    """Portal trigger syntax, e.g. CTRL+SHIFT+a."""
    parsed = parse_accel(accel)
    if parsed is None:
        return ""
    mods, key = parsed
    names = {"Control": "CTRL", "Alt": "ALT", "Shift": "SHIFT", "Super": "LOGO"}
    return "+".join([names[m] for m in mods] + [key])


def to_hyprland(accel: str) -> str:
    parsed = parse_accel(accel)
    if parsed is None:
        return ""
    mods, key = parsed
    names = {"Control": "CTRL", "Alt": "ALT", "Shift": "SHIFT", "Super": "SUPER"}
    return f"{' '.join(names[m] for m in mods) or 'NONE'}, {key}"


def to_sway(accel: str) -> str:
    parsed = parse_accel(accel)
    if parsed is None:
        return ""
    mods, key = parsed
    names = {"Control": "Ctrl", "Alt": "Alt", "Shift": "Shift", "Super": "Mod4"}
    return "+".join([names[m] for m in mods] + [key])


def compositor_line(accel: str, action: str = "pick") -> str | None:
    """The exact config line for a wlroots compositor, if that's what's running."""
    name = integration.compositor()
    # Quoted, so an install path with a space stays one word.
    command = integration.launcher_command(action)
    if name == "hyprland":
        return f"bind = {to_hyprland(accel)}, exec, {command}"
    if name == "sway":
        return f"bindsym {to_sway(accel)} exec {command}"
    if name == "niri":
        parsed = parse_accel(accel)
        if parsed is None:
            return None
        mods, key = parsed
        combo = "+".join(mods + [key])
        args = " ".join(json.dumps(word)
                        for word in integration.launcher_argv(action))
        return f"    {combo} {{ spawn {args}; }}"
    if name == "river":
        parsed = parse_accel(accel)
        if parsed is None:
            return None
        mods, key = parsed
        combo = "+".join(mods) or "None"
        return f"riverctl map normal {combo} {key} spawn {shlex.quote(command)}"
    return None


COMPOSITOR_CONFIGS = {
    "hyprland": "~/.config/hypr/hyprland.conf",
    "sway": "~/.config/sway/config",
    "niri": "~/.config/niri/config.kdl",
    "river": "~/.config/river/init",
}


def compositor_config_path() -> Path | None:
    name = integration.compositor()
    if name is None:
        return None
    return Path(COMPOSITOR_CONFIGS[name]).expanduser()


def _marker(action: str) -> str:
    comment = "//" if integration.compositor() == "niri" else "#"
    return f"{comment} {ACTIONS.get(action, ACTIONS['pick'])['marker']}"


def _without_ours(text: str, action: str) -> list[str]:
    """The config's lines, minus the one Tuckbox added for `action`.

    Either comment sign is accepted, because earlier versions wrote "#"
    into niri's config, where it is not a comment.
    """
    words = ACTIONS.get(action, ACTIONS["pick"])["marker"]
    return [line for line in text.splitlines()
            if not line.rstrip().endswith((f"# {words}", f"// {words}"))]


def append_to_compositor_config(accel: str, action: str = "pick") -> tuple[bool, str]:
    """Add (or replace) this action's bind line in the compositor's config."""
    line = compositor_line(accel, action)
    path = compositor_config_path()
    if line is None or path is None:
        return False, "No supported compositor config found."
    if not path.is_file():
        return False, f"{path} does not exist."

    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return False, str(exc)

    kept = _without_ours(text, action)
    entry = f"{line}    {_marker(action)}"
    if integration.compositor() == "niri":
        # niri only accepts key bindings inside its binds block.
        opening = next((i for i, existing in enumerate(kept)
                        if re.match(r"^\s*binds\s*\{\s*(//.*)?$", existing)),
                       None)
        if opening is None:
            return False, f"{path} has no 'binds {{' block to add it to."
        kept.insert(opening + 1, entry)
    else:
        kept.append(entry)

    try:
        backup = path.with_suffix(path.suffix + ".tuckbox-bak")
        if not backup.exists():
            backup.write_text(text, encoding="utf-8")
        path.write_text("\n".join(kept) + "\n", encoding="utf-8")
    except OSError as exc:
        return False, str(exc)
    return True, f"Added the bind to {path} (backup at {backup.name})."


def remove_from_compositor_config(action: str = "pick") -> bool:
    """Take this action's line out again. True if there was one."""
    path = compositor_config_path()
    if path is None or not path.is_file():
        return False
    try:
        text = path.read_text(encoding="utf-8")
        kept = _without_ours(text, action)
        if len(kept) == len(text.splitlines()):
            return False
        path.write_text("\n".join(kept) + "\n", encoding="utf-8")
    except OSError:
        return False
    return True


# ------------------------------------------------------------------ GNOME


def is_gnome() -> bool:
    desktop = (os.environ.get("XDG_CURRENT_DESKTOP") or "").lower()
    return "gnome" in desktop


def _gsettings(*args: str) -> tuple[bool, str]:
    if not shutil.which("gsettings"):
        return False, "gsettings is not installed"
    try:
        res = subprocess.run(["gsettings", *args], capture_output=True, timeout=8)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    if res.returncode != 0:
        return False, res.stderr.decode(errors="replace").strip()
    return True, res.stdout.decode(errors="replace").strip()


def gnome_bind(accel: str, action: str = "pick") -> tuple[bool, str]:
    """Write a GNOME custom keybinding for one of Tuckbox's actions."""
    ok, current = _gsettings("get", GNOME_SCHEMA, "custom-keybindings")
    if not ok:
        return False, current

    spec = ACTIONS.get(action, ACTIONS["pick"])
    path = spec["path"]
    paths = re.findall(r"'([^']+)'", current)
    if path not in paths:
        paths.append(path)
    joined = "[" + ", ".join(f"'{p}'" for p in paths) + "]"

    steps = [
        ("set", GNOME_SCHEMA, "custom-keybindings", joined),
        ("set", f"{GNOME_CUSTOM}:{path}", "name", spec["name"]),
        ("set", f"{GNOME_CUSTOM}:{path}", "command",
         integration.launcher_command(action)),
        ("set", f"{GNOME_CUSTOM}:{path}", "binding", accel),
    ]
    for step in steps:
        ok, message = _gsettings(*step)
        if not ok:
            return False, message
    return True, "Bound through GNOME keyboard settings."


def _unquote(value: str) -> str:
    value = value.strip().strip("'\"")
    return "" if value in ("", "@as []", "[]") else value


def gnome_keybindings() -> list[tuple[str, str, str]]:
    """Every GNOME custom keybinding, as (path, command, accelerator)."""
    ok, current = _gsettings("get", GNOME_SCHEMA, "custom-keybindings")
    if not ok:
        return []
    found = []
    for path in re.findall(r"'([^']+)'", current):
        schema = f"{GNOME_CUSTOM}:{path}"
        ok_cmd, command = _gsettings("get", schema, "command")
        ok_bind, binding = _gsettings("get", schema, "binding")
        if not (ok_cmd and ok_bind):
            continue
        found.append((path, _unquote(command), _unquote(binding)))
    return found


def gnome_current(action: str = "pick") -> str:
    """The shortcut GNOME has bound to Tuckbox, or "". Checks every custom
    keybinding, including ones added by hand.
    """
    for _path, command, binding in gnome_keybindings():
        if binding and _command_action(command) == action:
            return binding
    return ""


def current_binding(action: str = "pick") -> str:
    """What is bound right now, asked of the system where we can."""
    if is_gnome():
        return gnome_current(action)
    return ""


def gnome_unbind(action: str = "pick") -> None:
    """Remove every custom keybinding that runs this action, including ones
    added by hand. Other actions are left alone.
    """
    ok, current = _gsettings("get", GNOME_SCHEMA, "custom-keybindings")
    if not ok:
        return
    ours = {action_path(action)}
    for path, command, _binding in gnome_keybindings():
        if _command_action(command) == action:
            ours.add(path)

    paths = [p for p in re.findall(r"'([^']+)'", current) if p not in ours]
    joined = "[" + ", ".join(f"'{p}'" for p in paths) + "]" if paths else "[]"
    _gsettings("set", GNOME_SCHEMA, "custom-keybindings", joined)
    for path in ours:
        _gsettings("reset", f"{GNOME_CUSTOM}:{path}", "binding")


# ----------------------------------------------------------------- portal


def portal_available() -> bool:
    """Does this session offer the GlobalShortcuts portal?"""
    try:
        from gi.repository import Gio, GLib
    except (ImportError, ValueError):
        return False
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        reply = bus.call_sync(
            PORTAL_BUS, PORTAL_PATH, "org.freedesktop.DBus.Properties", "Get",
            GLib.Variant("(ss)", (PORTAL_IFACE, "version")),
            GLib.VariantType("(v)"), Gio.DBusCallFlags.NONE, 2500, None,
        )
        return int(reply.unpack()[0]) >= 1
    except Exception:  # noqa: BLE001 - absent portal raises in several ways
        return False


class PortalShortcuts:
    """The GlobalShortcuts portal, for as long as the app runs.

    A session may bind its shortcuts only once, so changing or removing
    one means closing the session and opening another.
    """

    def __init__(self, on_activated: Callable[[str], None]):
        self.on_activated = on_activated       # given "pick" or "manage"
        self.bus = None
        self.session: str | None = None
        self.last_error: str | None = None
        self._token = 0
        self._generation = 0

    def _next_token(self) -> str:
        self._token += 1
        return f"tuckbox{os.getpid()}_{self._token}"

    def _request_path(self, token: str) -> str:
        unique = self.bus.get_unique_name().lstrip(":").replace(".", "_")
        return f"{PORTAL_PATH}/request/{unique}/{token}"

    def start(self) -> bool:
        from gi.repository import Gio, GLib

        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        except GLib.Error as exc:
            self.last_error = exc.message
            return False

        self.bus.signal_subscribe(
            PORTAL_BUS, PORTAL_IFACE, "Activated", PORTAL_PATH, None,
            Gio.DBusSignalFlags.NONE, self._on_activated_signal,
        )
        return True

    def set_shortcuts(self, wanted: dict[str, str]) -> bool:
        """Bind exactly these, as {action: accelerator}. Empty removes all."""
        from gi.repository import Gio, GLib

        if self.bus is None:
            self.last_error = "no connection to the desktop"
            return False
        self._generation += 1
        generation = self._generation
        self._close_session()
        wanted = {action: accel for action, accel in wanted.items() if accel}
        if not wanted:
            return True

        token = self._next_token()
        # Listen for the answer before asking: a quick desktop replies
        # before a later subscription would be in place.
        self._await_response(
            token, lambda code, results: self._session_created(
                generation, wanted, code, results))
        try:
            self.bus.call_sync(
                PORTAL_BUS, PORTAL_PATH, PORTAL_IFACE, "CreateSession",
                GLib.Variant("(a{sv})", ({
                    "handle_token": GLib.Variant("s", token),
                    "session_handle_token":
                        GLib.Variant("s", f"{token}_session"),
                },)),
                GLib.VariantType("(o)"), Gio.DBusCallFlags.NONE, 5000, None,
            )
        except GLib.Error as exc:
            self.last_error = exc.message
            return False
        return True

    def _close_session(self) -> None:
        from gi.repository import Gio

        session, self.session = self.session, None
        if session is None:
            return
        try:
            self.bus.call_sync(
                PORTAL_BUS, session, PORTAL_SESSION_IFACE, "Close", None,
                None, Gio.DBusCallFlags.NONE, 2000, None,
            )
        except Exception as exc:  # noqa: BLE001 - it may be gone already
            self.last_error = str(exc)

    def _await_response(self, token: str, callback) -> None:
        from gi.repository import Gio

        path = self._request_path(token)
        holder = {}

        def handler(_conn, _sender, _path, _iface, _signal, params):
            code, results = params.unpack()
            if holder.get("id"):
                self.bus.signal_unsubscribe(holder["id"])
            callback(code, results)

        holder["id"] = self.bus.signal_subscribe(
            PORTAL_BUS, REQUEST_IFACE, "Response", path, None,
            Gio.DBusSignalFlags.NONE, handler,
        )

    def _session_created(self, generation: int, wanted: dict, code: int,
                         results: dict) -> None:
        if code != 0:
            self.last_error = "the desktop declined the shortcut session"
            return
        if generation != self._generation:
            return                      # superseded while we waited
        self.session = results.get("session_handle")
        self._bind(wanted)

    def _bind(self, wanted: dict[str, str]) -> None:
        from gi.repository import Gio, GLib

        shortcuts_list = []
        for action, accel in wanted.items():
            spec = ACTIONS[action]
            shortcuts_list.append((spec["portal_id"], {
                "description": GLib.Variant(
                    "s", f"Open the Tuckbox {spec['label']}"),
                "preferred_trigger": GLib.Variant("s", to_portal(accel)),
            }))
        try:
            self.bus.call_sync(
                PORTAL_BUS, PORTAL_PATH, PORTAL_IFACE, "BindShortcuts",
                GLib.Variant(
                    "(oa(sa{sv})sa{sv})",
                    (self.session, shortcuts_list, "",
                     {"handle_token": GLib.Variant("s", self._next_token())}),
                ),
                GLib.VariantType("(o)"), Gio.DBusCallFlags.NONE, 8000, None,
            )
        except Exception as exc:  # noqa: BLE001
            self.last_error = str(exc)

    def _on_activated_signal(self, _conn, _sender, _path, _iface, _sig, params):
        try:
            session, shortcut_id = params.unpack()[:2]
        except Exception:  # noqa: BLE001
            return
        if self.session is not None and session != self.session:
            return
        for action, spec in ACTIONS.items():
            if spec["portal_id"] == shortcut_id:
                self.on_activated(action)


# ------------------------------------------------------------- orchestrator


def describe_environment() -> str:
    if portal_available():
        return ("This desktop supports the global-shortcuts portal, so the "
                "key can be bound from here.")
    if is_gnome():
        return ("GNOME without the shortcuts portal — the key is written "
                "straight into your keyboard settings.")
    name = integration.compositor()
    if name:
        return (f"{name.title()} reads only its own config, so the bind line "
                "is added there.")
    return ("This desktop can't be configured from here — bind the command "
            "yourself in its keyboard settings.")


def apply(accel: str, write_config: bool = True,
          action: str = "pick") -> tuple[bool, str]:
    """Bind `accel` in the best way this system allows."""
    if parse_accel(accel) is None:
        return False, "That shortcut doesn't look valid."

    if is_gnome() and shutil.which("gsettings"):
        ok, message = gnome_bind(accel, action)
        if ok:
            return True, message

    if integration.compositor():
        if write_config:
            ok, message = append_to_compositor_config(accel, action)
            if ok:
                return True, message + "  Reload your compositor to use it."
            line = compositor_line(accel, action)
            return False, f"{message}  Add this line yourself:\n    {line}"
        line = compositor_line(accel, action)
        return False, f"Add this to your compositor config:\n    {line}"

    if portal_available():
        return True, ("The running app asks your desktop for it, so approve "
                      "it if asked. Set from a terminal? Run "
                      "'tuckbox restart'.")

    return False, (
        "Bind this command in your desktop's keyboard settings:\n    "
        + integration.launcher_command(action)
    )


def unbind(action: str = "pick") -> None:
    if is_gnome():
        gnome_unbind(action)
    if integration.compositor():
        remove_from_compositor_config(action)
