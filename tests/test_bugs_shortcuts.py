"""Bugs 1-11 in docs/BUGS.md: global keyboard shortcuts."""

import shlex
import unittest
from unittest import mock

from support import Sandbox

from tuckbox import integration, shortcuts

try:
    from gi.repository import GLib
except ImportError:
    GLib = None

PICK, LIBRARY = "<Ctrl><Alt>space", "<Ctrl><Alt>l"


class Compositors(Sandbox):
    def config(self, name, relative, text):
        path = self.tmp / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, "utf-8")
        self.patch(integration, "compositor", return_value=name)
        self.patch(integration, "launcher_argv",
                   side_effect=lambda action="daemon": ["/opt/tuckbox", action])
        self.patch(shortcuts, "is_gnome", return_value=False)
        return path

    def sway(self):
        return self.config("sway", ".config/sway/config", "# mine\n")

    def test_bug01_the_library_key_leaves_the_picker_key_alone(self):
        path = self.sway()
        shortcuts.apply(PICK, action="pick")
        shortcuts.apply(LIBRARY, action="manage")
        lines = path.read_text().splitlines()
        self.assertIn("Ctrl+Alt+space exec /opt/tuckbox pick", lines[1])
        self.assertIn("Ctrl+Alt+l exec /opt/tuckbox manage", lines[2])

    def test_bug02_remove_takes_the_line_out(self):
        path = self.sway()
        shortcuts.apply(PICK, action="pick")
        shortcuts.apply(LIBRARY, action="manage")
        shortcuts.unbind("manage")
        self.assertIn("pick", path.read_text())
        self.assertNotIn("manage", path.read_text())
        shortcuts.unbind("pick")
        self.assertEqual(path.read_text(), "# mine\n")

    def test_bug03_niri_goes_inside_binds_with_a_real_comment(self):
        before = 'binds {\n    Mod+T { spawn "foot"; }\n}\n'
        path = self.config("niri", ".config/niri/config.kdl", before)
        shortcuts.apply(PICK)
        lines = path.read_text().splitlines()
        self.assertTrue(lines[1].endswith("// tuckbox picker"), lines[1])
        self.assertEqual(lines[-1], "}")
        self.assertNotIn("#", path.read_text())
        shortcuts.unbind("pick")
        self.assertEqual(path.read_text(), before)

    def test_bug03_niri_without_a_binds_block_is_left_alone(self):
        path = self.config("niri", ".config/niri/config.kdl", "layout {}\n")
        ok, message = shortcuts.apply(PICK)
        self.assertFalse(ok)
        self.assertIn("binds", message)
        self.assertEqual(path.read_text(), "layout {}\n")


@unittest.skipUnless(GLib, "needs PyGObject")
class Portal(unittest.TestCase):
    def setUp(self):
        self.pressed = []
        self.portal = shortcuts.PortalShortcuts(self.pressed.append)
        self.bus = self.portal.bus = mock.Mock()
        self.bus.get_unique_name.return_value = ":1.5"

    def methods(self):
        return [c.args[3] for c in self.bus.call_sync.call_args_list]

    def answer(self, session):
        handler = self.bus.signal_subscribe.call_args.args[6]
        params = mock.Mock()
        params.unpack.return_value = (0, {"session_handle": session})
        handler(None, None, None, None, None, params)

    def bound(self):
        call = [c for c in self.bus.call_sync.call_args_list
                if c.args[3] == "BindShortcuts"][-1]
        return [name for name, _ in call.args[4].unpack()[1]]

    def test_bug06_the_library_shortcut_is_bound_too(self):
        self.portal.set_shortcuts({"pick": PICK, "manage": LIBRARY})
        self.answer("/s/1")
        self.assertEqual(self.bound(), ["open-picker", "open-library"])
        for name in ("open-library", "open-picker"):
            params = mock.Mock()
            params.unpack.return_value = ("/s/1", name)
            self.portal._on_activated_signal(*[None] * 5, params)
        self.assertEqual(self.pressed, ["manage", "pick"])

    def test_bug07_a_change_opens_a_new_session(self):
        self.portal.set_shortcuts({"pick": PICK})
        self.answer("/s/1")
        self.portal.set_shortcuts({"pick": LIBRARY})
        self.answer("/s/2")
        self.assertEqual(self.methods(), [
            "CreateSession", "BindShortcuts", "Close",
            "CreateSession", "BindShortcuts"])
        self.portal.set_shortcuts({"pick": ""})
        self.assertEqual(self.methods()[-1], "Close")

    def test_bug08_it_listens_before_it_asks(self):
        order = []
        self.bus.signal_subscribe.side_effect = (
            lambda *a: order.append("listen"))
        self.bus.call_sync.side_effect = lambda *a: order.append("ask")
        self.portal.set_shortcuts({"pick": PICK})
        self.assertEqual(order, ["listen", "ask"])


class GnomeAndGeneral(Sandbox):
    def test_bug06_a_key_gnome_holds_is_not_bound_twice(self):
        try:
            from tuckbox.app import TuckboxApp
        except (ImportError, ValueError):
            self.skipTest("needs GTK 4")
        app = mock.Mock()
        app._wanted_shortcuts.return_value = {"pick": PICK, "manage": LIBRARY}
        self.patch(shortcuts, "current_binding",
                   side_effect=lambda action: PICK if action == "pick" else "")
        self.assertEqual(TuckboxApp._portal_shortcuts(app),
                         {"manage": LIBRARY})

    def test_bug11_autostart_files_use_double_quotes(self):
        self.patch(integration, "launcher_argv",
                   return_value=["/my apps/tuckbox", "daemon"])
        self.assertEqual(integration.desktop_command("daemon"),
                         '"/my apps/tuckbox" daemon')

    def test_bug09_only_commands_that_start_tuckbox_are_claimed(self):
        for command, action in (
                ("tuckbox pick", "pick"),
                ("/usr/bin/tuckbox manage", "manage"),
                ("tuckbox", "manage"),
                ("'/my apps/tuckbox' pick", "pick"),
                ("python3 /src/bin/tuckbox pick", "pick"),
                ("python3 -m tuckbox manage", "manage"),
                ("sh -c 'tuckbox pick'", "pick"),
                ("/home/me/tuckbox-notes/backup.sh", None),
                ("gedit /home/me/tuckbox", None),
                ("python3 other.py tuckbox", None),
                ("tuckbox daemon", None)):
            with self.subTest(command=command):
                self.assertEqual(shortcuts._command_action(command), action)

    def test_bug10_shift_alone_is_typing(self):
        for accel in ("<Shift>a", "<Shift>space", "<Shift>Home"):
            self.assertIsNone(shortcuts.parse_accel(accel), accel)
        for accel in ("<Shift>F5", "<Ctrl><Shift>a"):
            self.assertIsNotNone(shortcuts.parse_accel(accel), accel)

    def test_bug11_a_path_with_a_space_stays_one_word(self):
        argv = ["/home/me/My Apps/tuckbox", "pick"]
        self.patch(integration, "launcher_argv", return_value=argv)
        self.assertEqual(shlex.split(integration.launcher_command("pick")),
                         argv)


if __name__ == "__main__":
    unittest.main()
