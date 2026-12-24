__import__("support")  # keeps the tests off this machine
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tuckbox import runner  # noqa: E402


class RunningACommand(unittest.TestCase):

    def test_the_command_reaches_the_terminal_as_one_argument(self):
        argv = runner.terminal_argv("ls | wc -l", which=lambda n: f"/bin/{n}")
        self.assertEqual(argv[-1], "ls | wc -l")

    def test_no_terminal_is_reported_as_none(self):
        self.assertIsNone(runner.terminal_argv("ls", which=lambda n: None))

    def test_pipes_work_and_the_output_is_shown(self):
        done = subprocess.run(
            ["sh", "-c", runner.HOLD, "tuckbox", "echo one two | wc -w"],
            input="\n", capture_output=True, text=True, timeout=20)
        self.assertEqual(done.stdout.split()[0], "2")
        self.assertIn("[exit 0]", done.stdout)


class RunPermission(unittest.TestCase):
    """`tuckbox ?key` in "run" mode must still ask the entry."""

    def mode_for(self, exec_ok):
        import argparse
        import contextlib
        import io
        from unittest import mock

        from tuckbox import cli, config
        from tuckbox.db import Entry

        entry = Entry(key="k", body="echo hi", exec_ok=exec_ok)
        out = io.StringIO()
        with mock.patch.object(config, "load_settings",
                               return_value={"terminal_action": "run"}), \
             mock.patch.object(cli, "Database"), \
             mock.patch("tuckbox.shell.resolve", return_value=entry), \
             contextlib.redirect_stdout(out):
            cli.cmd_resolve(argparse.Namespace(query=["k"]))
        return out.getvalue().splitlines()[0]

    def test_an_entry_without_permission_is_only_inserted(self):
        self.assertEqual(self.mode_for(False), "insert")

    def test_an_entry_with_permission_runs(self):
        self.assertEqual(self.mode_for(True), "run")
