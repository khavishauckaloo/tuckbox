"""Ticking several rows and deleting them.

Part of ManagerWindow, kept here so no one file holds the whole window.
"""

from __future__ import annotations


import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import (  # noqa: E402
    GLib, Gtk,
)

from . import (  # noqa: E402
    kinds,
)

MAX_FILE_BYTES = 20 * 1024 * 1024


class SelectionMixin:
    def _build_selection_bar(self) -> Gtk.Widget:
        self.selection_bar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                                     spacing=10)
        self.selection_bar.add_css_class("selection-bar")

        self.selection_label = self._bar_label()
        self.selection_bar.append(self.selection_label)

        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        all_btn = self._bar_button("Select all")
        all_btn.set_tooltip_text("Every entry here, and every type")
        all_btn.connect("clicked", lambda *_: self._select_all())
        buttons.append(all_btn)

        none_btn = self._bar_button("Clear")
        none_btn.connect("clicked", lambda *_: self._select_none())
        buttons.append(none_btn)

        self.bulk_delete_btn = self._bar_button("Delete", destructive=True)
        self.bulk_delete_btn.connect("clicked", lambda *_: self._bulk_delete())
        buttons.append(self.bulk_delete_btn)

        cancel = self._bar_button("Cancel")
        cancel.connect("clicked",
                       lambda *_: self._end_picking("Nothing was deleted."))
        buttons.append(cancel)

        self.selection_bar.append(buttons)
        self.selection_bar.set_visible(False)
        return self.selection_bar

    def _start_entry_picking(self) -> None:
        if self._delete_mode == "entries":
            self._end_picking("Nothing was deleted.")
            return
        self._enter_picking("entries")

    def _start_pack_picking(self) -> None:
        if self._delete_mode == "packs":
            self._end_picking("Nothing was deleted.")
            return
        if not self.db.packs():
            self._note("⚠  There are no packs to delete. Packs appear "
                       "here once you import one.")
            return
        self._enter_picking("packs")

    def _start_type_picking(self) -> None:
        if self._delete_mode == "types":
            self._end_picking("Nothing was deleted.")
            return
        self._enter_picking("types")

    def _enter_picking(self, mode: str) -> None:
        self._delete_mode = mode
        self._bulk_armed = False
        self._pending_delete = None
        self.bulk_delete_btn.get_child().set_text("Delete")
        self.selection_bar.set_visible(True)
        self.type_delete_bar.set_visible(False)
        self.count_label.set_visible(False)
        # While one deletion is being set up, neither starting button is
        # offered: the bar below carries Cancel, and the other job must
        # not be startable halfway through this one.
        self.select_btn.set_visible(False)
        self.sidebar_delete.set_visible(False)
        self.sidebar_packs.set_visible(False)

        from_sidebar = mode in ("types", "packs")
        wanted = {"types": "kind", "packs": "pack"}.get(mode)

        self._loading = True
        self.entry_list.set_selection_mode(
            Gtk.SelectionMode.MULTIPLE if mode == "entries"
            else Gtk.SelectionMode.NONE
        )
        self.sidebar.set_selection_mode(
            Gtk.SelectionMode.MULTIPLE if from_sidebar
            else Gtk.SelectionMode.NONE
        )
        self._set_sidebar_selectable(wanted)
        self._loading = False

        if wanted is not None and self.section[0] == wanted:
            # Whatever is already open is almost always the one meant.
            self._loading = True
            self._select_sidebar_row(self.section)
            self._loading = False
        self._update_selection_count()
        if mode == "entries":
            self._note("Pick entries on the right. Click one again to "
                       "take it back off the list.", "info")
        elif mode == "packs":
            self._note("Pick packs on the left. Click one again to take "
                       "it back off the list.", "info")
        else:
            self._note("Pick types on the left. Click one again to take "
                       "it back off the list.", "info")

    def _set_sidebar_selectable(self, wanted: str | None) -> None:
        """Only the rows being picked from may be ticked.

        `wanted` is the section kind on offer — "kind" while types are
        being picked, "pack" while packs are — or None to go back to
        ordinary navigation, where every row is clickable again.
        """
        row = self.sidebar.get_first_child()
        while row is not None:
            section = getattr(row, "section", None)
            if section is not None and section[0] != "header":
                allowed = True if wanted is None else section[0] == wanted
                if allowed and wanted == "kind":
                    # Ticking a type that cannot go would only lead to
                    # a refusal after the fact.
                    allowed = not kinds.is_protected(section[1] or "")
                row.set_selectable(allowed)
            row = row.get_next_sibling()

    def _end_picking(self, said: str | None = None,
                     level: str | None = "info") -> None:
        self._delete_mode = None
        self._bulk_armed = False
        self._pending_delete = None
        self.bulk_delete_btn.get_child().set_text("Delete")
        self.selection_bar.set_visible(False)
        self.type_delete_bar.set_visible(False)
        self.count_label.set_visible(True)
        self.select_btn.set_visible(True)
        self.sidebar_delete.set_visible(True)
        self.sidebar_packs.set_visible(bool(self.db.packs()))

        self._loading = True
        self.entry_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.sidebar.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._set_sidebar_selectable(None)
        self._loading = False

        self._select_sidebar_row(self.section)
        self._fill_list()
        if said:
            self._note(said, level)

    def _picking(self) -> bool:
        return self._delete_mode is not None

    def _refuse_other_list(self) -> None:
        """Explain why a click in the locked list did nothing."""
        busy = self._MODE_WORDS.get(self._delete_mode or "", "something")
        self._note(f"⚠  You are deleting {busy}. Finish or cancel that "
                   f"first, then something else can be picked.")

    def _selected_entries(self) -> list:
        if self._delete_mode in ("types", "packs"):
            return []
        return [row.entry for row in self.entry_list.get_selected_rows()
                if getattr(row, "entry", None) is not None]

    def _selected_kinds(self) -> list[str]:
        if self._delete_mode != "types":
            return []
        out = []
        for row in self.sidebar.get_selected_rows():
            section = getattr(row, "section", None)
            if section is not None and section[0] == "kind":
                out.append(section[1])
        return out

    def _selected_packs(self) -> list[str]:
        if self._delete_mode != "packs":
            return []
        out = []
        for row in self.sidebar.get_selected_rows():
            section = getattr(row, "section", None)
            if section is not None and section[0] == "pack":
                out.append(section[1])
        return out

    def _pack_summary(self) -> str:
        chosen = self._selected_packs()
        if not chosen:
            return ""
        inside = sum(1 for e in self.db.all_entries() if e.pack in set(chosen))
        said = f"{len(chosen)} pack{'' if len(chosen) == 1 else 's'} picked"
        if inside:
            said += (f", holding {inside} "
                     f"entr{'y' if inside == 1 else 'ies'}")
        return said

    def _selection_summary(self) -> str:
        if self._delete_mode == "packs":
            return self._pack_summary()
        if self._delete_mode == "types":
            return self._type_summary()
        entries = len(self._selected_entries())
        return (f"{entries} entr{'y' if entries == 1 else 'ies'} picked"
                if entries else "")

    def _type_summary(self) -> str:
        types = len(self._selected_kinds())
        if types:
            counts = self.db.kind_counts()
            inside = sum(counts.get(k, 0) for k in self._selected_kinds())
            said = f"{types} type{'' if types == 1 else 's'} picked"
            if inside:
                said += (f", holding {inside} "
                         f"entr{'y' if inside == 1 else 'ies'}")
            return said
        return ""

    def _update_selection_count(self) -> None:
        picked = self._selection_summary()
        nothing = {
            "types": "No types picked yet",
            "packs": "No packs picked yet",
        }.get(self._delete_mode, "No entries picked yet")
        self.selection_label.set_text(picked or nothing)
        self.bulk_delete_btn.set_sensitive(bool(picked))
        # A confirmation only covers what was picked when it was asked
        # for. Change the selection and it has to be asked again.
        if self._bulk_armed:
            self._bulk_armed = False
            self.bulk_delete_btn.get_child().set_text("Delete")

    def _on_selection_changed(self) -> None:
        if self._loading or not self._picking():
            return
        self._update_selection_count()

    def _select_all(self) -> None:
        """Take everything in the list this deletion is about."""
        self._loading = True
        if self._delete_mode in ("types", "packs"):
            # select_all takes every selectable row, and only the rows
            # of this mode were left selectable, so packs do not drag
            # types along with them.
            self.sidebar.select_all()
        else:
            self.entry_list.select_all()
        self._loading = False
        self._update_selection_count()
        summary = self._selection_summary()
        self._note(summary.capitalize() + "." if summary
                   else "There is nothing to select.", "info")

    def _select_none(self) -> None:
        self._loading = True
        if self._delete_mode in ("types", "packs"):
            self.sidebar.unselect_all()
        else:
            self.entry_list.unselect_all()
        self._loading = False
        self._update_selection_count()

    def _bulk_delete(self) -> None:
        if not self._picking():
            return
        packs = self._selected_packs()
        if packs:
            self._confirm_pack_delete(packs)
            return

        doomed = self._selected_kinds()
        if doomed:
            self._ask_delete([], doomed)
            return

        if self._delete_mode == "packs":
            self._note("⚠  Pick at least one pack first.")
            return

        entries = self._selected_entries()
        if not entries:
            self._note("⚠  Pick at least one entry first.")
            return

        count = len(entries)
        word = "entry" if count == 1 else "entries"
        if not self._bulk_armed:
            self._bulk_armed = True
            self.bulk_delete_btn.get_child().set_text(f"Confirm — {count}")
            names = ", ".join(e.display for e in entries[:3])
            if count > 3:
                names += f" and {count - 3} more"
            self._note(
                f"⚠  About to delete {count} {word}: {names}. Press Confirm, "
                "or Cancel to keep them."
            )
            return

        removed = self.db.delete_many([e.id for e in entries if e.id])
        self._finish_delete(f"Deleted {removed} {word}.")

    def _build_type_delete_bar(self) -> Gtk.Widget:
        self.type_delete_bar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                                       spacing=10)
        self.type_delete_bar.add_css_class("selection-bar")
        self.type_delete_bar.add_css_class("danger-strip")

        self.type_delete_label = self._bar_label()
        self.type_delete_label.set_use_markup(True)
        self.type_delete_bar.append(self.type_delete_label)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        self.keep_entries_btn = self._bar_button("Keep entries")
        self.keep_entries_btn.connect(
            "clicked", lambda *_: self._run_delete(with_entries=False)
        )
        row.append(self.keep_entries_btn)

        self.purge_type_btn = self._bar_button("Delete everything",
                                               destructive=True)
        self.purge_type_btn.connect(
            "clicked", lambda *_: self._run_delete(with_entries=True)
        )
        row.append(self.purge_type_btn)

        cancel = self._bar_button("Cancel")
        cancel.connect("clicked", lambda *_: self._hide_type_delete())
        row.append(cancel)

        self.type_delete_bar.append(row)
        self.type_delete_bar.set_visible(False)
        return self.type_delete_bar

    def _hide_type_delete(self) -> None:
        self.type_delete_bar.set_visible(False)
        self._pending_delete = None
        self._note("Nothing was deleted.", "info")

    def _ask_delete(self, entries: list, doomed: list[str]) -> None:
        """Spell out exactly what is about to go, then wait."""
        # Command is what makes an entry runnable and what the terminal
        # helper looks in, so it is quietly dropped from the list rather
        # than failing later with everything half-done.
        protected = [k for k in doomed if kinds.is_protected(k)]
        doomed = [k for k in doomed if not kinds.is_protected(k)]
        if protected:
            names = ", ".join(f"“{kinds.label(k)}”" for k in protected)
            if not doomed:
                self._note(
                    f"⚠  {names} cannot be deleted — it is what lets an "
                    f"entry be run in a terminal, and what `tuckbox ?key` "
                    f"looks in.", "warn")
                self._end_picking()
                return
            self._note(f"{names} was left alone — it cannot be deleted.",
                       "info")

        counts = self.db.kind_counts()
        held = sum(counts.get(k, 0) for k in doomed)
        self._pending_delete = (entries, doomed)

        plural = "" if len(doomed) == 1 else "s"
        lines = [f"<b>Delete {len(doomed)} type{plural}?</b>"]
        for kind in doomed:
            inside = counts.get(kind, 0)
            name = GLib.markup_escape_text(kinds.label(kind))
            lines.append(
                f"  • {name} — "
                + (f"{inside} entr{'y' if inside == 1 else 'ies'}"
                   if inside else "no entries")
            )

        if held:
            home = self._rehome_target(doomed)
            where = GLib.markup_escape_text(kinds.label(home))
            if home in doomed:
                where += ", which comes back to hold them"
            lines.append(
                f"{held} entr{'y' if held == 1 else 'ies'} in total. Keep "
                f"them and they move to {where}, or delete them along with "
                f"the type{plural}."
            )
        else:
            lines.append(f"The type{plural} hold nothing, so nothing else "
                         "is affected.")

        self.type_delete_label.set_markup("\n".join(lines))
        self.keep_entries_btn.set_visible(bool(held))
        self.keep_entries_btn.get_child().set_text(
            f"Keep {held} entr{'y' if held == 1 else 'ies'}"
        )
        self.purge_type_btn.get_child().set_text(
            f"Delete {'all' if held else f'the type{plural}'}"
            + (f" ({held})" if held else "")
        )
        self.type_delete_bar.set_visible(True)
        self._note("⚠  Confirm what should happen to the entries inside.")

    def _rehome_target(self, doomed: list[str]) -> str:
        """Where orphaned entries land when a type goes but they stay.

        Whatever is picked has to be a type that exists, or the entries
        land in one Tuckbox just invented — which is how a stray "Text"
        used to turn up in a library that never had one. Command cannot
        be deleted, so it is always a real answer.
        """
        known = kinds.all_kinds(self.settings, list(self.db.kind_counts()))
        for candidate in known:
            if candidate not in doomed:
                return candidate
        return kinds.RUNNABLE

    def _run_delete(self, with_entries: bool) -> None:
        if self._pending_delete is None:
            return
        entries, doomed = self._pending_delete
        self._pending_delete = None

        target = self._rehome_target(doomed)
        gone = self.db.delete_many([e.id for e in entries if e.id])
        moved = 0
        for kind in doomed:
            if with_entries:
                gone += self.db.delete_by_kind(kind)
            else:
                moved += self.db.reassign_kind(kind, target)
            kinds.remove(self.settings, kind)
            kinds.clear_icon_image(self.settings, kind)

        if not with_entries and moved:
            # The entries landed somewhere, so that type has to exist.
            kinds.restore(self.settings, target)

        names = ", ".join(f"“{kinds.label(k)}”" for k in doomed[:2])
        if len(doomed) > 2:
            names += f" and {len(doomed) - 2} more"
        said = (f"Deleted {len(doomed)} "
                f"type{'' if len(doomed) == 1 else 's'} ({names})")
        if moved:
            said += (f"; {moved} entr{'y' if moved == 1 else 'ies'} moved to "
                     f"{kinds.label(target)}")
        if gone:
            said += f" and {gone} entr{'y' if gone == 1 else 'ies'}"
        self.type_delete_bar.set_visible(False)

        app = self.get_application()
        if hasattr(app, "refresh_kind_styles"):
            app.refresh_kind_styles()
        if self.section[0] == "kind" and self.section[1] in doomed:
            self._goto_section(("all", None))
        self._finish_delete(said + ".")

    def _confirm_pack_delete(self, packs: list[str]) -> None:
        """Deleting a pack takes its entries with it, so it asks twice.

        The first press says exactly what is about to go; the second one
        does it. Same two-step as deleting entries, because the damage
        is the same kind — only larger.
        """
        inside = [e for e in self.db.all_entries() if e.pack in set(packs)]
        count = len(inside)
        named = ", ".join(packs[:3])
        if len(packs) > 3:
            named += f" and {len(packs) - 3} more"

        if not self._bulk_armed:
            self._bulk_armed = True
            self.bulk_delete_btn.get_child().set_text(
                f"Confirm — {len(packs)}")
            self._note(
                f"⚠  About to delete {named}, and the {count} "
                f"entr{'y' if count == 1 else 'ies'} that came with "
                f"{'it' if len(packs) == 1 else 'them'}. Press Confirm, "
                "or Cancel to keep everything."
            )
            return

        removed = 0
        failed = []
        for pack in packs:
            try:
                removed += self.db.delete_pack(pack)
            except Exception as exc:          # a locked or broken database
                failed.append(f"{pack} ({exc})")

        if failed:
            self._end_picking()
            self.reload()
            self._note("⚠  Could not delete " + ", ".join(failed), "warn")
            return

        word = "entry" if removed == 1 else "entries"
        self._finish_delete(
            f"Deleted {len(packs)} pack{'' if len(packs) == 1 else 's'} "
            f"and {removed} {word}."
        )

    def _finish_delete(self, said: str) -> None:
        """Common tail: drop out of select mode and put everything back."""
        self.current = None
        self._clear_editor()
        self._end_picking()
        self.reload()
        self._note(said)
