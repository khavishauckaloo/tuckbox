"""The library window.

Three panes: sections on the left, the entry list in the middle, and the
editor or preferences on the right.
"""

from __future__ import annotations

from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import (  # noqa: E402
    GLib, Gtk, Pango,
)

from . import (  # noqa: E402
    kinds, packs, ui_files, ui_icons, ui_scopes,
)
from . import __version__  # noqa: E402
from .db import (  # noqa: E402
    Database, Entry,
)
from .search import search  # noqa: E402

MAX_FILE_BYTES = 20 * 1024 * 1024


from .ui_editor import EditorMixin  # noqa: E402
from .ui_selection import SelectionMixin  # noqa: E402
from .ui_settings import SettingsMixin  # noqa: E402


class ManagerWindow(SelectionMixin, EditorMixin, SettingsMixin,
                    Gtk.ApplicationWindow):
    def __init__(self, app, db, settings: dict):
        super().__init__(application=app, title="Tuckbox — library")
        self.db = db
        self.settings = settings

        self.current: Entry | None = None
        self.section: tuple[str, str | None] = ("all", None)
        self.view = "editor"
        self._rows: list[Gtk.ListBoxRow] = []
        self._kind_choices: list[str] = []
        self._pending_blob: bytes | None = None
        self._pending_mime: str | None = None
        self._delete_armed = False
        self._uninstall_armed = False
        self._capturing_shortcut = False
        self._overwrite_armed: str | None = None
        self._sheet_armed: str | None = None
        self._sheet_path: str | None = None
        self._pending_action = None
        self._pending_revert = None
        self._bulk_armed = False
        self._delete_mode = None
        self._pending_delete = None
        self._loading = False

        self.set_default_size(1400, 860)
        # Narrower than this, button labels get cut off.
        self.set_size_request(1180, 720)
        self.set_hide_on_close(True)

        self._build_header()

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_child(outer)

        body = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        body.set_vexpand(True)
        body.set_position(250)
        outer.append(body)
        body.set_start_child(self._build_sidebar())
        body.set_resize_start_child(False)
        body.set_shrink_start_child(False)
        body.set_shrink_end_child(False)

        inner = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        inner.set_position(540)
        inner.set_shrink_start_child(False)
        inner.set_shrink_end_child(False)
        inner.set_start_child(self._build_list_pane())
        inner.set_end_child(self._build_right_pane())
        body.set_end_child(inner)

        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        footer.add_css_class("manager-status")

        self.status_mark = Gtk.Label(label="")
        self.status_mark.add_css_class("status-mark")
        footer.append(self.status_mark)

        self.status = Gtk.Label(xalign=0.0)
        self.status.add_css_class("status-text")
        self.status.set_hexpand(True)
        self.status.set_ellipsize(Pango.EllipsizeMode.END)
        footer.append(self.status)

        version = Gtk.Label(label=f"Tuckbox {__version__}")
        version.add_css_class("version-badge")
        version.set_tooltip_text("Tuckbox version")
        footer.append(version)
        outer.append(footer)

        self.reload()
        # Focus the list, so no focus ring shows on the sort menu at start.
        GLib.idle_add(self._focus_list)

    def _focus_list(self) -> bool:
        if self._rows:
            self.entry_list.grab_focus()
        else:
            self.filter_entry.grab_focus()
        return False

    # --------------------------------------------------------------- header

    def _build_header(self) -> None:
        header = Gtk.HeaderBar()
        self.set_titlebar(header)

        new_btn = Gtk.Button(label="New entry")
        new_btn.add_css_class("suggested-action")
        new_btn.connect("clicked", lambda *_: self.new_entry())
        header.pack_start(new_btn)

        self.filter_entry = Gtk.SearchEntry()
        self.filter_entry.set_placeholder_text("Search keys, keywords, types…")
        self.filter_entry.set_size_request(230, -1)
        self.filter_entry.connect("search-changed", self._on_filter_changed)
        self.filter_entry.set_hexpand(True)

        self.scope_button = ui_scopes.ScopeButton(
            self.settings.get("search_fields"),
            on_save=self._on_scopes_saved,
            on_note=lambda text, _level: self._note(text),
        )
        header.pack_start(
            ui_scopes.in_search_field(self.filter_entry, self.scope_button))

        import_btn = Gtk.Button(label="Import")
        import_btn.set_tooltip_text("Install a .tuckbox pack")
        import_btn.connect("clicked", lambda *_: self._choose_pack_to_import())
        header.pack_end(import_btn)

        sheet_btn = Gtk.Button(label="From sheet")
        sheet_btn.set_tooltip_text(
            "Load entries from a .csv or .xlsx spreadsheet (text only)"
        )
        sheet_btn.connect("clicked", lambda *_: self._choose_sheet())
        header.pack_end(sheet_btn)

        export_btn = Gtk.Button(label="Export")
        export_btn.set_tooltip_text("Save your entries as a pack")
        export_btn.connect("clicked", lambda *_: self._choose_pack_to_export())
        header.pack_end(export_btn)

    # -------------------------------------------------------------- sidebar

    def _build_sidebar(self) -> Gtk.Widget:
        column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        column.add_css_class("tb-sidebar")

        head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        head.add_css_class("sidebar-head")
        title = Gtk.Label(label="Types", xalign=0.0)
        title.add_css_class("sidebar-head-title")
        title.set_hexpand(True)
        head.append(title)

        new_type = Gtk.Button(label="＋ New type")
        new_type.add_css_class("sidebar-action")
        new_type.set_tooltip_text("Make a new type to file entries under")
        new_type.connect("clicked", lambda *_: self._start_new_type())
        head.append(new_type)
        column.append(head)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        # Without these the box grows to fit its contents and the window
        # just gets taller instead of the list scrolling.
        scroller.set_propagate_natural_height(False)
        scroller.set_vexpand(True)
        scroller.set_min_content_height(120)

        self.sidebar = Gtk.ListBox()
        self.sidebar.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.sidebar.add_css_class("tb-list")
        self.sidebar.connect("row-selected", self._on_section_selected)
        self.sidebar.connect(
            "selected-rows-changed", lambda *_: self._on_selection_changed()
        )
        self._toggle_clicks(self.sidebar)
        scroller.set_child(self.sidebar)
        column.append(scroller)

        foot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        foot.add_css_class("sidebar-foot")
        self.sidebar_delete = Gtk.Button(label="Delete types…")
        self.sidebar_delete.add_css_class("sidebar-action")
        self.sidebar_delete.set_tooltip_text(
            "Tick one or more types, then delete them"
        )
        self.sidebar_delete.set_hexpand(True)
        self.sidebar_delete.connect(
            "clicked", lambda *_: self._start_type_picking()
        )
        foot.append(self.sidebar_delete)

        self.sidebar_packs = Gtk.Button(label="Delete packs…")
        self.sidebar_packs.add_css_class("sidebar-action")
        self.sidebar_packs.set_tooltip_text(
            "Tick one or more packs, then delete them and everything "
            "they brought in"
        )
        self.sidebar_packs.set_hexpand(True)
        self.sidebar_packs.connect(
            "clicked", lambda *_: self._start_pack_picking()
        )
        # Only worth showing once something has been imported.
        self.sidebar_packs.set_visible(False)
        foot.append(self.sidebar_packs)

        column.append(foot)
        return column

    def _start_new_type(self) -> None:
        """The sidebar ＋ button: start a new type, clearing the editor first.
        """
        def go():
            if self.section[0] in ("settings", "manual", "pack"):
                self._goto_section(("all", None))
            if self._picking():
                self._end_picking()
            self.current = None
            self._show_view("editor")
            self._clear_editor()
            self._show_new_kind(True)
            self._note("Name the new type, then press Add.", "info")

        self._guard(go)

    def _toggle_clicks(self, listbox: Gtk.ListBox) -> None:
        """Make a plain click add or remove one row while selecting.

        GTK's own multi-select wants Ctrl held down; here a second click
        on a row simply takes it back out of the selection.
        """
        gesture = Gtk.GestureClick()
        gesture.set_button(1)
        gesture.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

        def pressed(ctrl, _n, _x, y):
            if not self._picking():
                return
            # The sidebar carries both types and packs, so it answers
            # to either mode. Treating it as "types" only meant a click
            # on a pack row was refused as if it were the wrong list.
            mine = ({"types", "packs"} if listbox is self.sidebar
                    else {"entries"})
            if self._delete_mode not in mine:
                row = listbox.get_row_at_y(int(y))
                if row is not None and getattr(row, "section", 1) != 0:
                    self._refuse_other_list()
                    ctrl.set_state(Gtk.EventSequenceState.CLAIMED)
                return
            row = listbox.get_row_at_y(int(y))
            if row is None or not row.get_selectable():
                return
            if row.is_selected():
                listbox.unselect_row(row)
            else:
                listbox.select_row(row)
            self._on_selection_changed()
            ctrl.set_state(Gtk.EventSequenceState.CLAIMED)

        gesture.connect("pressed", pressed)
        listbox.add_controller(gesture)

    def _fill_sidebar(self) -> None:
        wanted = self.section
        child = self.sidebar.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.sidebar.remove(child)
            child = nxt

        counts = self.db.kind_counts()
        known = kinds.all_kinds(self.settings, list(counts))

        rows: list[tuple[str, tuple[str, str | None], int | None]] = [
            ("All entries", ("all", None), sum(counts.values()))
        ]
        for kind in known:
            rows.append((kinds.label(kind), ("kind", kind), counts.get(kind, 0)))

        installed = self.db.packs()
        if installed:
            rows.append(("Packs", ("header", None), None))
            for pack in installed:
                rows.append((pack, ("pack", pack), None))
        if hasattr(self, "sidebar_packs") and not self._picking():
            # Nothing to delete until something has been imported.
            self.sidebar_packs.set_visible(bool(installed))

        rows.append(("App", ("header", None), None))
        rows.append(("Preferences", ("settings", None), None))
        rows.append(("Manual", ("manual", None), None))

        target = None
        self._loading = True
        for title, section, count in rows:
            row = Gtk.ListBoxRow()
            row.section = section  # noqa: B010

            if section[0] == "header":
                row.set_selectable(False)
                row.set_activatable(False)
                row.set_focusable(False)
                # A caption is not a control, so it must not light up.
                row.add_css_class("header-row")
                label = Gtk.Label(label=title, xalign=0.0)
                label.add_css_class("sidebar-header")
                row.set_child(label)
            else:
                line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=9)
                line.add_css_class("sidebar-row")

                if section[0] == "kind":
                    line.append(ui_icons.icon_widget(
                        section[1], self.settings, size=18,
                        css_class="sidebar-icon",
                    ))
                elif section[0] == "settings":
                    row.add_css_class("settings-row")
                    mark = Gtk.Label(label="⚙️")
                    mark.add_css_class("sidebar-icon")
                    line.append(mark)
                elif section[0] == "manual":
                    row.add_css_class("settings-row")
                    mark = Gtk.Label(label="📖")
                    mark.add_css_class("sidebar-icon")
                    line.append(mark)
                elif section[0] == "all":
                    mark = Gtk.Label(label="📚")
                    mark.add_css_class("sidebar-icon")
                    line.append(mark)
                elif section[0] == "pack":
                    mark = Gtk.Label(label="📦")
                    mark.add_css_class("sidebar-icon")
                    line.append(mark)

                label = Gtk.Label(label=title, xalign=0.0)
                label.set_hexpand(True)
                label.set_ellipsize(Pango.EllipsizeMode.END)
                line.append(label)
                if count is not None:
                    badge = Gtk.Label(label=str(count))
                    badge.add_css_class("sidebar-badge")
                    line.append(badge)
                row.set_child(line)

            self.sidebar.append(row)
            if section == wanted and target is None:
                target = row

        if target is None:
            target = self.sidebar.get_row_at_index(0)
        self._loading = False
        self.sidebar.select_row(target)

    def _on_section_selected(self, _box, row) -> None:
        if self._picking():
            return
        if row is None or self._loading:
            return
        if row.section == self.section:
            return
        # _goto_section, not _select_section: the guard may have put the
        # sidebar highlight back, so the deferred move has to carry it.
        target = row.section
        self._guard(
            lambda: self._goto_section(target),
            revert=self._reselect_section,
        )

    def _select_section(self, section, clear_filter: bool = True) -> None:
        """Switch sections and make the right pane match, always."""
        self.section = section

        # A filter left over from another section is confusing: the sidebar
        # counts would no longer match what the list shows.
        if clear_filter and self.filter_entry.get_text():
            was_loading = self._loading
            self._loading = True
            self.filter_entry.set_text("")
            self._loading = was_loading

        if section[0] == "settings":
            self._show_view("settings")
            self._refresh_settings()
            # Once per run, and silent unless there is something to say.
            if not getattr(self, "_update_looked", False):
                self._update_looked = True
                self._check_updates(quiet=True)
            self.list_pane.set_visible(False)
            self._note("Preferences — changes here save as you make them.")
            return

        if section[0] == "manual":
            self._show_view("manual")
            self.list_pane.set_visible(False)
            self._note("Manual — what everything in Tuckbox does.")
            return

        self.list_pane.set_visible(True)
        self._show_view("editor")
        if hasattr(self, "type_delete_bar"):
            self.type_delete_bar.set_visible(False)
            self._pending_delete = None
        self._fill_list()

    def _goto_section(self, section, clear_filter: bool = True) -> None:
        """Move the sidebar selection too, so the two never disagree."""
        self._select_section(section, clear_filter=clear_filter)
        self._select_sidebar_row(section)

    def _reselect_section(self) -> None:
        """Put the sidebar back where it was, after a cancelled move."""
        self._select_sidebar_row(self.section)

    def _select_sidebar_row(self, section) -> None:
        index = 0
        while True:
            row = self.sidebar.get_row_at_index(index)
            if row is None:
                return
            if getattr(row, "section", None) == section:
                was_loading = self._loading
                self._loading = True
                self.sidebar.select_row(row)
                self._loading = was_loading
                return
            index += 1

    def _show_view(self, name: str) -> None:
        self.view = name
        self.stack.set_visible_child_name(name)

    # ------------------------------------------------------------ list pane

    def _build_list_pane(self) -> Gtk.Widget:
        self.list_pane = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.list_pane.set_size_request(400, -1)

        toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        toolbar.add_css_class("list-toolbar")

        sort_label = Gtk.Label(label="Sort by")
        sort_label.add_css_class("field-hint")
        toolbar.append(sort_label)

        self._sort_keys = list(Database.ORDERS)
        self.sort_drop = Gtk.DropDown.new_from_strings(
            [Database.ORDERS[k][0] for k in self._sort_keys]
        )
        current = self.settings.get("sort_order", "key")
        if current in self._sort_keys:
            self.sort_drop.set_selected(self._sort_keys.index(current))
        self.sort_drop.set_size_request(150, -1)
        self.sort_drop.set_hexpand(False)
        self.sort_drop.connect("notify::selected", self._on_sort_changed)
        toolbar.append(self.sort_drop)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        toolbar.append(spacer)

        self.count_label = Gtk.Label(xalign=1.0)
        self.count_label.add_css_class("field-hint")
        toolbar.append(self.count_label)

        self.select_btn = self._bar_button("Delete entries",
                                           destructive=True)
        self.select_btn.set_hexpand(False)
        child = self.select_btn.get_child()
        if isinstance(child, Gtk.Label):
            # The column narrows when the editor is wide; the name of a
            # button that deletes must not be cut to "Delete entr...".
            child.set_ellipsize(Pango.EllipsizeMode.NONE)
        self.select_btn.set_tooltip_text("Pick entries here and delete them")
        self.select_btn.connect("clicked",
                                lambda *_: self._start_entry_picking())
        toolbar.append(self.select_btn)

        self.list_pane.append(toolbar)
        self.list_pane.append(self._build_selection_bar())
        self.list_pane.append(self._build_type_delete_bar())

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_vexpand(True)

        self.entry_list = Gtk.ListBox()
        self.entry_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.entry_list.add_css_class("tb-list")
        self.entry_list.add_css_class("entry-list")
        self.entry_list.connect("row-selected", self._on_entry_selected)
        self.entry_list.connect(
            "selected-rows-changed", lambda *_: self._on_selection_changed()
        )
        self._toggle_clicks(self.entry_list)
        scroller.set_child(self.entry_list)
        self.list_pane.append(scroller)

        self.sheet_note = Gtk.Label(xalign=0.0)
        self.sheet_note.add_css_class("feedback")
        self.sheet_note.add_css_class("feedback-warn")
        self.sheet_note.set_wrap(True)
        self.sheet_note.set_margin_start(12)
        self.sheet_note.set_margin_end(12)
        self.sheet_note.set_margin_bottom(8)
        self.sheet_note.set_visible(False)
        self.list_pane.append(self.sheet_note)

        self.list_empty = Gtk.Label(label="No entries here yet.")
        self.list_empty.add_css_class("picker-empty")
        self.list_pane.append(self.list_empty)
        return self.list_pane

    def _on_scopes_saved(self, fields) -> None:
        """Keep the library and the picker looking in the same places."""
        self.settings["search_fields"] = list(fields)
        if not self._save_settings():
            return
        self.reload()

    def _on_filter_changed(self, *_args) -> None:
        """Searching always means 'show me results', wherever we were."""
        if self._loading:
            return
        text = self.filter_entry.get_text().strip()

        if text and self.section[0] == "settings":
            # Typing in the filter leaves preferences and shows entries.
            self._goto_section(("all", None), clear_filter=False)
            self._note(f"Searching all entries for “{text}”.")
            return

        self._fill_list()

    # ------------------------------------------------- bulk selection

    @staticmethod
    def _bar_button(text: str, destructive: bool = False) -> Gtk.Button:
        """A button that can shrink, so a row of them does not force the column
        wider.
        """
        label = Gtk.Label(label=text)
        label.set_ellipsize(Pango.EllipsizeMode.END)
        label.set_max_width_chars(22)
        button = Gtk.Button()
        button.set_child(label)
        button.set_hexpand(True)
        if destructive:
            button.add_css_class("destructive-action")
        return button

    @staticmethod
    def _bar_label() -> Gtk.Label:
        label = Gtk.Label(xalign=0.0)
        label.set_wrap(True)
        label.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        label.set_max_width_chars(34)
        label.set_width_chars(10)
        label.set_hexpand(True)
        return label


    # --------------------------------------------------- picking to delete
    # Deleting entries and deleting types are separate modes. While one runs,
    # the other list is locked.


    #: What each picking mode is called in a sentence.
    _MODE_WORDS = {"entries": "entries", "types": "types", "packs": "packs"}


    # ------------------------------------------------------- type deletion


    def _on_sort_changed(self, *_args) -> None:
        if self._loading:
            return
        self.settings["sort_order"] = self._sort_keys[self.sort_drop.get_selected()]
        self._save_settings()
        self._fill_list()

    def _fill_list(self) -> None:
        order = self.settings.get("sort_order", "key")
        kind_or_pack, value = self.section

        if kind_or_pack == "kind":
            entries = self.db.by_kind(value, order=order)
        elif kind_or_pack == "pack":
            entries = [
                e for e in self.db.all_entries(order=order) if e.pack == value
            ]
        else:
            entries = self.db.all_entries(order=order)

        query = self.filter_entry.get_text().strip()
        if query:
            names = {k: kinds.label(k)
                     for k in kinds.all_kinds(self.settings,
                                              list(self.db.kind_counts()))}
            entries = search(entries, query, limit=500, kind_names=names,
                             fields=self.scope_button.fields)

        self._loading = True
        child = self.entry_list.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.entry_list.remove(child)
            child = nxt
        self._rows = []

        for entry in entries:
            self.entry_list.append(self._build_list_row(entry))
            self._rows.append(self.entry_list.get_row_at_index(len(self._rows)))
        self._loading = False

        self.count_label.set_text(
            f"{len(self._rows)} entr{'y' if len(self._rows) == 1 else 'ies'}"
        )
        self.list_empty.set_visible(not self._rows)
        if self._rows:
            self.entry_list.select_row(self._rows[0])
        else:
            self.current = None
            self._clear_editor()

    def _build_list_row(self, entry: Entry) -> Gtk.ListBoxRow:
        row = Gtk.ListBoxRow()
        row.entry = entry  # noqa: B010

        line = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        line.add_css_class("manager-row")

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        top.append(ui_icons.icon_widget(entry.kind, self.settings, size=20))

        title = Gtk.Label(label=entry.display, xalign=0.0)
        title.add_css_class("row-title")
        title.set_hexpand(True)
        title.set_ellipsize(Pango.EllipsizeMode.END)
        top.append(title)

        chip = Gtk.Label(label=kinds.label(entry.kind))
        chip.add_css_class("row-chip")
        chip.add_css_class(f"chip-{kinds.slug(entry.kind) or 'x'}")
        top.append(chip)
        line.append(top)

        bottom = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        bottom.set_margin_start(30)
        sub = Gtk.Label(label=entry.subtitle(), xalign=0.0)
        sub.add_css_class("row-sub")
        sub.set_hexpand(True)
        sub.set_ellipsize(Pango.EllipsizeMode.END)
        bottom.append(sub)

        if self.settings.get("show_dates", True) and entry.created_text():
            when = Gtk.Label(label=entry.created_text("%d %b %Y, %H:%M"))
            when.add_css_class("row-date")
            bottom.append(when)
        line.append(bottom)

        row.set_child(line)
        return row

    def _on_entry_selected(self, _box, row) -> None:
        if row is None or self._loading:
            return
        if self._picking():
            return   # picking things to delete, not to edit
        if self.current is not None and row.entry.id == self.current.id:
            return

        def go():
            # Selecting an entry always means "show me the editor", even if
            # the user was last looking at preferences.
            self._show_view("editor")
            self.load_entry(row.entry)

        self._guard(go, revert=self._reselect_entry)

    def _reselect_entry(self) -> None:
        """Put the list selection back on the entry still being edited."""
        if self.current is None:
            return
        for candidate in self._rows:
            if candidate.entry.id == self.current.id:
                was_loading = self._loading
                self._loading = True
                self.entry_list.select_row(candidate)
                self._loading = was_loading
                return

    # ----------------------------------------------------------- right pane

    def _build_right_pane(self) -> Gtk.Widget:
        self.stack = Gtk.Stack()
        self.stack.add_named(self._build_entry_editor(), "editor")
        self.stack.add_named(self._build_settings_page(), "settings")
        self.stack.add_named(self._build_manual_page(), "manual")
        self.stack.set_visible_child_name("editor")
        self.stack.add_css_class("tb-pane")
        return self.stack


    # --------------------------------------------------- unsaved changes


    # ----------------------------------------------------------------- kinds


    # ------------------------------------------------------------ type icons


    # ----------------------------------------------------------- validation


    # ------------------------------------------------------- line numbers


    # ------------------------------------------------------ editor contents


    # ---------------------------------------------------------------- image


    def _choose_image(self) -> None:
        ui_files.open_file(self, "Choose a file",
                           lambda path: self._load_file(path))

    # ---------------------------------------------------------------- packs

    def _choose_pack_to_import(self) -> None:
        def chosen(path: str) -> None:
            try:
                pack, imported, skipped = packs.import_pack(
                    self.db, path, settings=self.settings)
            except packs.PackAlreadyInstalled as exc:
                # Not a broken file — a deliberate refusal, so it reads
                # as an answer rather than a failure.
                self._note(f"⚠  {exc}", "warn")
                self._goto_section(("pack", exc.pack))
                return
            except Exception as exc:  # noqa: BLE001
                self._note(f"⚠  Could not import: {exc}")
                return
            self.reload()
            extra = f", {skipped} skipped" if skipped else ""
            self._note(
                f"Imported {imported} entries as “{pack}”{extra}. "
                "Commands from packs cannot run until you allow them."
            )

        ui_files.open_file(
            self, "Import a pack", chosen,
            patterns=("*.tuckbox", "*.zip"), filter_name="Tuckbox packs",
        )

    def _choose_pack_to_export(self) -> None:
        def chosen(path: str) -> None:
            try:
                count = packs.export_pack(self.db, path, name=Path(path).stem)
            except Exception as exc:  # noqa: BLE001
                self._note(f"⚠  Could not export: {exc}")
                return
            self._note(f"Exported {count} entries to {path}")

        ui_files.save_file(
            self, "Export your entries", chosen,
            initial_name="my-tuckbox.tuckbox",
            patterns=("*.tuckbox",), filter_name="Tuckbox packs",
        )

    # ----------------------------------------------------------- sheets

    def _choose_sheet(self) -> None:
        """The first press previews the file and the second imports it. Read
        the armed file before anything resets it.
        """
        from . import sheets

        armed = self._sheet_armed
        if armed:
            self._sheet_armed = None
            self._import_armed_sheet(armed)
            return

        def chosen(path: str) -> None:
            try:
                mapping, sample = sheets.preview(path)
            except sheets.SheetError as exc:
                self._note(f"⚠  {exc.args[0].splitlines()[0]}")
                self._sheet_detail(str(exc))
                return

            names = ", ".join(sorted(mapping))
            rows = len(sample)
            self._sheet_path = path
            self._sheet_detail(
                f"Found columns: {names}.  Showing {rows} sample row(s).\n"
                f"{sheets.IMAGE_WARNING}\n"
                "Click “From sheet” again to import, or pick another file."
            )
            self._note(
                f"Ready to import {Path(path).name} — press “From sheet” "
                "again to confirm."
            )
            self._sheet_armed = path

        ui_files.open_file(
            self, "Choose a spreadsheet", chosen,
            patterns=("*.csv", "*.tsv", "*.xlsx", "*.xlsm"),
            filter_name="Spreadsheets",
        )

    def _import_armed_sheet(self, path: str) -> None:
        from . import sheets

        try:
            report = sheets.import_sheet(
                self.db, path, self.settings, overwrite=False
            )
        except sheets.SheetError as exc:
            self._note(f"⚠  {exc}")
            self._sheet_detail(str(exc))
            return

        if report.new_kinds:
            app = self.get_application()
            if hasattr(app, "refresh_kind_styles"):
                app.refresh_kind_styles()
        self.reload()

        detail = report.summary()
        if report.new_kinds:
            detail += "  New types: " + ", ".join(report.new_kinds) + "."
        if report.skipped_image:
            detail += f"  {sheets.IMAGE_WARNING}"
        self._sheet_detail(detail)
        self._note(detail)

    def _sheet_detail(self, text: str) -> None:
        """Longer spreadsheet messages go above the entry list."""
        if not hasattr(self, "sheet_note"):
            return
        self.sheet_note.set_text(text)
        self.sheet_note.set_visible(bool(text))

    # ------------------------------------------------------------- settings

    # ---------------------------------------------------------- updates


    # ------------------------------------------------------ settings events


    # ------------------------------------------------------------- shortcut


    # ------------------------------------------------------------ uninstall


    # ----------------------------------------------------------------- misc

    def _broadcast(self) -> None:
        """Let the picker know the library moved under it."""
        app = self.get_application()
        if hasattr(app, "library_changed"):
            app.library_changed()

    def reveal_entry(self, key: str) -> None:
        """Jump to one entry, used when the picker asks to show it."""
        entry = self.db.get_by_key(key)
        if entry is None:
            self._note(f"⚠  “{key}” is no longer in the library.")
            return

        self._goto_section(("kind", entry.kind))
        for row in self._rows:
            if row.entry.key == key:
                self._loading = True
                self.entry_list.select_row(row)
                self._loading = False
                self._show_view("editor")
                self.load_entry(row.entry)
                break
        self._note(f"Showing {entry.display}.", "info")

    def reload(self, select_key: str | None = None) -> None:
        self._fill_sidebar()
        if self.section[0] != "settings":
            self._fill_list()
        if select_key:
            for row in self._rows:
                if row.entry.key == select_key:
                    self.entry_list.select_row(row)
                    break
        self._broadcast()

    def _note(self, text: str, level: str | None = None) -> None:
        """Say what just happened, marked by how it went.

        The level is inferred from the message when not given, so the
        dozens of existing call sites keep working.
        """
        if level is None:
            level = "warn" if text.lstrip().startswith("⚠") else "success"

        clean = text.lstrip()
        for prefix in ("⚠", "✓", "✗"):
            if clean.startswith(prefix):
                clean = clean[len(prefix):].lstrip()

        marks = {"success": "✓", "error": "✗", "warn": "⚠", "info": "›"}
        self.status_mark.set_text(marks.get(level, "›"))
        self.status.set_text(clean)

        for css in ("status-success", "status-error", "status-warn",
                    "status-info"):
            self.status_mark.remove_css_class(css)
            self.status.remove_css_class(css)
        self.status_mark.add_css_class(f"status-{level}")
        self.status.add_css_class(f"status-{level}")
