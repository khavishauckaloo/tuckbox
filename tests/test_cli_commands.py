"""Each command, run the way the terminal runs it."""

import contextlib
import io
import json
import unittest
from unittest import mock

from support import Sandbox

from tuckbox import cli, clipboard, integration, notify, shortcuts, updates
from tuckbox.db import Database


class Commands(Sandbox):
    def setUp(self):
        super().setUp()
        self.patch(integration, "ensure_desktop_entry")
        # A command leaves its library for the process exit to close.
        # Here the process carries on, so close them after each test.
        opened = []

        def tracked():
            opened.append(Database())
            return opened[-1]

        self.patch(cli, "Database", tracked)
        self.addCleanup(lambda: [db.close() for db in opened])

    def run_cli(self, *argv, answer="y"):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                mock.patch("builtins.input", return_value=answer):
            code = cli.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def entry(self, key):
        db = Database()
        try:
            return db.get_by_key(key)
        finally:
            db.close()

    def test_add_list_search_and_remove(self):
        self.assertIn("No entries", self.run_cli("list")[1])
        self.assertEqual(self.run_cli("add", "--key", "ports",
                                      "--body", "ss -tulpn")[0], 0)
        self.assertIn("ports", self.run_cli("list")[1])
        data = json.loads(self.run_cli("list", "--json")[1])
        self.assertEqual(data[0]["key"], "ports")
        self.assertIn("ports", self.run_cli("search", "por")[1])
        self.assertEqual(self.run_cli("search", "zzz")[0], 1)
        self.assertEqual(self.run_cli("rm", "ports")[0], 0)
        self.assertEqual(self.run_cli("rm", "ports")[0], 1)

    def test_add_refuses_a_duplicate_unless_forced(self):
        self.run_cli("add", "--key", "a", "--body", "one")
        self.assertEqual(self.run_cli("add", "--key", "a", "--body", "two")[0], 1)
        self.assertEqual(self.run_cli("add", "--key", "a", "--body", "two",
                                      "--force")[0], 0)
        self.assertEqual(self.entry("a").body, "two")

    def test_add_reads_text_and_pictures_from_files(self):
        note = self.tmp / "note.txt"
        note.write_text("from a file", "utf-8")
        self.run_cli("add", "--key", "t", "--file", str(note))
        self.assertEqual(self.entry("t").body, "from a file")
        picture = self.tmp / "p.png"
        picture.write_bytes(b"\x89PNG")
        self.run_cli("add", "--key", "i", "--file", str(picture))
        self.assertEqual(self.entry("i").blob, b"\x89PNG")
        self.assertEqual(self.run_cli("add", "--key", "x", "--file",
                                      str(self.tmp / "none"))[0], 1)
        self.assertEqual(self.run_cli("add", "--key", "y")[0], 1)

    def test_copy_and_paste(self):
        text = self.patch(clipboard, "copy_text")
        paste = self.patch(clipboard, "send_paste")
        self.run_cli("add", "--key", "sig", "--body", "Regards")
        self.assertEqual(self.run_cli("copy", "sig", "--paste")[0], 0)
        text.assert_called_with("Regards")
        paste.assert_called_once()
        self.assertEqual(self.run_cli("copy", "si")[0], 0)
        self.assertEqual(self.run_cli("copy", "nothing-like-it")[0], 1)
        paste.side_effect = clipboard.ClipboardError("no tool")
        self.assertEqual(self.run_cli("copy", "sig", "--paste")[0], 1)
        text.side_effect = clipboard.ClipboardError("no tool")
        self.assertEqual(self.run_cli("copy", "sig")[0], 1)

    def test_copying_a_picture(self):
        image = self.patch(clipboard, "copy_image")
        picture = self.tmp / "p.png"
        picture.write_bytes(b"\x89PNG")
        self.run_cli("add", "--key", "logo", "--file", str(picture))
        self.run_cli("copy", "logo")
        image.assert_called_once()

    def test_export_and_import(self):
        self.run_cli("add", "--key", "a", "--body", "one")
        pack = str(self.tmp / "mine.tuckbox")
        self.assertEqual(self.run_cli("export", pack)[0], 0)
        self.assertEqual(self.run_cli("import", pack)[0], 0)
        self.assertIsNotNone(self.entry("mine/a"))
        self.assertEqual(self.run_cli("import", pack)[0], 1)
        self.assertIn("restored", self.run_cli("import", pack, "--restore")[1])
        self.assertEqual(self.run_cli("import", str(self.tmp / "no"))[0], 1)

    def test_spreadsheets(self):
        sheet = str(self.tmp / "t.csv")
        self.assertEqual(self.run_cli("sheet-template", sheet)[0], 0)
        self.assertIn("cancelled",
                      self.run_cli("import-sheet", sheet, answer="n")[1])
        self.assertEqual(self.run_cli("import-sheet", sheet)[0], 0)
        self.assertIn("--overwrite",
                      self.run_cli("import-sheet", sheet, "--yes")[1])
        self.assertEqual(self.run_cli("import-sheet", "missing.csv")[0], 1)

    def test_seed_and_help(self):
        self.assertIn("added", self.run_cli("seed")[1])
        self.assertIn("already", self.run_cli("seed")[1])
        self.assertIn("tuckbox pick", self.run_cli("hotkey")[1])
        for shell in ("bash", "zsh", "fish"):
            self.assertIn("tuckbox", self.run_cli("shell-init", shell)[1])

    def test_looking_up_a_key_for_the_shell(self):
        self.run_cli("add", "--key", "list one", "--body", "ls -la")
        self.run_cli("add", "--key", "list two", "--body", "ss -l")
        self.assertEqual(self.run_cli("resolve", "list")[0], 2)
        code, out, _ = self.run_cli("resolve", "list", "one")
        self.assertEqual(out.splitlines(), ["insert", "ls -la"])
        self.assertEqual(self.run_cli("resolve", "zzz")[0], 1)

    def test_autostart_and_menu_entry(self):
        self.patch(integration, "enable_autostart", return_value=["on"])
        self.patch(integration, "disable_autostart", return_value=["off"])
        self.patch(integration, "install_desktop_entry",
                   return_value=["a.desktop"])
        self.patch(integration, "autostart_state", return_value=mock.Mock(
            describe=lambda: "on", xdg=True, systemd=False,
            systemd_available=False, hint="exec tuckbox", enabled=True))
        self.assertIn("exec tuckbox", self.run_cli("autostart")[1])
        self.assertIn("on", self.run_cli("autostart", "enable")[1])
        self.assertIn("off", self.run_cli("autostart", "disable")[1])
        self.assertIn("a.desktop", self.run_cli("install-desktop")[1])

    def test_uninstall_asks_first(self):
        remove = self.patch(integration, "uninstall", return_value=mock.Mock(
            notes=["gone"], backup="b.tuckbox"))
        self.patch(integration, "removable_paths", return_value=["x"])
        self.assertEqual(self.run_cli("uninstall", answer="n")[0], 1)
        remove.assert_not_called()
        self.assertIn("gone", self.run_cli("uninstall")[1])
        self.assertIn("kept", self.run_cli("uninstall", "--keep-library",
                                           "--yes")[1])
        self.assertIn("No backup", self.run_cli("uninstall", "--no-backup",
                                                "--yes")[1])

    def test_uninstall_uses_a_window_from_a_terminal(self):
        from tuckbox import cli
        try:
            from tuckbox import ui_uninstall
        except (ImportError, ValueError):
            self.skipTest("GTK is not available")

        def uninstall(**kwargs):
            kwargs["progress"](1, 1, "Only step", None)
            kwargs["progress"](1, 1, "Only step", ["did it"])
            return mock.Mock(notes=["did it"], backup=None)

        self.patch(integration, "uninstall", side_effect=uninstall)
        self.patch(integration, "removable_paths", return_value=["x"])
        self.patch(cli, "_has_terminal", return_value=True)
        available = self.patch(ui_uninstall, "available", return_value=True)
        shown = self.patch(ui_uninstall, "run",
                           side_effect=lambda job: (
                               job(lambda *event: None), None))
        output = self.run_cli("uninstall", "--yes")[1]
        self.assertIn("window", output)
        self.assertIn("1/1 Only step", output)
        shown.assert_called_once()

        shown.reset_mock()
        self.run_cli("uninstall", "--yes", "--no-window")
        available.return_value = False
        self.run_cli("uninstall", "--yes")
        available.side_effect = ImportError
        self.run_cli("uninstall", "--yes")
        shown.assert_not_called()

        available.side_effect = None
        available.return_value = True
        shown.side_effect = lambda job: (
            None, integration.BackupError("disk full"))
        self.assertEqual(self.run_cli("uninstall", "--yes")[0], 1)

    def test_shortcut(self):
        apply = self.patch(shortcuts, "apply", return_value=(True, "bound"))
        self.patch(shortcuts, "describe_environment", return_value="desk")
        self.assertIn("none set", self.run_cli("shortcut")[1])
        self.assertEqual(self.run_cli("shortcut", "nonsense")[0], 1)
        self.assertIn("bound", self.run_cli("shortcut", "<Ctrl><Alt>space",
                                            "--apply")[1])
        apply.assert_called_once()
        self.assertEqual(self.run_cli("shortcut")[0], 0)

    def test_setup_and_restart(self):
        self.patch(integration, "stop_running_instance", return_value=True)
        self.patch(integration, "install_desktop_entry", return_value=["m"])
        self.patch(integration, "desktop_entry_problem", return_value="")
        self.patch(integration, "desktop_shortcut_path", return_value=None)
        self.patch(integration, "enable_autostart", return_value=["on"])
        self.patch(integration, "launcher_argv",
                   return_value=["true", "daemon"])
        self.patch(shortcuts, "apply", return_value=(False, "by hand"))
        self.patch(notify, "send")
        self.patch_env("SHELL", "/usr/bin/fish")
        self.assertIn("none yet", self.run_cli("setup")[1])
        self.assertIn("by hand", self.run_cli(
            "setup", "--shortcut", "<Ctrl><Alt>space")[1])
        self.assertIn("not valid", self.run_cli(
            "setup", "--shortcut", "nonsense", "--no-autostart")[1])
        self.patch(cli.time, "sleep")
        popen = self.patch(cli.subprocess, "Popen")
        self.assertEqual(self.run_cli("restart")[0], 0)
        popen.side_effect = OSError("no")
        self.assertEqual(self.run_cli("restart")[0], 1)

    def test_update(self):
        release = updates.Release(version="99.0.0", notes=["new"])
        check = self.patch(updates, "check", return_value=([], "offline"))
        self.assertEqual(self.run_cli("update")[0], 1)
        check.return_value = ([], "")
        self.assertIn("newest", self.run_cli("update")[1])
        check.return_value = ([release], "")
        advice = self.patch(updates, "package_advice", return_value="use apt")
        self.assertIn("use apt", self.run_cli("update")[1])
        advice.return_value = ""
        self.assertIn("tuckbox update", self.run_cli("update", "--check")[1])
        self.assertIn("Left", self.run_cli("update", answer="n")[1])
        run = self.patch(cli.subprocess, "run",
                         return_value=mock.Mock(returncode=0))
        self.patch(integration, "install_desktop_entry")
        self.assertIn("installed", self.run_cli("update", "--yes")[1])
        self.assertTrue(run.call_args[0][0][-1].endswith("@v99.0.0"))
        run.return_value = mock.Mock(returncode=3)
        self.assertEqual(self.run_cli("update", "--yes")[0], 3)

    def test_doctor_reports_without_crashing(self):
        self.patch(clipboard, "paste_probe", return_value=(False, "broken"))
        self.patch(integration, "desktop_report",
                   return_value=[("ok", "menu entry")])
        code, out, _ = self.run_cli("doctor")
        self.assertIn(code, (0, 1))
        self.assertIn("broken", out)


if __name__ == "__main__":
    unittest.main()
