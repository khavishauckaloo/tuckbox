"""Shared setup: a throwaway library, and nothing touching the machine."""

from __future__ import annotations

import atexit
import itertools
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _leave_this_machine_alone() -> None:
    """Point home and settings at a temporary folder and hide the desktop
    session. Every test module imports this file before tuckbox, because
    tuckbox works out its folders as soon as it is imported.
    """
    home = tempfile.mkdtemp(prefix="tuckbox-tests-")
    atexit.register(shutil.rmtree, home, ignore_errors=True)
    os.environ["HOME"] = home
    for name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME",
                 "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE", "DESKTOP_SESSION",
                 "WAYLAND_DISPLAY", "SWAYSOCK",
                 "HYPRLAND_INSTANCE_SIGNATURE"):
        os.environ.pop(name, None)
    os.environ["GDK_BACKEND"] = "x11"       # the virtual screen, if any


_leave_this_machine_alone()

from tuckbox import config  # noqa: E402

try:
    import gi

    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    from gi.repository import Gdk, Gio, GLib, Gtk

    HAVE_DISPLAY = Gtk.init_check() and Gdk.Display.get_default() is not None
except (ImportError, ValueError):
    Gio = GLib = Gtk = Gdk = None
    HAVE_DISPLAY = False

_app_numbers = itertools.count()


class Sandbox(unittest.TestCase):
    """Every path Tuckbox writes to points into a temporary folder."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.patch(config, "DATA_DIR", self.tmp / "data")
        self.patch(config, "CONFIG_DIR", self.tmp / "config")
        self.patch(config, "CACHE_DIR", self.tmp / "cache")
        self.patch(config, "DB_PATH", self.tmp / "data" / "snips.db")
        self.patch(config, "SETTINGS_PATH",
                   self.tmp / "config" / "settings.json")
        self.patch(Path, "home", mock.Mock(return_value=self.tmp))
        self.patch_env("HOME", str(self.tmp))

    def patch(self, target, name, value=None, **kwargs):
        args = (target, name) if value is None else (target, name, value)
        patcher = mock.patch.object(*args, **kwargs)
        started = patcher.start()
        self.addCleanup(patcher.stop)
        return started

    def patch_env(self, name, value):
        patcher = mock.patch.dict("os.environ", {name: value})
        patcher.start()
        self.addCleanup(patcher.stop)


def spin(times: int = 30) -> None:
    """Let GTK run whatever it has queued."""
    context = GLib.MainContext.default()
    for _ in range(times):
        if not context.iteration(False):
            break


@unittest.skipUnless(HAVE_DISPLAY, "needs GTK 4 and a display")
class GuiSandbox(Sandbox):
    """A real application and real widgets, with the outside world faked."""

    def setUp(self):
        super().setUp()
        from tuckbox import clipboard, integration, notify, runner, shortcuts
        from tuckbox.app import TuckboxApp

        self.copied = self.patch(clipboard, "copy_text")
        self.copied_image = self.patch(clipboard, "copy_image")
        self.copied_file = self.patch(clipboard, "copy_image_as_file")
        self.pasted = self.patch(clipboard, "send_paste")
        self.patch(clipboard, "paste_problem", return_value=None)
        self.ran = self.patch(runner, "run", return_value=True)
        self.notified = self.patch(notify, "send")
        for name in ("ensure_desktop_entry", "stop_running_instance"):
            self.patch(integration, name)
        self.patch(integration, "enable_autostart", return_value=["on"])
        self.patch(integration, "disable_autostart", return_value=["off"])
        self.patch(shortcuts, "apply", return_value=(True, "bound"))
        self.patch(shortcuts, "unbind", return_value=(True, "removed"))
        self.patch(shortcuts, "current_binding", return_value="")
        self.patch(shortcuts, "portal_available", return_value=False)
        # Kept for the one test that exercises the real thing.
        self.look_for_updates = TuckboxApp._look_for_updates
        self.patch(TuckboxApp, "_look_for_updates")

        self.app = TuckboxApp()
        # One name per test, and never the one a running Tuckbox owns.
        self.app.set_application_id(
            f"io.tuckbox.Test{next(_app_numbers)}")
        self.app.set_flags(Gio.ApplicationFlags.NON_UNIQUE
                           | Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.app.register(None)
        self.addCleanup(self._close)
        self.db = self.app.db

    def _close(self):
        # Search boxes report a change a moment late. Let that happen
        # while the library is still open.
        time.sleep(0.2)
        spin()
        for window in (self.app._picker, self.app._manager):
            if window is not None:
                window.destroy()
        self.app._stop_tray()
        spin()
        self.db.close()

    def add(self, key, body="text", **fields):
        from tuckbox.db import Entry

        entry = Entry(key=key, body=body, **fields)
        self.db.save(entry)
        return self.db.get_by_key(key)
