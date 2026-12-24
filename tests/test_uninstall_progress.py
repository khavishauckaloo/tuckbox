"""Steps, progress and notifications while installing and uninstalling."""

__import__("support")  # keeps the tests off this machine
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tuckbox import integration, notify

ROOT = Path(__file__).resolve().parents[1]


def quiet_uninstall(**kwargs):
    """uninstall() with everything that touches the machine stubbed out."""
    patches = [
        mock.patch.object(integration, "stop_running_instance",
                          return_value=False),
        mock.patch.object(integration, "disable_autostart", return_value=[]),
        mock.patch.object(integration, "remove_shortcuts", return_value=[]),
        mock.patch.object(integration, "removable_paths", return_value=[]),
        mock.patch.object(integration, "refresh_desktop_caches"),
        mock.patch.object(integration.shutil, "rmtree"),
    ]
    for patch in patches:
        patch.start()
    try:
        with mock.patch.object(notify, "send") as send:
            report = integration.uninstall(remove_package=False, **kwargs)
        return report, send
    finally:
        for patch in patches:
            patch.stop()


class ProgressTest(unittest.TestCase):
    def test_every_step_starts_and_ends_in_order(self):
        events = []
        quiet_uninstall(backup=False,
                        progress=lambda *event: events.append(event))
        numbers = [(n, done is None) for n, _total, _title, done in events]
        total = integration.UNINSTALL_STEPS
        self.assertEqual(numbers, [(n, starting)
                                   for n in range(1, total + 1)
                                   for starting in (True, False)])
        self.assertTrue(all(event[1] == total for event in events))

    def test_each_note_belongs_to_one_step(self):
        events = []
        report, _ = quiet_uninstall(
            backup=False, progress=lambda *event: events.append(event))
        told = [line for *_, done in events if done for line in done]
        self.assertEqual(told, report.notes)

    def test_it_says_when_it_starts_and_finishes(self):
        _, send = quiet_uninstall(backup=False)
        titles = [c.args[0] for c in send.call_args_list]
        self.assertEqual(titles, ["Tuckbox uninstall started",
                                  "Tuckbox uninstall finished"])

    def test_a_failed_backup_says_nothing_was_removed(self):
        with mock.patch.object(integration, "backup_library",
                               side_effect=integration.BackupError("full")), \
                mock.patch.object(notify, "send") as send:
            with self.assertRaises(integration.BackupError):
                integration.uninstall()
        self.assertEqual(send.call_args_list[-1].args[0],
                         "Tuckbox uninstall stopped")

    def test_files_are_listed_before_a_folder_goes(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("a", "b", "c"):
                Path(tmp, name).write_text("x")
            with mock.patch.object(integration, "LIST_LIMIT", 2):
                lines = integration._files_in(Path(tmp))
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[0].endswith("a"))
        self.assertEqual(lines[-1], "and 1 more file(s)")


class PipxTest(unittest.TestCase):
    def test_pipx_removes_its_own_install_first(self):
        with mock.patch.object(integration.shutil, "which",
                               return_value="/usr/bin/pipx"), \
                mock.patch.object(integration.sys, "prefix",
                                  "/h/.local/share/pipx/venvs/tuckbox"):
            first = integration._pip_uninstall_attempts()[0]
        self.assertEqual(first, ["pipx", "uninstall", "tuckbox"])


class UninstallWindowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from tuckbox import ui_uninstall
        except (ImportError, ValueError):
            raise unittest.SkipTest("GTK is not available")
        if not ui_uninstall.available():
            raise unittest.SkipTest("no display")
        cls.ui = ui_uninstall

    def finish(self, window):
        from gi.repository import GLib
        context = GLib.MainContext.default()
        limit = time.time() + 5
        while window.running and time.time() < limit:
            context.iteration(False)

    def text(self, window):
        buffer = window.log.get_buffer()
        return buffer.get_text(*buffer.get_bounds(), False)

    def test_it_shows_each_step_and_fills_the_bar(self):
        def job(progress):
            progress(1, 2, "First", None)
            progress(1, 2, "First", ["deleting one"])
            progress(2, 2, "Second", None)
            progress(2, 2, "Second", [])
            return integration.UninstallReport([Path("x")], None, [], False)

        window = self.ui.UninstallWindow(job, lambda *_: None)
        window.start()
        self.assertTrue(window._on_close_request())     # not while running
        self.finish(window)
        self.assertEqual(window.bar.get_fraction(), 1.0)
        for line in ("[1/2] First", "deleting one", "[2/2] Second"):
            self.assertIn(line, self.text(window))
        self.assertTrue(window.close_btn.get_sensitive())
        window.destroy()

    def test_it_opens_on_its_own_for_the_terminal(self):
        from gi.repository import GLib

        def job(progress):
            progress(1, 1, "Only", None)
            progress(1, 1, "Only", [])
            return integration.UninstallReport([], None, [], False)

        real = self.ui.UninstallWindow

        def closing(job, on_close, **kwargs):
            window = real(job, on_close, **kwargs)
            GLib.timeout_add(500, window.close)
            return window

        with mock.patch.object(self.ui, "UninstallWindow", closing):
            report, error = self.ui.run(job)
        self.assertIsNone(error)
        self.assertEqual(report.removed, [])

    def test_no_display_means_no_window(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertFalse(self.ui.available())

    def test_a_window_that_never_opens_is_reported(self):
        with mock.patch.object(self.ui.Gtk, "Application"):
            report, error = self.ui.run(lambda progress: None)
        self.assertIsNone(report)
        self.assertIn("did not open", str(error))

    def test_what_was_left_behind_is_mentioned(self):
        window = self.ui.UninstallWindow(lambda p: None, lambda *_: None)
        window.on_finished(integration.UninstallReport(
            [], Path("/h/b.tuckbox"), [], True))
        self.assertIn("/h/b.tuckbox", window.status.get_text())
        self.assertIn("still installed", window.status.get_text())
        window.destroy()

    def test_a_failure_is_shown_and_can_be_closed(self):
        def job(progress):
            raise OSError("disk full")

        closed = []
        window = self.ui.UninstallWindow(job, closed.append)
        window.start()
        self.finish(window)
        self.assertIn("disk full", window.status.get_text())
        self.assertFalse(window._on_close_request())
        self.assertEqual(closed, [window])
        window.destroy()


def run_install(tmp, setup_status):
    """install.sh from start to end, with every tool it calls stood in for."""
    stubs = Path(tmp, "bin")
    stubs.mkdir()
    sent = Path(tmp, "sent")
    scripts = {name: "exit 0" for name in (
        "sudo", "apt-get", "python3", "pipx", "ydotool", "wtype", "xdotool",
        "systemctl", "modprobe", "usermod", "udevadm")}
    scripts["notify-send"] = f'echo "$3" >> "{sent}"'
    scripts["tuckbox"] = (f'[ "$1" = setup ] && exit {setup_status}\n'
                          "exit 0")
    for name, body in scripts.items():
        path = stubs / name
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)
    env = {"HOME": tmp, "SHELL": "/bin/bash",
           "PATH": f"{stubs}:/usr/bin:/bin"}
    result = subprocess.run(
        ["bash", "install.sh", "--no-deps", "--no-add-path", "--no-terminal"],
        cwd=ROOT, env=env, capture_output=True, text=True,
        stdin=subprocess.DEVNULL, timeout=60, check=False)
    return result, sent.read_text().splitlines()


@unittest.skipUnless(shutil.which("bash"), "needs bash")
class InstallScriptTest(unittest.TestCase):
    def test_step_count_matches_the_steps(self):
        text = (ROOT / "install.sh").read_text()
        total = int(text.split("STEPS=")[1].split()[0])
        steps = [line for line in text.splitlines()
                 if line.startswith('step "')]
        self.assertEqual(len(steps), total)

    def test_a_whole_install_shows_every_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, sent = run_install(tmp, setup_status=0)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for number in range(1, 9):
            self.assertIn(f"[{number}/8]", result.stdout)
        self.assertEqual(sent, ["Tuckbox install started",
                                "Tuckbox install finished"])

    def test_a_failed_setup_is_not_called_installed(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, sent = run_install(tmp, setup_status=1)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Installed.", result.stdout)
        self.assertEqual(sent[-1], "Tuckbox install failed")

    def test_a_failed_install_is_announced(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp, "sent")
            fake = Path(tmp, "notify-send")
            fake.write_text(f'#!/bin/sh\necho "$3" >> "{log}"\n')
            fake.chmod(0o755)
            env = {**os.environ, "PATH": f"{tmp}:{os.environ['PATH']}"}
            subprocess.run(
                ["bash", "-c", "TUCKBOX_INSTALL_LIB=1 . ./install.sh; "
                 "trap report_end EXIT; false"],
                cwd=ROOT, env=env, capture_output=True, check=False)
            self.assertEqual(log.read_text().strip(),
                             "Tuckbox install failed")


@unittest.skipUnless(shutil.which("dpkg-deb") and shutil.which("bash"),
                     "needs dpkg-deb")
class DebMessagesTest(unittest.TestCase):
    def test_each_package_script_says_what_it_is_doing(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "src")
            shutil.copytree(ROOT, src, ignore=shutil.ignore_patterns(
                ".git", "dist", "build", "__pycache__"))
            subprocess.run(["bash", "packaging/build-deb.sh"], cwd=src,
                           capture_output=True, check=True, timeout=120)
            package = next(src.rglob("*.deb"))
            control = Path(tmp, "control")
            subprocess.run(["dpkg-deb", "-e", str(package), str(control)],
                           check=True)
            stubs = Path(tmp, "bin")
            stubs.mkdir()
            for name in ("dpkg", "update-desktop-database",
                         "gtk-update-icon-cache"):
                (stubs / name).write_text("#!/bin/sh\nexit 0\n")
                (stubs / name).chmod(0o755)
            env = {"PATH": f"{stubs}:/usr/bin:/bin"}
            said = {}
            for script, action in (("preinst", "install"),
                                   ("postinst", "configure"),
                                   ("prerm", "remove"),
                                   ("postrm", "remove")):
                result = subprocess.run(
                    ["sh", str(control / script), action], env=env,
                    capture_output=True, text=True, check=True)
                said[script] = result.stdout
        self.assertIn("installation started", said["preinst"])
        self.assertIn("installation finished", said["postinst"])
        self.assertIn("uninstallation started", said["prerm"])
        self.assertIn("uninstallation finished", said["postrm"])


if __name__ == "__main__":
    unittest.main()
