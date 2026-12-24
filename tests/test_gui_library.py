"""The library window: editing, deleting and preferences."""

import unittest
from unittest import mock

from support import Gdk, GuiSandbox, spin

from tuckbox import clipboard, config, kinds, packs, shortcuts, updates


class Library(GuiSandbox):
    def setUp(self):
        super().setUp()
        self.app.show_manager()
        self.window = self.app._manager
        spin()

    def body(self, text):
        self.window.f_body.get_buffer().set_text(text)

    def fill(self, key, body):
        self.window.new_entry()
        self.window.f_key.set_text(key)
        self.body(body)


class Editing(Library):
    def test_adding_duplicating_and_deleting(self):
        self.fill("ports", "ss -l")
        self.window.save_current()
        self.assertEqual(self.db.get_by_key("ports").body, "ss -l")
        self.window.duplicate_current()
        self.assertEqual(len(self.db.all_entries()), 2)
        self.window.reveal_entry("ports")
        self.window.delete_current()
        self.assertIsNotNone(self.db.get_by_key("ports"))
        self.window.delete_current()
        self.assertIsNone(self.db.get_by_key("ports"))
        self.window.current = None
        self.window.delete_current()

    def test_missing_fields_are_refused(self):
        self.window.new_entry()
        self.window.save_current()
        self.window.f_key.set_text("k")
        self.window.save_current()
        self.assertEqual(self.db.all_entries(), [])

    def test_overwriting_needs_a_second_press(self):
        self.add("a", "old")
        self.fill("a", "new")
        self.window.save_current()
        self.assertEqual(self.db.get_by_key("a").body, "old")
        self.window.save_current()
        self.assertEqual(self.db.get_by_key("a").body, "new")

    def test_unsaved_work_is_guarded(self):
        self.add("a", "old")
        self.window.reload()
        self.window.reveal_entry("a")
        self.body("changed")
        moved = []
        self.window._guard(lambda: moved.append(1))
        self.assertTrue(self.window.unsaved_bar.get_visible())
        self.window._resolve_unsaved("stay")
        self.window._guard(lambda: moved.append(2))
        self.window._resolve_unsaved("save")
        self.assertEqual(self.db.get_by_key("a").body, "changed")
        self.body("again")
        self.window._guard(lambda: moved.append(3))
        self.window._resolve_unsaved("discard")
        self.assertEqual(moved, [2, 3])

    def test_new_types(self):
        self.window._show_new_kind(True)
        self.window.new_kind_entry.set_text("Servers")
        self.window._check_new_kind()
        self.window._add_kind()
        self.assertIn("Servers", kinds.all_kinds(self.window.settings))
        self.window._show_icon_editor(True)
        self.window._save_icon()
        self.window._save_icon(reset=True)

    def test_files_and_parts(self):
        note = self.tmp / "note.txt"
        note.write_text("line one\n\nline two", "utf-8")
        picture = self.tmp / "p.png"
        picture.write_bytes(b"\x89PNG")
        self.window.new_entry()
        self.window._load_file(str(note))
        self.window.queue_check.set_active(True)
        self.window._on_split_changed()
        self.window._refresh_gutter()
        self.window._load_file(str(picture))
        self.assertEqual(self.window._content_mode(), "image")
        self.window.f_key.set_text("logo")
        self.window.save_current()
        self.assertEqual(self.db.get_by_key("logo").blob, b"\x89PNG")
        self.window._set_mode("text")
        self.window._load_file(str(self.tmp / "missing"))

    def test_searching_and_sorting(self):
        self.add("alpha")
        self.add("beta")
        self.window.reload()
        self.window.filter_entry.set_text("alp")
        self.window._on_filter_changed()
        self.assertEqual(len(self.window._rows), 1)
        self.window._on_scopes_saved(("key",))
        self.window._on_sort_changed()
        self.window._start_new_type()


