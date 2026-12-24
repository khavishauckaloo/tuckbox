"""The picker and the application, with real GTK widgets."""

import unittest
from unittest import mock

from support import Gdk, Gtk, GuiSandbox, spin

from tuckbox import clipboard, config, updates


class Picker(GuiSandbox):
    def open(self):
        self.app.show_picker()
        spin()
        return self.app._picker

    def press(self, picker, key, shift=False):
        state = Gdk.ModifierType.SHIFT_MASK if shift else 0
        return picker._on_key(None, key, 0, state)

    def test_enter_copies_the_top_match_and_closes(self):
        self.add("signature", "Regards")
        picker = self.open()
        picker.entry.set_text("sig")
        picker._refresh("sig")
        self.press(picker, Gdk.KEY_Return)
        self.copied.assert_called_with("Regards")
        self.assertFalse(picker.get_visible())

    def test_nothing_matching_says_so(self):
        self.add("signature")
        picker = self.open()
        picker._refresh("zzzz")
        self.assertTrue(picker.empty.get_visible())
        picker._activate_selected(False)
        self.copied.assert_not_called()

    def test_arrows_move_and_escape_closes(self):
        for key in ("a", "b", "c"):
            self.add(key)
        picker = self.open()
        for key in (Gdk.KEY_Down, Gdk.KEY_Tab, Gdk.KEY_Up, Gdk.KEY_Page_Down,
                    Gdk.KEY_Page_Up, Gdk.KEY_ISO_Left_Tab):
            self.assertTrue(self.press(picker, key))
        self.assertEqual(picker.listbox.get_selected_row().get_index(), 0)
        self.assertFalse(self.press(picker, Gdk.KEY_a))
        self.press(picker, Gdk.KEY_Escape)
        self.assertFalse(picker.get_visible())

    def test_running_takes_two_presses(self):
        self.add("disk", "du -sh", kind="command", exec_ok=True)
        picker = self.open()
        self.press(picker, Gdk.KEY_Return, shift=True)
        self.ran.assert_not_called()
        self.press(picker, Gdk.KEY_Return, shift=True)
        self.ran.assert_called_once_with("du -sh")

    def test_it_says_when_there_is_no_terminal(self):
        entry = self.add("disk", "du", kind="command", exec_ok=True)
        picker = self.open()
        self.ran.return_value = False
        picker._armed_exec = entry.id
        self.assertIn("no terminal", picker._deliver(entry, True))

    def test_pictures_copy_as_picture_or_file(self):
        entry = self.add("logo", "", kind="image", blob=b"png",
                         mime="image/png")
        picker = self.open()
        picker._use(entry, alternate=False)
        self.copied_image.assert_called_once()
        picker._use(entry, alternate=True)
        self.copied_file.assert_called_once()

    def test_an_entry_in_parts_waits_for_the_next_press(self):
        entry = self.add("login", "user\nsecret", queued=True)
        self.app.settings["queue_advance"] = "shortcut"
        self.app.settings["close_on_select"] = False
        picker = self.open()
        picker._use(entry, alternate=False)
        self.copied.assert_called_with("user")
        picker.entry.set_text("")
        picker._refresh("")
        picker._activate_selected(False)
        self.copied.assert_called_with("secret")
        picker._continue_queue()
        self.assertIn("finished", picker.status.get_text())

    def test_the_shortcut_hands_over_the_next_part(self):
        self.app.settings["queue_advance"] = "shortcut"
        self.app.queue.start(1, "k", "one\ntwo\nthree", "line")
        self.app.show_picker()
        self.copied.assert_called_with("two")
        self.app.show_picker()
        self.copied.assert_called_with("three")
        self.assertIsNone(self.app.queue.peek())

    def test_pasting_for_you(self):
        entry = self.add("sig", "Regards")
        self.app.settings.update(auto_paste=True, paste_delay_ms=1)
        picker = self.open()
        with mock.patch("tuckbox.ui_picker.GLib.timeout_add",
                        side_effect=lambda _ms, run: run()):
            picker._use(entry, alternate=False)
            self.pasted.assert_called_once()
            self.pasted.side_effect = clipboard.ClipboardError("blocked")
            picker._maybe_paste(entry)
        self.notified.assert_called()
        with mock.patch.object(clipboard, "paste_problem",
                               return_value="no tool"):
            picker._maybe_paste(entry)

    def test_a_failed_copy_is_shown_not_raised(self):
        entry = self.add("sig")
        picker = self.open()
        self.copied.side_effect = clipboard.ClipboardError("no tool")
        picker._use(entry, alternate=False)
        self.assertIn("no tool", picker.status.get_text())

    def test_search_places_are_saved(self):
        picker = self.open()
        picker._on_scopes_saved(("key", "tags"))
        self.assertEqual(config.load_settings()["search_fields"],
                         ["key", "tags"])

    def test_right_click_and_library_jump(self):
        entry = self.add("logo", "", kind="image", blob=b"png",
                         mime="image/png")
        picker = self.open()
        gesture = mock.Mock()
        picker._on_row_menu(gesture, 1, 1, 1, picker._rows[0])
        gesture.set_state.assert_called_once()
        picker._show_in_library(entry)
        self.assertIsNotNone(self.app._manager)


class Application(GuiSandbox):
    def test_closing_the_library_hides_it(self):
        self.app.show_manager()
        window = self.app._manager
        self.assertTrue(self.app._on_manager_close(window))
        self.assertFalse(window.get_visible())
        self.app.settings["close_to_tray"] = False
        with mock.patch.object(self.app, "quit_everything") as quit_all:
            self.app._on_manager_close(window)
        quit_all.assert_called_once()

    def test_tray_setting(self):
        self.app._stay_resident()
        self.app.settings["show_tray"] = False
        self.app.apply_tray_setting()
        self.assertIn("off", self.app.tray_status())
        self.app.settings["show_tray"] = True
        self.app.apply_tray_setting()
        self.assertTrue(self.app.tray_status())
        self.app.library_changed()
        self.app.refresh_pickers()

    def test_copying_something_else_drops_the_queue(self):
        self.app.queue.start(1, "k", "one\ntwo", "line")
        self.app._on_clipboard_lost()
        self.assertIsNone(self.app.queue.peek())
        self.assertFalse(self.app.hand_over_next_part())

    def test_an_update_is_announced_once(self):
        release = updates.Release(version="99.0.0")
        with mock.patch.object(updates, "check",
                               return_value=([release], "")), \
                mock.patch("threading.Thread") as thread, \
                mock.patch("tuckbox.notify.send") as send, \
                mock.patch.object(config, "save_settings"):
            self.app.settings["update_checked_at"] = 0
            self.look_for_updates(self.app)
            thread.call_args.kwargs["target"]()
        send.assert_called_once()


class Styles(unittest.TestCase):
    @unittest.skipUnless(Gtk, "needs GTK")
    def test_the_stylesheet_has_no_parsing_errors(self):
        from pathlib import Path

        import tuckbox

        errors = []
        provider = Gtk.CssProvider()
        provider.connect("parsing-error",
                         lambda _p, _s, error: errors.append(error.message))
        css = Path(tuckbox.__file__).with_name("style.css").read_text("utf-8")
        provider.load_from_data(css.encode("utf-8"))
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
