"""`tuckbox ?key` reaches Commands and nothing else."""

__import__("support")  # keeps the tests off this machine
import tempfile
import unittest
from pathlib import Path

from tuckbox import shell, kinds
from tuckbox.db import Database, Entry


class TerminalScope(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Database(str(Path(self.tmp.name) / "t.db"))
        self.addCleanup(self.db.close)
        self.db.save(Entry(key="deploy", kind="command",
                           body="./deploy.sh --prod"))
        self.db.save(Entry(key="bank-pin", kind="text", body="4417"))
        self.db.save(Entry(key="signature", kind="signatures",
                           body="— Khavish"))

    def test_a_command_resolves(self):
        self.assertEqual(shell.resolve(self.db, "deploy").body,
                         "./deploy.sh --prod")

    def test_an_exact_key_of_another_type_is_refused(self):
        """A password must not land on a prompt because its key matched."""
        with self.assertRaises(shell.NotFound) as caught:
            shell.resolve(self.db, "bank-pin")
        said = str(caught.exception)
        self.assertIn("only looks in Commands", said)
        self.assertNotIn("4417", said, "the refusal leaked the content")

    def test_the_refusal_names_the_type_it_found(self):
        with self.assertRaises(shell.NotFound) as caught:
            shell.resolve(self.db, "signature")
        self.assertIn("signatures", str(caught.exception))

    def test_a_partial_match_never_reaches_another_type(self):
        self.db.save(Entry(key="bank-card", kind="text", body="1234"))
        with self.assertRaises(shell.NotFound):
            shell.resolve(self.db, "bank")

    def test_a_partial_match_finds_a_command(self):
        self.db.save(Entry(key="deploy-staging", kind="command", body="x"))
        self.assertEqual(shell.resolve(self.db, "deploy").key, "deploy")

    def test_an_empty_command_type_says_so_usefully(self):
        bare = Database(str(Path(self.tmp.name) / "bare.db"))
        self.addCleanup(bare.close)
        bare.save(Entry(key="note", kind="text", body="hello"))
        with self.assertRaises(shell.NotFound) as caught:
            shell.resolve(bare, "note")
        self.assertIn("Commands", str(caught.exception))

    def test_the_runnable_type_is_the_built_in_one(self):
        self.assertEqual(kinds.RUNNABLE, "command")
        self.assertIn(kinds.RUNNABLE, kinds.BUILTIN)


if __name__ == "__main__":
    unittest.main()
