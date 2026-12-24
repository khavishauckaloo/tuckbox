"""The resident GTK application.

One process serves both windows and the tray. Running `tuckbox` again tells
that process to show itself, so later presses are quick.
"""

from __future__ import annotations

from pathlib import Path


import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

from . import config, kinds  # noqa: E402
from .db import Database  # noqa: E402


def _load_css_text(provider: Gtk.CssProvider, text: str) -> bool:
    data = text.encode("utf-8")
    for attempt in (
        lambda: provider.load_from_string(text),
        lambda: provider.load_from_data(data, -1),
        lambda: provider.load_from_data(data),
    ):
        try:
            attempt()
            return True
        except (AttributeError, TypeError, GLib.Error):
            continue
    return False


# How long to leave between start-up update checks. Long enough that
# opening the library a dozen times in a day asks GitHub once.
UPDATE_CHECK_SECONDS = 6 * 60 * 60

class TuckboxApp(Gtk.Application):
    def __init__(self, db_path: str | None = None):
        super().__init__(
            application_id=config.APP_ID,
            flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE,
        )
        self._db_path = db_path
        self.db: Database | None = None
        self.settings: dict = {}
        self._picker = None
        # Outlives any one picker window, which is thrown away and
        # rebuilt on every summon.
        from .queue import Queue
        self.queue = Queue()
        self._served = None
        self._manager = None
        self._held = False
        self._tray = None
        self._portal = None
        self._kind_provider = None

    # ------------------------------------------------------------- startup

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)

        self.settings = config.load_settings()
        self.db = Database(self._db_path)

        self._apply_theme()
        self._load_styles()
        self.refresh_kind_styles()

        if config.LOAD_PROBLEM:
            # Falling back to defaults in silence looks like a fresh
            # install, and people hunt for settings they still have.
            from . import notify

            notify.send("Tuckbox settings could not be read",
                        config.LOAD_PROBLEM)

        self._look_for_updates()

        # Wheels have no post-install hook, so the launcher is created the
        # first time the app runs. Cheap, idempotent, and never fatal.
        try:
            from . import integration

            integration.ensure_desktop_entry()
        except Exception:  # noqa: BLE001 - a menu entry is never worth a crash
            pass

    def do_shutdown(self) -> None:
        self._stop_tray()
        if self.db is not None:
            self.db.close()
        Gtk.Application.do_shutdown(self)

    # --------------------------------------------------------------- theme

    # Above GTK_STYLE_PROVIDER_PRIORITY_USER (800). A user stylesheet at
    # ~/.config/gtk-4.0/gtk.css loads at 800 and would otherwise repaint our
    # focus rings and selections in the distribution's accent colour -
    # Ubuntu's Yaru is orange.
    CSS_PRIORITY = Gtk.STYLE_PROVIDER_PRIORITY_USER + 10

    @staticmethod
    def _apply_theme() -> None:
        """Tuckbox looks the same everywhere, whatever the desktop uses."""
        gtk_settings = Gtk.Settings.get_default()
        if gtk_settings is None:
            return
        gtk_settings.set_property("gtk-application-prefer-dark-theme", True)
        # Stock Adwaita is the predictable base our stylesheet is written
        # against; a distribution theme would bring its own accent along.
        try:
            gtk_settings.set_property("gtk-theme-name", "Adwaita")
        except (TypeError, ValueError):
            pass

    def _load_styles(self) -> None:
        display = Gdk.Display.get_default()
        if display is None:
            return
        try:
            text = Path(__file__).with_name("style.css").read_text("utf-8")
        except OSError:
            return
        provider = Gtk.CssProvider()
        if _load_css_text(provider, text):
            Gtk.StyleContext.add_provider_for_display(
                display, provider, self.CSS_PRIORITY
            )

    def refresh_pickers(self) -> None:
        """Drop cached icon textures so a changed icon shows immediately."""
        try:
            from . import ui_icons

            ui_icons.forget()
        except Exception:  # noqa: BLE001 - never let a repaint break a save
            pass
        self.library_changed()

    def library_changed(self) -> None:
        """Entries or types changed: make every open window agree.

        Called after any edit in the library, so the picker never shows a
        snippet that was renamed or deleted a moment ago.
        """
        if self._picker is not None and self._picker.get_visible():
            self._picker.reload_in_place()

    def show_entry_in_library(self, key: str) -> None:
        """Open the library focused on one entry, from the picker."""
        window = self.manager()
        window.reload()
        window.present()
        window.reveal_entry(key)

    def refresh_kind_styles(self) -> None:
        """Re-emit the per-type chip colours, including any new custom type."""
        display = Gdk.Display.get_default()
        if display is None or self.db is None:
            return
        known = kinds.all_kinds(self.settings, list(self.db.kind_counts()))
        provider = Gtk.CssProvider()
        if not _load_css_text(provider, kinds.css_for_kinds(known)):
            return
        if self._kind_provider is not None:
            Gtk.StyleContext.remove_provider_for_display(
                display, self._kind_provider
            )
        Gtk.StyleContext.add_provider_for_display(
            display, provider, self.CSS_PRIORITY + 1
        )
        self._kind_provider = provider

    # -------------------------------------------------------------- windows

    def _look_for_updates(self) -> None:
        """Check for a new version at start-up. Runs on a thread so a slow
        network does not delay the window, and is throttled.
        """
        import threading
        import time

        from . import __version__, updates

        last = float(self.settings.get("update_checked_at") or 0)
        if time.time() - last < UPDATE_CHECK_SECONDS:
            return

        def work() -> None:
            found, problem = updates.check(__version__)
            if problem:
                return  # offline is not worth interrupting anyone over
            self.settings["update_checked_at"] = int(time.time())
            try:
                config.save_settings(self.settings)
            except OSError:
                pass  # the check still ran; only the throttle is lost
            if not found:
                return
            from . import notify

            newest = found[0]
            notify.send(
                f"Tuckbox {newest.version} is available",
                f"You have {__version__}. Open Preferences → Updates "
                f"to install it.",
            )

        threading.Thread(target=work, daemon=True).start()

    def _stay_resident(self) -> None:
        if not self._held:
            self.hold()
            self._held = True
        self._start_tray()
        self._start_portal_shortcut()

    def served_clipboard(self):
        """The clipboard held by this process, made on first use.

        Built lazily because it needs a display, and the daemon starts
        before anything has been shown.
        """
        if self._served is None:
            try:
                from .served import ServedClipboard

                served = ServedClipboard()
            except Exception:  # noqa: BLE001 - no display, no auto-advance
                return None
            if not served.available:
                return None
            self._served = served
        return self._served

    def hand_over_next_part(self) -> bool:
        """Serve the queue's next part. False when there is none left."""
        taken = self.queue.take_next()
        if taken is None:
            self.stop_serving()
            return False
        part, pending = taken
        from . import clipboard, notify

        # Serve it ourselves while auto-advance is running, so the next
        # paste is still noticed. Otherwise an ordinary copy, which is
        # what the shortcut-driven path wants.
        served = self._served if self.is_serving() else None
        if served is None or not served.serve(part):
            try:
                clipboard.copy_text(part)
            except clipboard.ClipboardError as exc:
                notify.send("Tuckbox could not copy", str(exc))
                return False

        if pending.done:
            notify.send("Tuckbox",
                        f"{pending.key}: {pending.position} copied — "
                        f"that was the last part")
            # Hand the final part to the ordinary clipboard tool so it
            # outlives this process, the way any other copy would.
            try:
                clipboard.copy_text(part)
            except clipboard.ClipboardError:
                pass
            self.stop_serving()
        else:
            notify.send(
                "Tuckbox",
                f"{pending.key}: {pending.position} copied — "
                f"paste it and the next part follows",
            )
        return True

    def start_serving(self, first_part: str, pending) -> bool:
        """Begin auto-advancing an entry that is handed over in parts."""
        served = self.served_clipboard()
        if served is None:
            return False
        served.on_paste = self._on_part_pasted
        served.on_lost = self._on_clipboard_lost
        return served.serve(first_part)

    def queue_needs_shortcut(self) -> bool:
        """Should the shortcut hand over the next part? Yes if the user chose
        that, or if a paste cannot be detected (Wayland).
        """
        if self.settings.get("queue_advance", "paste") == "shortcut":
            return True
        served = self.served_clipboard()
        return served is None or not served.available

    def is_serving(self) -> bool:
        """Is the clipboard currently held here for a queued entry?"""
        return self._served is not None and self._served.holding

    def stop_serving(self) -> None:
        if self._served is not None:
            self._served.release()
        self.queue.clear()

    def _on_part_pasted(self) -> None:
        self.hand_over_next_part()

    def _on_clipboard_lost(self) -> None:
        """Something else copied, so the rest of the entry is moot."""
        self.queue.clear()

    def picker(self):
        """Return a new picker window.

        Wayland will not raise a window that was mapped and then hidden;
        GNOME shows "Tuckbox is ready" instead. A newly mapped window does
        get focus, so each summon builds a new one.
        """
        from .ui_picker import PickerWindow

        old, self._picker = self._picker, None
        if old is not None:
            old.destroy()
        self._picker = PickerWindow(self, self.db, self.settings)
        return self._picker

    def manager(self):
        if self._manager is None:
            from .ui_manager import ManagerWindow

            self._manager = ManagerWindow(self, self.db, self.settings)
            self._manager.connect("close-request", self._on_manager_close)
        return self._manager

    def _on_manager_close(self, window) -> bool:
        """Close means hide, unless the user asked for it to mean quit."""
        if self.settings.get("close_to_tray", True):
            window.set_visible(False)
            return True  # handled: do not destroy
        self.quit_everything()
        return True

    def show_picker(self) -> None:
        """What the shortcut does. While an entry is being handed over in
        parts, it gives the next part without opening a window. The queue
        expires after a few minutes, and any other copy cancels it.
        """
        self._stay_resident()
        if self.queue_needs_shortcut():
            pending = self.queue.peek()
            if pending is not None and self.hand_over_next_part():
                return
        self.picker().open()

    def show_manager(self) -> None:
        self._stay_resident()
        window = self.manager()
        window.reload()
        window.present()

    # ----------------------------------------------------------------- tray

    def _start_tray(self) -> None:
        if self._tray is not None or not self.settings.get("show_tray", True):
            return
        from .tray import TrayIcon

        tray = TrayIcon(
            on_activate=self.show_picker,
            on_manage=self.show_manager,
            on_quit=self.quit_everything,
        )
        if tray.start():
            self._tray = tray

    def _stop_tray(self) -> None:
        if self._tray is not None:
            self._tray.stop()
            self._tray = None

    def apply_tray_setting(self) -> None:
        if self.settings.get("show_tray", True):
            if self._held:
                self._start_tray()
        else:
            self._stop_tray()

    def tray_status(self) -> str:
        from .tray import host_hint

        if not self.settings.get("show_tray", True):
            return "Tray icon turned off."
        if self._tray is None:
            return "Tray icon starts with the background process. " + host_hint()
        if self._tray.registered:
            return "Tray icon is showing."
        return f"Tray icon not shown — {self._tray.last_error or host_hint()}"

    # ------------------------------------------------------------- shortcut

    def _wanted_shortcuts(self) -> dict[str, str]:
        from . import shortcuts

        return {action: (self.settings.get(
                    shortcuts.action_setting(action)) or "").strip()
                for action in shortcuts.ACTIONS}

    def _start_portal_shortcut(self) -> None:
        """Bind the hotkeys through the desktop portal, where there is one."""
        if self._portal is not None:
            return
        from . import shortcuts

        if not shortcuts.portal_available():
            return
        portal = shortcuts.PortalShortcuts(self._on_portal_shortcut)
        if not portal.start():
            return
        self._portal = portal
        portal.set_shortcuts(self._portal_shortcuts())

    def _portal_shortcuts(self) -> dict[str, str]:
        """Those the portal should handle: not ones the desktop already has.

        GNOME may hold a key in its own settings and offer the portal as
        well. Bound twice, one press would open two things, or take two
        parts of an entry at once.
        """
        from . import shortcuts

        return {action: accel
                for action, accel in self._wanted_shortcuts().items()
                if not shortcuts.current_binding(action)}

    def _on_portal_shortcut(self, action: str) -> None:
        if action == "manage":
            self.show_manager()
        else:
            self.show_picker()

    def rebind_shortcut(self) -> None:
        """Apply a changed shortcut to the running app."""
        if self._portal is not None:
            self._portal.set_shortcuts(self._portal_shortcuts())

    # ------------------------------------------------------------ lifecycle

    def quit_everything(self) -> None:
        self._stop_tray()
        if self._held:
            self.release()
            self._held = False
        self.quit()

    # ------------------------------------------------------------ dispatch

    def do_activate(self) -> None:
        self.show_manager()

    def do_command_line(self, command_line) -> int:
        argv = list(command_line.get_arguments())[1:]
        command = argv[0] if argv else "open"

        if command == "daemon":
            self._stay_resident()
            return 0
        if command == "pick":
            self.show_picker()
            return 0
        if command == "quit":
            self.quit_everything()
            return 0

        # Bare `tuckbox`, or `tuckbox manage`: the library window.
        self.show_manager()
        return 0
