"""The entry editor: fields, types, content and saving.

Part of ManagerWindow, kept here so no one file holds the whole window.
"""

from __future__ import annotations

from dataclasses import replace

import mimetypes
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import (  # noqa: E402
    Gdk, Gio, GLib, GObject, Gtk,
)

from . import (  # noqa: E402
    kinds, ui_files, ui_icons,
)
from .db import (  # noqa: E402
    Entry, format_size,
)

MAX_FILE_BYTES = 20 * 1024 * 1024


class EditorMixin:
    def _build_entry_editor(self) -> Gtk.Widget:
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        form = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        form.add_css_class("editor")
        scroller.set_child(form)

        form.append(self._build_unsaved_bar())

        self.f_key = Gtk.Entry()
        self.f_key.set_placeholder_text("your search key")
        self.f_key.connect("changed", lambda *_: self._validate())
        self.fb_key = self._feedback()
        form.append(self._field("Search key", self.f_key, self.fb_key))

        # ---- type, with a way to add new ones --------------------------
        self.f_kind = Gtk.DropDown.new_from_strings(["Text"])
        self.f_kind.set_hexpand(True)
        self.f_kind.connect("notify::selected", self._on_kind_changed)

        kind_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        kind_row.append(self.f_kind)

        self.icon_btn = Gtk.Button()
        self.icon_btn.add_css_class("icon-square")
        self.icon_btn.set_tooltip_text("Change this type's icon")
        self.icon_btn.connect("clicked", lambda *_: self._show_icon_editor(True))
        kind_row.append(self.icon_btn)

        self.add_kind_btn = Gtk.Button(label="＋")
        self.add_kind_btn.add_css_class("icon-square")
        self.add_kind_btn.set_tooltip_text("Create a new type")
        self.add_kind_btn.connect("clicked", lambda *_: self._show_new_kind(True))
        kind_row.append(self.add_kind_btn)

        self.new_kind_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,
                                    spacing=6)
        self.new_kind_entry = Gtk.Entry()
        self.new_kind_entry.set_placeholder_text("New type name, e.g. Recipes")
        self.new_kind_entry.set_hexpand(True)
        self.new_kind_entry.connect("activate", lambda *_: self._add_kind())
        self.new_kind_entry.connect("changed", lambda *_: self._check_new_kind())
        self.new_kind_row.append(self.new_kind_entry)
        self.confirm_kind_btn = Gtk.Button(label="Add")
        self.confirm_kind_btn.add_css_class("suggested-action")
        self.confirm_kind_btn.connect("clicked", lambda *_: self._add_kind())
        self.new_kind_row.append(self.confirm_kind_btn)
        cancel = Gtk.Button(label="Cancel")
        cancel.connect("clicked", lambda *_: self._show_new_kind(False))
        self.new_kind_row.append(cancel)
        self.new_kind_row.set_visible(False)

        # --- change this type's icon ---
        self.icon_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,
                                spacing=6)
        self.icon_entry = Gtk.Entry()
        self.icon_entry.set_placeholder_text("Paste an emoji, e.g. 🗓")
        self.icon_entry.set_max_length(4)
        self.icon_entry.set_hexpand(True)
        self.icon_entry.connect("activate", lambda *_: self._save_icon())
        self.icon_row.append(self.icon_entry)
        set_icon_btn = Gtk.Button(label="Set icon")
        set_icon_btn.add_css_class("suggested-action")
        set_icon_btn.connect("clicked", lambda *_: self._save_icon())
        self.icon_row.append(set_icon_btn)
        upload_icon_btn = Gtk.Button(label="Upload image…")
        upload_icon_btn.set_tooltip_text(
            "Use a .ico, .png or .svg file as this type's icon"
        )
        upload_icon_btn.connect("clicked", lambda *_: self._upload_icon())
        self.icon_row.append(upload_icon_btn)

        reset_icon_btn = Gtk.Button(label="Use default")
        reset_icon_btn.connect("clicked", lambda *_: self._save_icon(reset=True))
        self.icon_row.append(reset_icon_btn)
        cancel_icon_btn = Gtk.Button(label="Cancel")
        cancel_icon_btn.connect(
            "clicked", lambda *_: self._show_icon_editor(False)
        )
        self.icon_row.append(cancel_icon_btn)
        self.icon_row.set_visible(False)

        self.fb_kind = self._feedback()

        kind_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        kind_box.append(kind_row)
        kind_box.append(self.new_kind_row)
        kind_box.append(self.icon_row)
        kind_box.append(self.fb_kind)
        form.append(self._field("Type", kind_box))

        # ---- content ----------------------------------------------------
        self.mode_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL,
                                spacing=0)
        # "linked" is GTK's own way of joining buttons into one control;
        # hand-rolled corner radii leave a seam wherever the theme adds
        # its own margin.
        self.mode_row.add_css_class("linked")
        self.mode_row.add_css_class("mode-switch")
        self.mode_row.set_halign(Gtk.Align.START)
        self.mode_text_btn = Gtk.ToggleButton(label="Text")
        self.mode_text_btn.set_active(True)
        self.mode_image_btn = Gtk.ToggleButton(label="File")
        self.mode_text_btn.connect(
            "toggled", lambda b: self._on_mode_toggled(b, "text")
        )
        self.mode_image_btn.connect(
            "toggled", lambda b: self._on_mode_toggled(b, "image")
        )
        self.mode_row.append(self.mode_text_btn)
        self.mode_row.append(self.mode_image_btn)

        self.queue_check = Gtk.CheckButton(label="Hand this over in parts")
        self.queue_check.set_tooltip_text(
            "Each part is copied separately. Pick the entry for the first "
            "part, then press your shortcut again for the next."
        )
        self.queue_check.connect("toggled", lambda *_: self._on_split_changed())

        self.split_mode = Gtk.DropDown.new_from_strings(
            ["by line", "by paragraph", "by sentence"])
        self.split_mode.set_tooltip_text(
            "A long paragraph has no line breaks in it — the editor only "
            "wraps it on screen — so splitting that by line gives one "
            "part. Choose by sentence for prose."
        )
        self.split_mode.connect("notify::selected",
                                lambda *_: self._on_split_changed())
        self.split_mode.set_sensitive(False)

        self.split_count = Gtk.Label(xalign=0.0)
        self.split_count.add_css_class("field-hint")

        mode_line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        mode_line.append(self.mode_row)
        mode_line.append(self.queue_check)
        mode_line.append(self.split_mode)
        mode_line.append(self.split_count)

        self.content_stack = Gtk.Stack()

        text_scroller = Gtk.ScrolledWindow()
        text_scroller.set_size_request(-1, 170)
        text_scroller.add_css_class("body-frame")
        text_scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.f_body = Gtk.TextView()
        self.f_body.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.f_body.set_monospace(True)
        self.f_body.add_css_class("body-view")

        # Line numbers beside the content box, so you can tell a wrapped line
        # from several lines.
        self.line_gutter = Gtk.TextView()
        self.line_gutter.set_editable(False)
        self.line_gutter.set_cursor_visible(False)
        self.line_gutter.set_monospace(True)
        self.line_gutter.set_can_focus(False)
        self.line_gutter.set_wrap_mode(Gtk.WrapMode.NONE)
        self.line_gutter.set_justification(Gtk.Justification.RIGHT)
        self.line_gutter.add_css_class("line-gutter")

        body_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        body_row.append(self.line_gutter)
        self.f_body.set_hexpand(True)
        body_row.append(self.f_body)

        text_scroller.set_child(body_row)
        self.content_stack.add_named(text_scroller, "text")

        image_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.picture_frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.picture_frame.add_css_class("picture-frame")
        self.picture_frame.set_size_request(-1, 180)
        self.f_picture = Gtk.Picture()
        self.f_picture.set_can_shrink(True)
        self.f_picture.set_vexpand(True)
        self.picture_frame.append(self.f_picture)
        self.picture_empty = Gtk.Label(
            label="Drag a file here,\nor press “Choose file…” below"
        )
        self.picture_empty.add_css_class("picture-empty")
        self.picture_empty.set_vexpand(True)
        self.picture_frame.append(self.picture_empty)
        image_box.append(self.picture_frame)
        pick_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        pick_btn = Gtk.Button(label="Choose file…")
        pick_btn.set_tooltip_text(
            "Or drag a file straight onto the area above."
        )
        pick_btn.connect("clicked", lambda *_: self._choose_image())
        pick_row.append(pick_btn)
        self.f_image_note = Gtk.Label(label="No file chosen", xalign=0.0)
        self.f_image_note.add_css_class("row-sub")
        pick_row.append(self.f_image_note)
        image_box.append(pick_row)
        self.content_stack.add_named(image_box, "image")

        self._accept_drops(text_scroller, self.f_body)
        self._accept_drops(self.picture_frame, None)

        self.f_body.get_buffer().connect(
            "changed", lambda *_: self._on_split_changed())
        # Wrapping changes with the width, and so does which line sits
        # on which row, so the numbers are redrawn on resize too.
        self.f_body.connect(
            "notify::width-request", lambda *_: self._refresh_gutter())
        self.f_body.add_tick_callback(self._gutter_tick)

        self.fb_body = self._feedback()
        content_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        content_wrap.append(mode_line)
        content_wrap.append(self.content_stack)
        content_wrap.append(self.fb_body)
        form.append(self._field("Content", content_wrap))

        note_scroller = Gtk.ScrolledWindow()
        note_scroller.set_size_request(-1, 110)
        note_scroller.add_css_class("body-frame")
        note_scroller.set_policy(Gtk.PolicyType.AUTOMATIC,
                                 Gtk.PolicyType.AUTOMATIC)
        self.f_note = Gtk.TextView()
        self.f_note.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.f_note.add_css_class("body-view")
        self.f_note.get_buffer().connect(
            "changed", lambda *_: self._validate()
        )
        note_scroller.set_child(self.f_note)
        form.append(self._field("Description", note_scroller))

        self.f_tags = Gtk.Entry()
        self.f_tags.set_placeholder_text("cd, projects, terminal")
        form.append(self._field("Keywords", self.f_tags))

        self.exec_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.f_exec = Gtk.Switch()
        self.f_exec.set_valign(Gtk.Align.CENTER)
        self.exec_row.append(self.f_exec)
        exec_label = Gtk.Label(
            label="Allow running this command from the picker "
                  "(Shift+Enter, twice)",
            xalign=0.0,
        )
        exec_label.set_wrap(True)
        self.exec_row.append(exec_label)
        form.append(self.exec_row)

        self.meta_note = Gtk.Label(xalign=0.0)
        self.meta_note.add_css_class("field-hint")
        self.meta_note.set_wrap(True)
        form.append(self.meta_note)

        self.overwrite_banner = Gtk.Label(xalign=0.0)
        self.overwrite_banner.add_css_class("overwrite-banner")
        self.overwrite_banner.set_wrap(True)
        self.overwrite_banner.set_use_markup(True)
        self.overwrite_banner.set_visible(False)
        form.append(self.overwrite_banner)

        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        buttons.set_margin_top(6)

        self.save_btn = Gtk.Button(label="Save")
        self.save_btn.add_css_class("suggested-action")
        self.save_btn.connect("clicked", lambda *_: self.save_current())
        buttons.append(self.save_btn)

        dup_btn = Gtk.Button(label="Duplicate")
        dup_btn.connect("clicked", lambda *_: self.duplicate_current())
        buttons.append(dup_btn)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        buttons.append(spacer)

        self.delete_btn = Gtk.Button(label="Delete")
        self.delete_btn.add_css_class("destructive-action")
        self.delete_btn.connect("clicked", lambda *_: self.delete_current())
        buttons.append(self.delete_btn)

        form.append(buttons)
        return scroller

    def _build_unsaved_bar(self) -> Gtk.Widget:
        self.unsaved_bar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                                   spacing=10)
        self.unsaved_bar.add_css_class("unsaved-bar")

        self.unsaved_label = Gtk.Label(xalign=0.0)
        self.unsaved_label.set_wrap(True)
        self.unsaved_label.set_use_markup(True)
        self.unsaved_bar.append(self.unsaved_label)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        save = Gtk.Button(label="Save changes")
        save.add_css_class("suggested-action")
        save.connect("clicked", lambda *_: self._resolve_unsaved("save"))
        row.append(save)

        discard = Gtk.Button(label="Discard")
        discard.add_css_class("destructive-action")
        discard.connect("clicked", lambda *_: self._resolve_unsaved("discard"))
        row.append(discard)

        stay = Gtk.Button(label="Keep editing")
        stay.connect("clicked", lambda *_: self._resolve_unsaved("stay"))
        row.append(stay)

        self.unsaved_bar.append(row)
        self.unsaved_bar.set_visible(False)
        return self.unsaved_bar

    def _form_state(self) -> dict:
        buf = self.f_body.get_buffer()
        return {
            "key": self.f_key.get_text().strip(),
            "note": self._note_text().strip(),
            "tags": self.f_tags.get_text().strip(),
            "body": buf.get_text(buf.get_start_iter(), buf.get_end_iter(),
                                 False),
            "kind": self._selected_kind(),
            "exec_ok": bool(self.f_exec.get_active()),
            "queued": bool(self.queue_check.get_active()),
            "split": self._split_mode_name(),
            "blob": self._pending_blob,
        }

    def _is_dirty(self) -> bool:
        """Has the editor been changed since it was loaded?"""
        if self._loading or not hasattr(self, "f_key"):
            return False
        if self.view != "editor":
            # Preferences save as they are changed, so there is nothing
            # pending to lose there.
            return False

        state = self._form_state()
        if self.current is None:
            # A blank new-entry form is not "unsaved work".
            return bool(state["key"] or state["note"] or state["tags"]
                        or state["body"].strip() or state["blob"])

        entry = self.current
        return (
            state["key"] != entry.key
            or state["note"] != (entry.note or "")
            or state["tags"] != (entry.tags or "")
            or state["body"] != (entry.body or "")
            or state["kind"] != entry.kind
            or state["exec_ok"] != bool(entry.exec_ok)
            or state["queued"] != bool(entry.queued)
            or state["split"] != (entry.split or "line")
            or state["blob"] != entry.blob
        )

    def _guard(self, action, revert=None) -> None:
        """Run `action`, unless there is unsaved work to decide about."""
        if not self._is_dirty():
            action()
            return

        self._pending_action = action
        self._pending_revert = revert
        if revert is not None:
            revert()

        name = self.f_key.get_text().strip() or "this new entry"
        self.unsaved_label.set_markup(
            "<b>You have unsaved changes.</b>\n"
            f"“{GLib.markup_escape_text(name)}” has edits that are not saved "
            "yet. Save them, discard them, or stay here and carry on."
        )
        self.unsaved_bar.set_visible(True)
        self._note("⚠  Unsaved changes — save, discard, or keep editing.")

    def _resolve_unsaved(self, choice: str) -> None:
        action = self._pending_action
        self._pending_action = None
        self._pending_revert = None
        self._bulk_armed = False
        self.unsaved_bar.set_visible(False)

        if choice == "stay":
            self._note("Staying on this entry.")
            return

        if choice == "save":
            before = self.current
            self.save_current()
            if self._is_dirty() and self.current is before:
                # The save was refused (a clash, or a missing field), so
                # the move has to wait.
                self.unsaved_bar.set_visible(True)
                self._pending_action = action
                return
            self._note("Saved.")
        else:
            self._note("Changes discarded.")
            if self.current is not None:
                self.load_entry(self.current)
            else:
                self._clear_editor()

        if action is not None:
            action()

    @staticmethod
    def _field(title: str, widget: Gtk.Widget,
               feedback: Gtk.Widget | None = None) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        label = Gtk.Label(label=title, xalign=0.0)
        label.add_css_class("field-label")
        box.append(label)
        box.append(widget)
        if feedback is not None:
            box.append(feedback)
        return box

    @staticmethod
    def _feedback() -> Gtk.Label:
        label = Gtk.Label(xalign=0.0)
        label.add_css_class("feedback")
        label.set_wrap(True)
        label.set_visible(False)
        return label

    @staticmethod
    def _say(widget: Gtk.Label, text: str, level: str = "warn",
             entry: Gtk.Entry | None = None) -> None:
        """Show or clear one field's inline message."""
        for css in ("feedback-error", "feedback-warn", "feedback-ok"):
            widget.remove_css_class(css)
        if entry is not None:
            for css in ("field-error", "field-warn"):
                entry.remove_css_class(css)

        if not text:
            widget.set_visible(False)
            return

        widget.set_text(text)
        widget.add_css_class(f"feedback-{level}")
        widget.set_visible(True)
        if entry is not None and level in ("error", "warn"):
            entry.add_css_class(f"field-{level}")

    def _rebuild_kind_choices(self, select: str | None = None) -> None:
        counts = self.db.kind_counts()
        self._kind_choices = kinds.all_kinds(self.settings, list(counts))
        model = Gtk.StringList.new([kinds.label(k) for k in self._kind_choices])
        was_loading = self._loading
        self._loading = True
        self.f_kind.set_model(model)
        if select and select in self._kind_choices:
            self.f_kind.set_selected(self._kind_choices.index(select))
        self._loading = was_loading

    def _selected_kind(self) -> str:
        index = self.f_kind.get_selected()
        if 0 <= index < len(self._kind_choices):
            return self._kind_choices[index]
        return ""   # a brand new library has no types yet

    def _show_new_kind(self, visible: bool) -> None:
        """Open or close the type creator. The type dropdown and icon button
        are locked while it is open, because they act on the selected type,
        not the new one.
        """
        self.new_kind_row.set_visible(visible)
        self.f_kind.set_sensitive(not visible)
        self.icon_btn.set_sensitive(not visible)
        self.add_kind_btn.set_sensitive(not visible)

        if visible:
            self.icon_row.set_visible(False)
            self.new_kind_entry.set_text("")
            self.new_kind_entry.grab_focus()
            self._check_new_kind()
        else:
            self._say(self.fb_kind, "", entry=self.new_kind_entry)
            self.confirm_kind_btn.set_sensitive(True)
            self._on_kind_changed()

    def _check_new_kind(self) -> bool:
        """Validate the typed name as it is typed. True when it can be added."""
        name = self.new_kind_entry.get_text().strip()
        known = list(self.db.kind_counts())

        if not name:
            self._say(
                self.fb_kind,
                "Name the type, then press Add.",
                "ok", self.new_kind_entry,
            )
            self.confirm_kind_btn.set_sensitive(False)
            return False

        clash = kinds.exists(self.settings, name, known)
        if clash is not None:
            self._say(
                self.fb_kind,
                f"“{kinds.label(clash)}” already exists — every type needs a "
                "distinct name. Try another.",
                "error", self.new_kind_entry,
            )
            self.confirm_kind_btn.set_sensitive(False)
            return False

        self._say(
            self.fb_kind,
            f"“{kinds.label(kinds.slug(name))}” is free. Press Add to create "
            "it, then pick its icon.",
            "ok", self.new_kind_entry,
        )
        self.confirm_kind_btn.set_sensitive(True)
        return True

    def _add_kind(self) -> None:
        if not self._check_new_kind():
            self._note("⚠  Fix the type name before adding it.")
            return

        name = self.new_kind_entry.get_text().strip()
        key, problem = kinds.add_custom(
            self.settings, name, known=list(self.db.kind_counts())
        )
        if problem is not None:            # a race the live check missed
            self._say(self.fb_kind, problem, "error", self.new_kind_entry)
            self._note(f"⚠  {problem}")
            return

        self._show_new_kind(False)
        self._rebuild_kind_choices(select=key)
        self._on_kind_changed()

        app = self.get_application()
        if hasattr(app, "refresh_kind_styles"):
            app.refresh_kind_styles()
        self._fill_sidebar()

        self._note(
            f"Created “{kinds.label(key)}” and selected it. Choose its icon, "
            "or press Cancel to keep the default."
        )
        # The type exists and is selected, so the icon editor now acts on
        # the right thing.
        self._show_icon_editor(True)

    def _show_icon_editor(self, visible: bool) -> None:
        if visible and self.new_kind_row.get_visible():
            self._note("⚠  Finish adding the type first, or press Cancel.")
            return
        kind = self._selected_kind()
        self.icon_row.set_visible(visible)
        if not visible:
            self._say(self.fb_kind, "")
            return
        self._show_new_kind(False)
        self.icon_entry.set_text(kinds.icon(kind, self.settings))
        self.icon_entry.grab_focus()
        if kinds.icon_image_path(kind, self.settings) is not None:
            state = " It currently uses an image you uploaded."
        elif kinds.is_default_icon(kind, self.settings):
            state = " It is still on the default icon."
        else:
            state = ""
        self._say(
            self.fb_kind,
            f"Type an emoji or upload an image for “{kinds.label(kind)}”.{state}",
            "ok",
        )

    def _refresh_icon_button(self, kind: str) -> None:
        self.icon_btn.set_child(ui_icons.button_content(kind, self.settings))
        if kinds.icon_image_path(kind, self.settings) is not None:
            marker = " (your image)"
        elif kinds.is_default_icon(kind, self.settings):
            marker = " (default)"
        else:
            marker = ""
        self.icon_btn.set_tooltip_text(
            f"Icon for {kinds.label(kind)}{marker} — click to change"
        )

    def _upload_icon(self) -> None:
        kind = self._selected_kind()

        def chosen(path: str) -> None:
            stored, problem = kinds.set_icon_image(self.settings, kind, path)
            if problem is not None:
                self._say(self.fb_kind, problem, "error", self.icon_entry)
                self._note(f"⚠  {problem}")
                return

            ui_icons.forget(stored)
            self._after_icon_change(
                kind,
                f"“{kinds.label(kind)}” now uses {Path(path).name} as its "
                "icon. The file was copied in, so moving the original is "
                "fine.",
            )

        ui_files.open_file(
            self, f"Choose an icon for {kinds.label(kind)}", chosen,
            patterns=tuple(f"*{s}" for s in kinds.IMAGE_SUFFIXES),
            filter_name="Images",
        )

    def _after_icon_change(self, kind: str, message: str) -> None:
        """Refresh everywhere the icon appears and say what happened."""
        self._refresh_icon_button(kind)
        self._show_icon_editor(False)
        self._fill_sidebar()
        self._fill_list()
        app = self.get_application()
        if hasattr(app, "refresh_pickers"):
            app.refresh_pickers()
        self._note(message)

    def _save_icon(self, reset: bool = False) -> None:
        kind = self._selected_kind()
        value = "" if reset else self.icon_entry.get_text().strip()
        had_image = kinds.icon_image_path(kind, self.settings) is not None
        now = kinds.set_icon(self.settings, kind, value)

        if reset:
            message = (f"“{kinds.label(kind)}” is back to the default "
                       f"{now} icon.")
            if had_image:
                message += " The uploaded image was removed."
        else:
            message = f"“{kinds.label(kind)}” now shows {now}."
            if had_image:
                message += " The uploaded image was replaced."
        self._after_icon_change(kind, message)

    def _validate(self) -> dict:
        """Check the form and show inline feedback. Returns what it found."""
        if self._loading:
            return {}

        current_id = self.current.id if self.current else None
        key = self.f_key.get_text().strip()
        buf = self.f_body.get_buffer()
        body = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)

        found = {"clash": None, "key_ok": bool(key)}

        # --- search key -----------------------------------------------
        if not key:
            self._say(self.fb_key, "A search key is required.", "error",
                      self.f_key)
        else:
            clash = self.db.get_by_key(key)
            if clash is not None and clash.id != current_id:
                found["clash"] = clash
                self._say(
                    self.fb_key,
                    f"“{key}” already exists — {clash.display} "
                    f"({kinds.label(clash.kind)}). Saving will replace it.",
                    "error", self.f_key,
                )
            else:
                self._say(self.fb_key, "", entry=self.f_key)

        # --- content --------------------------------------------------
        if self._content_mode() == "image":
            self._say(self.fb_body, "" if self._pending_blob
                      else "No file chosen yet.", "error")
        elif not body.strip():
            self._say(self.fb_body, "Content is empty.", "error")
        else:
            same = self.db.find_by_body(body, exclude_id=current_id)
            if same is not None:
                self._say(
                    self.fb_body,
                    f"{same.key} already holds exactly this content.",
                    "warn",
                )
            else:
                self._say(self.fb_body, "")

        if found["clash"] is None and self._overwrite_armed is not None:
            self._disarm_overwrite()
        elif found["clash"] is not None and self._overwrite_armed not in (
            None, key
        ):
            self._disarm_overwrite()
        return found

    def _on_kind_changed(self, *_args) -> None:
        kind = self._selected_kind()
        if hasattr(self, "icon_btn"):
            self._refresh_icon_button(kind)
        # A type suggests a starting point; it does not decide. Any entry
        # of any type may hold text or an image.
        if hasattr(self, "mode_row") and not self.current \
                and not self._pending_blob \
                and not self._body_text().strip():
            self._set_mode("image" if kinds.is_binary(kind) else "text")
        self.exec_row.set_visible(kind == "command")

    def _note_text(self) -> str:
        buf = self.f_note.get_buffer()
        return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)

    def _split_mode_name(self) -> str:
        return ("line", "paragraph", "sentence")[
            min(self.split_mode.get_selected(), 2)]

    def _on_split_changed(self) -> None:
        """Say how many parts this content will actually make.

        Without this the only way to find out is to pick the entry and
        count what comes out, and a wrapped paragraph that looks like
        ten lines is one.
        """
        from .queue import split_parts

        self._refresh_gutter()
        on = self.queue_check.get_active()
        self.split_mode.set_sensitive(on)
        if not on:
            self.split_count.set_text("")
        else:
            parts = split_parts(self._body_text(), self._split_mode_name())
            if len(parts) < 2:
                self.split_count.set_text(
                    "⚠ only one part — nothing to hand over")
                self.split_count.add_css_class("status-warn")
            else:
                self.split_count.set_text(f"{len(parts)} parts")
                self.split_count.remove_css_class("status-warn")
        self._validate()

    def _display_rows(self, line: int) -> int:
        """How many rows on screen one line of the buffer takes up.

        Asked of the view rather than worked out from character counts,
        because only the view knows where it wrapped.
        """
        buf = self.f_body.get_buffer()
        if line >= buf.get_line_count():
            return 1
        here = buf.get_iter_at_line(line)[1]
        rows = 1
        while True:
            moved = self.f_body.forward_display_line(here)
            if not moved or here.get_line() != line or here.is_end():
                break
            rows += 1
            if rows > 400:                 # a runaway line; stop counting
                break
        return rows

    def _refresh_gutter(self) -> None:
        """Number the lines that will be copied. Blank lines get a dot, and a
        wrapped line keeps one number.
        """
        if not hasattr(self, "line_gutter"):
            return
        buf = self.f_body.get_buffer()
        text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        lines = text.split("\n")

        marks: list[str] = []
        part = 0
        for number, line in enumerate(lines):
            if line.strip():
                part += 1
                marks.append(str(part))
            else:
                marks.append("·")
            # Rows the wrap added carry no number of their own.
            marks.extend([""] * (self._display_rows(number) - 1))

        self.line_gutter.get_buffer().set_text("\n".join(marks))
        # Wide enough for the biggest number, and no wider.
        self.line_gutter.set_size_request(
            max(26, 10 + 9 * len(str(max(part, 1)))), -1)

    def _gutter_tick(self, _widget, _clock) -> bool:
        """Catch wrapping changes the buffer never hears about.

        Resizing the window rewraps every line without touching the
        text, so there is no "changed" to listen for. The width is
        cheap to read, and the numbers are only redrawn when it moves.
        """
        width = self.f_body.get_width()
        if width != getattr(self, "_gutter_width", None):
            self._gutter_width = width
            self._refresh_gutter()
        return True        # GLib.SOURCE_CONTINUE

    def _body_text(self) -> str:
        buf = self.f_body.get_buffer()
        return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)

    def _content_mode(self) -> str:
        return "image" if self.mode_image_btn.get_active() else "text"

    def _set_mode(self, mode: str) -> None:
        """Switch between typing and picking a file."""
        was = self._loading
        self._loading = True
        self.mode_text_btn.set_active(mode == "text")
        self.mode_image_btn.set_active(mode == "image")
        self.content_stack.set_visible_child_name(mode)
        self._show_image_preview()
        self._loading = was

    def _on_mode_toggled(self, button, mode: str) -> None:
        if not button.get_active():
            # One of the two is always on.
            other = self.mode_image_btn if mode == "text" \
                else self.mode_text_btn
            if not other.get_active():
                button.set_active(True)
            return
        if self._loading:
            self._set_mode(mode)
            return

        # An entry holds text or a file, so switching clears the other one.
        dropped = None
        if mode == "text" and self._pending_blob:
            dropped = self._pending_name or "The file"
            self._pending_blob = None
            self._pending_mime = None
            self._pending_name = None
        elif mode == "image" and self._body_text().strip():
            dropped = "text"
            self.f_body.get_buffer().set_text("")

        self._set_mode(mode)
        self._validate()
        if dropped == "text":
            self._note("Text cleared — an entry holds either text or a "
                       "file, not both.", "info")
        elif dropped:
            self._note(f"{dropped} removed — an entry holds either text "
                       "or a file, not both.", "info")

    def _clear_editor(self) -> None:
        self._loading = True
        self.f_key.set_text("")
        self.f_note.get_buffer().set_text("")
        self.f_tags.set_text("")
        self.f_body.get_buffer().set_text("")
        self._rebuild_kind_choices(select=self._first_kind())
        self.f_exec.set_active(False)
        self.queue_check.set_active(False)
        self.split_mode.set_selected(0)
        self._on_split_changed()
        self._pending_blob = None
        self._pending_mime = None
        self._pending_name = None
        self._set_mode("text")
        self.f_picture.set_paintable(None)
        self.f_image_note.set_text("No file chosen")
        self.meta_note.set_text("")
        if hasattr(self, "unsaved_bar"):
            self.unsaved_bar.set_visible(False)
        self._disarm_overwrite()
        for widget, entry in ((self.fb_key, self.f_key),
                              (self.fb_body, None)):
            self._say(widget, "", entry=entry)
        self._disarm_delete()
        self._loading = False
        self._on_kind_changed()

    def load_entry(self, entry: Entry) -> None:
        self.current = entry
        self._loading = True
        self.f_key.set_text(entry.key)
        self.f_note.get_buffer().set_text(entry.note)
        self.f_tags.set_text(entry.tags)
        self.f_body.get_buffer().set_text(entry.body)
        self._rebuild_kind_choices(select=entry.kind)
        self.f_exec.set_active(entry.exec_ok)
        self.queue_check.set_active(entry.queued)
        self.split_mode.set_selected(
            {"line": 0, "paragraph": 1, "sentence": 2}.get(
                entry.split or "line", 0))
        self._on_split_changed()
        self._pending_blob = entry.blob
        self._pending_mime = entry.mime
        self._pending_name = entry.key
        self._set_mode("image" if entry.blob else "text")
        self._pending_mime = entry.mime
        self._show_image_preview()

        bits = []
        if entry.created_text():
            bits.append(f"Created {entry.created_text()}")
        bits.append(f"Used {entry.uses} time(s)")
        if entry.last_used:
            bits.append(f"last {entry.used_text()}")
        if entry.pack:
            bits.append(f"from pack “{entry.pack}”")
        self.meta_note.set_text("   ·   ".join(bits))

        self._disarm_delete()
        self._disarm_overwrite()
        self._loading = False
        self._on_kind_changed()
        self._validate()

    def _first_kind(self) -> str:
        """The type a new entry starts on: whichever comes first.

        Never a name made up on the spot. Command is there on a fresh
        install and cannot be deleted, so the list is never empty.
        """
        known = kinds.all_kinds(self.settings, list(self.db.kind_counts()))
        return known[0] if known else kinds.RUNNABLE

    def new_entry(self) -> None:
        kind = (self.section[1] if self.section[0] == "kind"
                else self._first_kind())
        self.current = None
        self._show_view("editor")
        self._clear_editor()
        self._rebuild_kind_choices(select=kind)
        self._on_kind_changed()
        self.f_key.grab_focus()
        self._note("New entry — give it a search key and save.")

    def _collect(self) -> Entry | None:
        key = self.f_key.get_text().strip()
        if not key:
            self._note("⚠  A search key is required.")
            self.f_key.grab_focus()
            return None

        # Entries from a pack keep the pack prefix on their key, so put it
        # back if it was removed.
        owner = getattr(self.current, "pack", None) if self.current else None
        if owner:
            prefix = f"{owner}/"
            if not key.startswith(prefix):
                key = prefix + key.lstrip("/")
                self.f_key.set_text(key)
                self._note(f"“{prefix}” stays in front — it is what keeps "
                           f"this apart from your own entries.", "info")

        kind = self._selected_kind()
        buf = self.f_body.get_buffer()
        body = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)

        if not self._selected_kind():
            self._note("⚠  Make a type first — press ＋ beside Type, or "
                       "“New type” on the left.")
            return None
        if self._content_mode() == "image" and not self._pending_blob:
            self._note("⚠  Choose a file, or switch to Text.")
            return None
        if self._content_mode() == "text" and not body.strip():
            self._note("⚠  Content is empty.")
            return None

        entry = self.current or Entry()
        clash = self.db.get_by_key(key)
        if clash is not None and clash.id != entry.id:
            if self._overwrite_armed != key:
                self._arm_overwrite(key, clash)
                return None
            # Confirmed: write into the entry that already owns this key.
            self._disarm_overwrite()
            entry.id = clash.id
            entry.created = clash.created
            self.current = entry
        elif self._overwrite_armed is not None:
            self._disarm_overwrite()

        entry.key = key
        entry.kind = kind
        entry.note = self._note_text().strip()
        entry.tags = self.f_tags.get_text().strip()
        entry.exec_ok = bool(self.f_exec.get_active()) and kind == "command"
        # A file has no lines to hand over one at a time.
        entry.queued = (bool(self.queue_check.get_active())
                        and not self._pending_blob)
        entry.split = self._split_mode_name()

        if self._content_mode() == "image":
            entry.blob = self._pending_blob
            entry.mime = self._pending_mime or "image/png"
            entry.body = ""
        else:
            entry.body = body
            entry.blob = None
            entry.mime = None
        return entry

    def save_current(self) -> None:
        entry = self._collect()
        if entry is None:
            return
        is_new = entry.id is None
        self.db.save(entry)
        self.current = entry
        self.reload(select_key=entry.key)
        self._note(f"{'Added' if is_new else 'Saved'} {entry.display}")

    def duplicate_current(self) -> None:
        entry = self._collect()
        if entry is None:
            return
        # Everything comes across, so a new field is copied without anyone
        # having to remember this line. Only what belongs to the original
        # is reset, and permission to run is never duplicated.
        copy_entry = replace(
            entry, id=None, key=self.db.unique_key(entry.key),
            exec_ok=False, uses=0, last_used=0, created=0,
        )
        self.db.save(copy_entry)
        self.reload(select_key=copy_entry.key)
        self._note(f"Duplicated as {copy_entry.key}")

    def delete_current(self) -> None:
        if self.current is None or self.current.id is None:
            self._note("Nothing to delete.")
            return
        if not self._delete_armed:
            self._delete_armed = True
            self.delete_btn.set_label("Really delete?")
            self._note("Click Delete again to confirm.")
            return
        name = self.current.display
        self.db.delete(self.current.id)
        self.current = None
        self._disarm_delete()
        self.reload()
        self._note(f"Deleted {name}")

    def _arm_overwrite(self, key: str, clash: Entry) -> None:
        """Turn Save itself into an unmistakable overwrite confirmation."""
        self._overwrite_armed = key
        self.save_btn.set_label("Confirm overwrite")
        self.save_btn.remove_css_class("suggested-action")
        self.save_btn.add_css_class("destructive-action")
        self.save_btn.set_tooltip_text(
            f"Replaces the existing entry “{clash.display}”"
        )

        self.overwrite_banner.set_markup(
            "<b>⚠  This will overwrite an existing entry.</b>\n"
            f"“{key}” already belongs to <b>{GLib.markup_escape_text(clash.display)}</b> "
            f"({kinds.label(clash.kind)}). Pressing "
            "<b>Confirm overwrite</b> replaces its content, label, type and "
            "keywords with what is on this form. The old content cannot be "
            "recovered.\n"
            "To keep both, change the search key instead."
        )
        self.overwrite_banner.set_visible(True)

        self._say(
            self.fb_key,
            f"“{key}” already exists — {clash.display} "
            f"({kinds.label(clash.kind)}).",
            "error", self.f_key,
        )
        self._note(
            f"⚠  “{key}” exists. Press “Confirm overwrite” to replace "
            f"{clash.display}, or change the key to keep both."
        )

    def _disarm_overwrite(self) -> None:
        self._overwrite_armed = None
        if not hasattr(self, "save_btn"):
            return
        self.save_btn.set_label("Save")
        self.save_btn.remove_css_class("destructive-action")
        self.save_btn.add_css_class("suggested-action")
        self.save_btn.set_tooltip_text(None)
        self.overwrite_banner.set_visible(False)

    def _disarm_delete(self) -> None:
        self._delete_armed = False
        self.delete_btn.set_label("Delete")

    def _show_image_preview(self) -> None:
        if not self._pending_blob:
            self.f_picture.set_paintable(None)
            self.f_picture.set_visible(False)
            self.picture_empty.set_visible(True)
            self.picture_empty.set_text(
                "Drag a file here,\nor press “Choose file…” below"
            )
            self.f_image_note.set_text("No file chosen")
            return

        mime = self._pending_mime or ""
        if not mime.startswith("image/"):
            # Nothing to draw, so say what is held instead.
            self.f_picture.set_paintable(None)
            self.f_picture.set_visible(False)
            self.picture_empty.set_visible(True)
            self.picture_empty.set_text(
                f"{self._pending_name or 'File'}\n{mime or 'unknown type'}"
            )
            self.f_image_note.set_text(
                f"{mime or 'file'} · {format_size(len(self._pending_blob))}"
            )
            return

        self.f_picture.set_visible(True)
        self.picture_empty.set_visible(False)
        try:
            texture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(self._pending_blob))
            self.f_picture.set_paintable(texture)
        except GLib.Error:
            self.f_picture.set_paintable(None)
        self.f_image_note.set_text(
            f"{self._pending_mime or 'image'} · "
            f"{format_size(len(self._pending_blob))}"
        )

    def _accept_drops(self, widget, text_view) -> None:
        """Accept dropped files and text. A dropped file is always loaded as a
        file.
        """
        drop = Gtk.DropTarget.new(type=GObject.TYPE_NONE,
                                  actions=Gdk.DragAction.COPY)
        drop.set_gtypes([Gio.File, GObject.TYPE_STRING])

        def on_drop(_target, value, _x, _y):
            if isinstance(value, Gio.File):
                path = value.get_path()
                if not path:
                    self._note("⚠  That file is not on this machine.")
                    return False
                return self._load_file(path)

            text = str(value or "")
            if not text.strip():
                return False
            if text.startswith("file://"):
                # Some apps hand a dragged file over as a URI string.
                dropped = Gio.File.new_for_uri(text.strip().splitlines()[0])
                path = dropped.get_path()
                if path:
                    return self._load_file(path)
            if text_view is None:
                self._note("⚠  Drop a file here — text goes on the Text side.")
                return False
            self.mode_text_btn.set_active(True)
            text_view.get_buffer().set_text(text)
            self._validate()
            self._note(f"Dropped in {len(text)} characters of text.")
            return True

        drop.connect("drop", on_drop)
        widget.add_controller(drop)

    def _load_file(self, path: str) -> bool:
        """Put a file in the editor. Used by the chooser and by a drop."""
        try:
            blob = Path(path).read_bytes()
        except OSError as exc:
            self._note(f"⚠  {exc}")
            return False
        if len(blob) > MAX_FILE_BYTES:
            self._note(f"⚠  {Path(path).name} is "
                       f"{format_size(len(blob))}; the limit is "
                       f"{format_size(MAX_FILE_BYTES)}.")
            return False

        had_text = bool(self._body_text().strip())
        # Switching first, so a drop onto the text side moves to the file
        # side and clears the text through the same path a click does.
        self.mode_image_btn.set_active(True)
        self._pending_blob = blob
        self._pending_mime = (mimetypes.guess_type(path)[0]
                              or "application/octet-stream")
        self._pending_name = Path(path).name
        if had_text:
            self.f_body.get_buffer().set_text("")
        if not self.f_key.get_text().strip():
            self.f_key.set_text(Path(path).stem)
        self._show_image_preview()
        self._validate()
        said = f"Loaded {Path(path).name}"
        if had_text:
            said += " — the text it replaced was cleared"
        self._note(said)
        return True