class Deleting(Library):
    def test_entries_need_confirming(self):
        for key in ("a", "b"):
            self.add(key)
        self.window.reload()
        self.window._start_entry_picking()
        self.window._select_all()
        self.window._bulk_delete()
        self.assertEqual(len(self.db.all_entries()), 2)
        self.window._bulk_delete()
        self.assertEqual(self.db.all_entries(), [])

    def test_changing_the_selection_asks_again(self):
        for key in ("a", "b", "c"):
            self.add(key)
        self.window.reload()
        self.window._start_entry_picking()
        self.window._select_none()
        self.assertFalse(self.window.bulk_delete_btn.get_sensitive())
        self.window.entry_list.select_row(self.window._rows[0])
        self.window._on_selection_changed()
        self.window._bulk_delete()          # "Confirm - 1"
        self.window._select_all()           # now three
        self.window._bulk_delete()          # must only ask
        self.assertEqual(len(self.db.all_entries()), 3)

    def test_a_second_press_backs_out(self):
        self.window._start_entry_picking()
        self.window._start_entry_picking()
        self.assertFalse(self.window._picking())
        self.window._start_type_picking()
        self.window._start_type_picking()
        self.window._start_pack_picking()
        self.assertFalse(self.window._picking())

    def test_types_keeping_or_removing_their_entries(self):
        for name, keep in (("keepme", True), ("dropme", False)):
            kinds.add_custom(self.window.settings, name)
            self.add(name, kind=name)
            self.window.reload()
            self.window._start_type_picking()
            self.window._ask_delete([], [name])
            self.window._run_delete(with_entries=not keep)
        self.assertEqual(self.db.get_by_key("keepme").kind, "command")
        self.assertIsNone(self.db.get_by_key("dropme"))
        self.window._ask_delete([], ["command"])
        self.window._ask_delete([], ["empty"])
        self.window._hide_type_delete()

    def test_packs(self):
        self.add("starter/a", pack="starter")
        self.window.reload()
        self.window._start_pack_picking()
        self.window._select_all()
        self.window._bulk_delete()
        self.window._bulk_delete()
        self.assertEqual(self.db.all_entries(), [])


