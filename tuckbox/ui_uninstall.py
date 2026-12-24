"""The window that shows an uninstall as it happens.

Used both by Preferences and by `tuckbox uninstall` in a terminal.
"""

from __future__ import annotations

import os
import threading

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from . import config  # noqa: E402


def available() -> bool:
    """Whether there is a desktop to show the window on."""
    if not (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")):
        return False
    return Gtk.init_check()


class UninstallWindow(Gtk.Window):
    """A progress bar and a running list of what is being removed.

    `job` is called on a worker thread with a progress function, and
    returns an UninstallReport.
    """

    def __init__(self, job, on_close, **kwargs):
        super().__init__(title="Uninstalling Tuckbox", **kwargs)
        self.set_default_size(620, 460)
        self.job = job
        self.on_close = on_close
        self.report = None
        self.error = None
        self.running = False

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for side in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{side}")(18)

        self.status = Gtk.Label(label="Starting…", xalign=0.0)
        self.status.set_wrap(True)
        self.bar = Gtk.ProgressBar(show_text=True)
        self.log = Gtk.TextView(editable=False, cursor_visible=False,
                                monospace=True,
                                wrap_mode=Gtk.WrapMode.WORD_CHAR)
        scroller = Gtk.ScrolledWindow(vexpand=True)
        scroller.set_child(self.log)
        self.close_btn = Gtk.Button(label="Close", halign=Gtk.Align.END,
                                    sensitive=False)
        self.close_btn.connect("clicked", lambda *_: self.close())

        for child in (self.status, self.bar, scroller, self.close_btn):
            box.append(child)
        self.set_child(box)
        self.connect("close-request", self._on_close_request)

    def start(self) -> None:
        self.running = True
        self.present()
        threading.Thread(target=self._work, daemon=True).start()

    def _work(self) -> None:
        def progress(*event):
            GLib.idle_add(self.on_progress, *event)

        try:
            report = self.job(progress)
        except Exception as exc:  # noqa: BLE001 - shown in the window
            GLib.idle_add(self.on_failed, exc)
            return
        GLib.idle_add(self.on_finished, report)

    def _write(self, line: str) -> None:
        buffer = self.log.get_buffer()
        buffer.insert(buffer.get_end_iter(), line + "\n")
        mark = buffer.create_mark(None, buffer.get_end_iter(), False)
        self.log.scroll_mark_onscreen(mark)
        buffer.delete_mark(mark)

    def on_progress(self, number, total, title, done) -> bool:
        """`done` is None when a step starts, and its notes when it ends."""
        if done is None:
            self.status.set_text(f"Step {number} of {total}: {title}")
            self._write(f"[{number}/{total}] {title}")
            self.bar.set_fraction((number - 1) / total)
        else:
            for note in done:
                self._write(f"      {note}")
            self.bar.set_fraction(number / total)
        return False

    def _end(self) -> None:
        self.running = False
        self.close_btn.set_sensitive(True)

    def on_finished(self, report) -> bool:
        self.report = report
        self.bar.set_fraction(1.0)
        summary = f"Finished. Removed {len(report.removed)} item(s)."
        if report.backup:
            summary += f" Backup saved to {report.backup}"
        if report.package_left:
            summary += (" The program itself is still installed, see the "
                        "list for the command that removes it.")
        self.status.set_text(summary)
        self._write("\n" + summary)
        self._end()
        return False

    def on_failed(self, exc) -> bool:
        self.error = exc
        self.status.set_text(f"Could not finish: {exc}")
        self._write(f"\nCould not finish: {exc}")
        self._end()
        return False

    def _on_close_request(self, *_args) -> bool:
        if self.running:
            return True                 # half an uninstall helps nobody
        self.on_close(self)
        return False


def run(job):
    """Show the window on its own, for the terminal. Returns (report, error)."""
    from .app import TuckboxApp

    app = Gtk.Application(application_id=config.APP_ID + ".Uninstall")
    windows = []

    def activate(application):
        # The app's own colours. A plain Gtk.Application has no priority set.
        application.CSS_PRIORITY = TuckboxApp.CSS_PRIORITY
        TuckboxApp._load_styles(application)
        window = UninstallWindow(job, lambda *_: application.quit(),
                                 application=application)
        windows.append(window)
        window.start()

    app.connect("activate", activate)
    app.run([])
    if not windows:
        return None, RuntimeError("the window did not open")
    return windows[0].report, windows[0].error
