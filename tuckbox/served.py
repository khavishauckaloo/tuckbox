"""Holding the clipboard in this process, so a paste can be detected.

A paste asks the owner for the data, which lets an entry move to its next
part. Two catches:

Clipboard managers read the clipboard immediately, so very early reads are
ignored.

If something else copies, we lose ownership and the queue is dropped.
"""

from __future__ import annotations

import time
from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, GLib, GObject  # noqa: E402

# Reads sooner than this are treated as a clipboard manager, not a paste.
GRACE_SECONDS = 0.6


class _TextProvider(Gdk.ContentProvider):
    """Serves one piece of text and says when it was asked for."""

    def __init__(self, text: str, on_read: Callable[[], None]):
        super().__init__()
        self._bytes = text.encode("utf-8")
        self._on_read = on_read

    def do_ref_formats(self) -> Gdk.ContentFormats:
        builder = Gdk.ContentFormatsBuilder()
        for mime in ("text/plain;charset=utf-8", "text/plain", "UTF8_STRING"):
            builder.add_mime_type(mime)
        return builder.to_formats()

    def do_write_mime_type_async(self, mime_type, stream, priority,
                                 cancellable, callback, user_data=None):
        try:
            stream.write_all(self._bytes, cancellable)
            stream.close(cancellable)
        except GLib.Error:
            pass
        task = Gio.Task.new(self, cancellable, callback, user_data)
        task.return_boolean(True)
        # After the bytes are on their way, not before: an advance that
        # ran first would swap the content out from under this read.
        GLib.idle_add(self._notify)

    def do_write_mime_type_finish(self, result):
        return True

    def _notify(self) -> bool:
        self._on_read()
        return False


class ServedClipboard:
    """The clipboard held by this process.

    on_paste is called for a real paste. on_lost is called when something
    else takes the clipboard.
    """

    def __init__(self, display=None):
        self._display = display or Gdk.Display.get_default()
        self._clipboard = (self._display.get_clipboard()
                           if self._display is not None else None)
        self._provider: _TextProvider | None = None
        self._served_at = 0.0
        self._changed_handler: int | None = None
        self.on_paste: Callable[[], None] | None = None
        self.on_lost: Callable[[], None] | None = None

    @property
    def holding(self) -> bool:
        """Are we currently serving something?"""
        return self._provider is not None

    @property
    def available(self) -> bool:
        """Whether this process can hold the clipboard.

        Not on Wayland: setting it needs a recent input event, and the
        picker has just closed. GTK reports success but nothing changes, so
        wl-copy is used there.
        """
        if self._clipboard is None:
            return False
        from . import clipboard as clip

        return clip.session_type() != "wayland"

    def serve(self, text: str) -> bool:
        """Put text on the clipboard, held by this process."""
        if self._clipboard is None:
            return False
        provider = _TextProvider(text, self._on_read)
        self._provider = provider
        self._served_at = time.monotonic()
        self._clipboard.set_content(provider)
        self._watch()
        return True

    def release(self) -> None:
        """Stop holding the clipboard. The content is left there so it can
        still be pasted.
        """
        self._provider = None
        self._unwatch()

    # ------------------------------------------------------------ internals

    def _watch(self) -> None:
        if self._clipboard is None or self._changed_handler is not None:
            return
        self._changed_handler = self._clipboard.connect(
            "changed", self._on_changed
        )

    def _unwatch(self) -> None:
        if self._clipboard is not None and self._changed_handler is not None:
            self._clipboard.disconnect(self._changed_handler)
        self._changed_handler = None

    def _on_read(self) -> None:
        if self._provider is None:
            return
        if time.monotonic() - self._served_at < GRACE_SECONDS:
            # A clipboard manager or the shell taking its copy.
            return
        if self.on_paste is not None:
            self.on_paste()

    def _on_changed(self, clipboard) -> None:
        """Something else copied, so anything still pending is moot."""
        if self._provider is None:
            return
        if clipboard.get_content() is self._provider:
            return  # our own set_content
        self._provider = None
        self._unwatch()
        if self.on_lost is not None:
            self.on_lost()


# Referenced so the subclass is registered with GObject even where only
# the module is imported for its constants.
GObject.type_register(_TextProvider)