class Preferences(Library):
    def setUp(self):
        super().setUp()
        self.window._show_view("settings")
        self.window._refresh_settings()

    def test_switches_are_saved(self):
        self.window.s_auto_paste.set_active(True)
        self.window._on_setting_changed()
        self.window.s_dates.set_active(False)
        self.window._on_dates_toggled()
        self.window.s_term.set_active(True)
        self.window._on_terminal_mode()
        self.window._on_autostart_toggled()
        self.window._on_tray_toggled()
        saved = config.load_settings()
        self.assertTrue(saved["auto_paste"])
        self.assertEqual(saved["terminal_action"], "run")
        with mock.patch.object(config, "save_settings",
                               side_effect=OSError("full")):
            self.assertFalse(self.window._save_settings())

    def test_the_uninstall_button_opens_the_window(self):
        from tuckbox import integration, ui_uninstall

        with mock.patch.object(ui_uninstall, "UninstallWindow") as window, \
                mock.patch.object(integration, "removable_paths",
                                  return_value=[]), \
                mock.patch.object(integration, "uninstall") as remove:
            self.window._on_uninstall()
            window.assert_not_called()          # one click only arms it
            self.window._on_uninstall()
            job, closed = window.call_args.args
            job(None)
        self.assertTrue(remove.call_args.kwargs["self_running"])

        closed(mock.Mock(error=OSError("disk full")))
        self.assertIn("disk full", self.window.uninstall_note.get_text())
        self.assertTrue(self.window.uninstall_btn.get_sensitive())
        with mock.patch.object(type(self.app), "quit_everything") as leave:
            closed(mock.Mock(error=None))
        leave.assert_called_once()

    def test_no_long_help_under_the_fields(self):
        from gi.repository import Gtk

        def labels(widget):
            child = widget.get_first_child()
            while child:
                if isinstance(child, Gtk.Label) and child.get_visible():
                    yield child
                yield from labels(child)
                child = child.get_next_sibling()

        # A warning about a missing tray is allowed; it is not always shown.
        patch = mock.patch.object(type(self.app), "tray_status",
                                  return_value="")
        patch.start()
        self.addCleanup(patch.stop)
        # Some notes only appear in one kind of session, so try both.
        for session in ("x11", "wayland"):
            with mock.patch.dict("os.environ", {"XDG_SESSION_TYPE": session}):
                self.window._refresh_settings()
                for view in ("settings", "editor"):
                    self.window._show_view(view)
                    page = self.window.stack.get_child_by_name(view)
                    long = [label.get_text() for label in labels(page)
                            if len(label.get_text()) > 110]
                    self.assertEqual(long, [], (session, view))

    def test_the_manual_opens(self):
        self.window._show_view("manual")

    def test_shortcuts(self):
        self.window._apply_shortcut("pick")
        with mock.patch.object(self.window, "add_controller") as add:
            self.window._capture_shortcut("pick")
        finish = None
        controller = add.call_args[0][0]
        with mock.patch.object(self.window, "remove_controller"):
            with mock.patch.object(type(controller), "connect") as connect:
                self.window._capturing_shortcut = False
                with mock.patch.object(self.window, "add_controller"):
                    self.window._capture_shortcut("pick")
                finish = connect.call_args[0][1]
            ctrl_alt = (Gdk.ModifierType.CONTROL_MASK
                        | Gdk.ModifierType.ALT_MASK)
            self.assertTrue(finish(None, Gdk.KEY_Control_L, 0, 0))
            finish(None, Gdk.KEY_space, 0, ctrl_alt)
            finish(None, Gdk.KEY_Escape, 0, 0)
            finish(None, Gdk.KEY_a, 0, 0)
        self.window._shortcut_rows["pick"]["pending"] = "<Ctrl><Alt>space"
        self.window._apply_shortcut("pick")
        self.window._shortcut_rows["manage"]["pending"] = "<Ctrl><Alt>space"
        self.window._apply_shortcut("manage")
        with mock.patch.object(shortcuts, "current_binding",
                               return_value="<Ctrl><Alt>x"):
            self.window._show_live_shortcut()
        self.window._clear_shortcut("pick")
        self.window._clear_shortcut("manage")

    def test_paste_test_results(self):
        self.window._paste_tested(True, "works")
        self.window.settings["auto_paste"] = True
        self.window._paste_tested(True, "works")
        self.window._paste_tested(False, "broken")
        self.assertIn("broken", self.window.env_note.get_text())
        with mock.patch("threading.Thread") as thread, \
                mock.patch.object(clipboard, "paste_probe",
                                  return_value=(True, "ok")):
            self.window._test_paste()
            thread.call_args.kwargs["target"]()

    def test_updates(self):
        release = updates.Release(version="99.0.0", notes=["new"])
        self.window._updates_checked([], "offline", False)
        self.window._updates_checked([], "", False)
        with mock.patch.object(updates, "package_advice",
                               return_value="use apt"):
            self.window._updates_checked([release], "", False)
        with mock.patch.object(updates, "package_advice", return_value=""):
            self.window._updates_checked([release], "", False)
        with mock.patch("threading.Thread") as thread, \
                mock.patch.object(updates, "check", return_value=([], "")), \
                mock.patch("subprocess.run",
                           return_value=mock.Mock(returncode=0, stderr="",
                                                  stdout="")):
            self.window._check_updates()
            thread.call_args.kwargs["target"]()
            self.window._install_update()
            thread.call_args.kwargs["target"]()
        self.window._update_installed(False, "99.0.0", "no network", ["pip"])
        self.window._update_installed(True, "99.0.0", "", ["pip"])


class Packs(Library):
    def test_choosers_open_without_error(self):
        with mock.patch("tuckbox.ui_files.Gtk.FileChooserNative",
                        create=True), \
                mock.patch("tuckbox.ui_manager.ui_files") as files:
            self.window._choose_image()
            self.window._choose_pack_to_import()
            self.window._choose_pack_to_export()
            self.window._choose_sheet()
        self.assertTrue(files.method_calls)
        self.assertTrue(packs.PACK_VERSION)


if __name__ == "__main__":
    unittest.main()
