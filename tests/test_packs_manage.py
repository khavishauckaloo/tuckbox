"""Packs living alongside your own entries, and going away cleanly."""

__import__("support")  # keeps the tests off this machine
import tempfile
import unittest
from pathlib import Path

from tuckbox.db import Database, Entry
from tuckbox import packs


class PackLifecycle(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Database(str(Path(self.tmp.name) / "t.db"))
        self.addCleanup(self.db.close)

    def _pack_file(self, key="gmail-login", body="hunter2"):
        source = Database(str(Path(self.tmp.name) / "src.db"))
        self.addCleanup(source.close)
        source.save(Entry(key=key, kind="text", body=body, note="from a pack"))
        # The file is named after the pack, which is what export does,
        # so re-importing it is a genuine duplicate rather than a rename.
        out = Path(self.tmp.name) / "tuckbox.tuckpack"
        packs.export_pack(source, out, name="tuckbox")
        return out

    def test_an_imported_entry_sits_beside_your_own(self):
        """The whole point of the prefix: both keys survive."""
        self.db.save(Entry(key="gmail-login", kind="text", body="mine"))
        packs.import_pack(self.db, self._pack_file(), settings={})

        keys = sorted(e.key for e in self.db.all_entries())
        self.assertIn("gmail-login", keys)
        self.assertIn("tuckbox/gmail-login", keys)

        mine = self.db.get_by_key("gmail-login")
        self.assertEqual(mine.body, "mine", "the import overwrote your entry")
        theirs = self.db.get_by_key("tuckbox/gmail-login")
        self.assertEqual(theirs.body, "hunter2")

    def test_an_imported_entry_remembers_which_pack_it_came_from(self):
        packs.import_pack(self.db, self._pack_file(), settings={})
        entry = self.db.get_by_key("tuckbox/gmail-login")
        self.assertEqual(entry.pack, "tuckbox")

    def test_your_own_entries_have_no_pack(self):
        self.db.save(Entry(key="mine", kind="text", body="x"))
        self.assertIsNone(self.db.get_by_key("mine").pack)

    def test_the_pack_is_listed_once_it_is_in(self):
        self.assertEqual(self.db.packs(), [])
        packs.import_pack(self.db, self._pack_file(), settings={})
        self.assertEqual(self.db.packs(), ["tuckbox"])

    def test_deleting_a_pack_takes_its_entries_and_nothing_else(self):
        self.db.save(Entry(key="gmail-login", kind="text", body="mine"))
        packs.import_pack(self.db, self._pack_file(), settings={})

        removed = self.db.delete_pack("tuckbox")
        self.assertEqual(removed, 1)
        self.assertEqual(self.db.packs(), [])

        keys = [e.key for e in self.db.all_entries()]
        self.assertEqual(keys, ["gmail-login"],
                         "deleting a pack should leave your own entries alone")

    def test_deleting_a_pack_that_is_not_there_is_harmless(self):
        self.assertEqual(self.db.delete_pack("nothing"), 0)

    def test_two_packs_can_bring_the_same_key(self):
        packs.import_pack(self.db, self._pack_file(), settings={})
        other = Database(str(Path(self.tmp.name) / "src2.db"))
        self.addCleanup(other.close)
        other.save(Entry(key="gmail-login", kind="text", body="second"))
        out = Path(self.tmp.name) / "work.tuckpack"
        packs.export_pack(other, out, name="work")
        packs.import_pack(self.db, out, settings={})

        self.assertEqual(sorted(self.db.packs()), ["tuckbox", "work"])
        self.assertIsNotNone(self.db.get_by_key("tuckbox/gmail-login"))
        self.assertIsNotNone(self.db.get_by_key("work/gmail-login"))

    def test_importing_the_same_pack_twice_is_refused(self):
        source = self._pack_file()
        packs.import_pack(self.db, source, settings={})
        with self.assertRaises(packs.PackAlreadyInstalled):
            packs.import_pack(self.db, source, settings={})
        self.assertEqual(len(self.db.all_entries()), 1,
                         "the refused import added entries anyway")


if __name__ == "__main__":
    unittest.main()
