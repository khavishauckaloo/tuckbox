"""The filter button in the search box, used by the picker and the library.

It lists the places to search. Nothing changes until Save. Cancel restores
the previous choice and Reset selects the search key only. At least one must
be chosen.
"""

from __future__ import annotations

from typing import Callable

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402

# The three places a search can look, in the order they are shown.
SCOPES = (
    ("key", "Search key", "The name you gave the entry"),
    ("tags", "Keywords", "The extra words you tagged it with"),
    ("kind", "Type", "The group it belongs to"),
)

# What a fresh install searches. Only the key: searching all three by
# default makes every query match more than the person meant, and the
# other two are there for when they are wanted.
DEFAULT_FIELDS = ("key",)

ALL_FIELDS = tuple(field for field, _label, _hint in SCOPES)


def normalise(fields) -> tuple[str, ...]:
    """Whatever was stored, as a sane tuple of known field names."""
    picked = tuple(f for f in ALL_FIELDS if f in set(fields or ()))
    return picked or DEFAULT_FIELDS


def describe(fields) -> str:
    """"Search key and keywords", for saying what a search covers."""
    names = [label for field, label, _hint in SCOPES if field in fields]
    if not names:
        return "nothing"
    if len(names) == 1:
        return names[0].lower()
    return ", ".join(n.lower() for n in names[:-1]) + " and " + names[-1].lower()


# Themes carry different icons, so use the first one available, or a caret.
FUNNEL_ICONS = (
    "funnel-symbolic",
    "view-filter-symbolic",
    "filter-symbolic",
    "view-sort-descending-symbolic",
)


def funnel_image() -> Gtk.Widget:
    """A funnel for the search box, whatever the icon theme has."""
    display = Gdk.Display.get_default()
    if display is not None:
        theme = Gtk.IconTheme.get_for_display(display)
        for name in FUNNEL_ICONS:
            if theme.has_icon(name):
                image = Gtk.Image.new_from_icon_name(name)
                image.set_pixel_size(16)
                return image

    caret = Gtk.Label(label="\u25be")
    caret.add_css_class("scope-caret")
    return caret


class ScopeButton(Gtk.MenuButton):
    """A funnel that opens the choice of where to search.

    on_save is called with the chosen fields when the user saves; on_note
    is called with a sentence to show them, if the window has somewhere
    to show one.
    """

    def __init__(self, fields, on_save: Callable[[tuple], None],
                 on_note: Callable[[str, str], None] | None = None):
        super().__init__()
        self._fields = normalise(fields)
        self._on_save = on_save
        self._on_note = on_note
        self._rows: dict[str, Gtk.ToggleButton] = {}

        self.set_child(funnel_image())
        self.add_css_class("scope-button")
        self.add_css_class("flat")
        self._retitle()

        popover = Gtk.Popover()
        popover.add_css_class("scope-popover")
        popover.set_child(self._build_body())
        popover.connect("show", lambda *_: self._show_current())
        self.set_popover(popover)

    # ------------------------------------------------------------- building

    def _build_body(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_margin_top(12)
        box.set_margin_bottom(12)
        box.set_margin_start(12)
        box.set_margin_end(12)

        title = Gtk.Label(label="Look in", xalign=0.0)
        title.add_css_class("scope-title")
        box.append(title)

        for field, label, hint in SCOPES:
            row = Gtk.ToggleButton()
            row.add_css_class("scope-row")
            inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            name = Gtk.Label(label=label, xalign=0.0)
            name.add_css_class("scope-row-name")
            inner.append(name)
            because = Gtk.Label(label=hint, xalign=0.0)
            because.add_css_class("scope-row-hint")
            inner.append(because)
            row.set_child(inner)
            box.append(row)
            self._rows[field] = row

        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        buttons.set_margin_top(4)
        buttons.set_homogeneous(True)

        reset = Gtk.Button(label="Reset")
        reset.set_tooltip_text("Back to searching the search key only")
        reset.connect("clicked", lambda *_: self._reset())
        buttons.append(reset)

        cancel = Gtk.Button(label="Cancel")
        cancel.connect("clicked", lambda *_: self._cancel())
        buttons.append(cancel)

        save = Gtk.Button(label="Save")
        save.add_css_class("suggested-action")
        save.connect("clicked", lambda *_: self._save())
        buttons.append(save)

        box.append(buttons)
        return box

    # -------------------------------------------------------------- actions

    def _show_current(self) -> None:
        for field, row in self._rows.items():
            row.set_active(field in self._fields)

    def _reset(self) -> None:
        for field, row in self._rows.items():
            row.set_active(field in DEFAULT_FIELDS)
        self._note("Back to the search key only — press Save to keep it.")

    def _cancel(self) -> None:
        self._show_current()
        self.get_popover().popdown()
        self._note("Left as it was.")

    def _save(self) -> None:
        picked = tuple(f for f in ALL_FIELDS if self._rows[f].get_active())
        if not picked:
            self._note("⚠  Pick at least one — searching nowhere finds "
                       "nothing.", "warn")
            return
        self._fields = picked
        self._retitle()
        self.get_popover().popdown()
        self._on_save(picked)
        self._note(f"✓  Now searching {describe(picked)}.", "ok")

    def _note(self, text: str, level: str = "info") -> None:
        if self._on_note is not None:
            self._on_note(text, level)

    def _retitle(self) -> None:
        self.set_tooltip_text(f"Searching {describe(self._fields)}. "
                              f"Click to change.")

    # --------------------------------------------------------------- public

    @property
    def fields(self) -> tuple[str, ...]:
        return self._fields

    def set_fields(self, fields) -> None:
        self._fields = normalise(fields)
        self._retitle()
        self._show_current()


def in_search_field(entry: Gtk.Widget, button: ScopeButton) -> Gtk.Widget:
    """The funnel sitting inside the search box rather than beside it.

    GTK4's SearchEntry has no slot for an extra icon, so the button is
    laid over the right-hand end of the field. The field keeps its own
    behaviour — the typing delay, Escape to clear — and the funnel still
    looks like part of it.
    """
    entry.set_hexpand(True)
    entry.add_css_class("has-funnel")

    button.set_halign(Gtk.Align.END)
    button.set_valign(Gtk.Align.CENTER)
    button.set_margin_end(9)

    overlay = Gtk.Overlay()
    overlay.set_child(entry)
    overlay.add_overlay(button)
    overlay.add_css_class("search-with-funnel")
    return overlay
