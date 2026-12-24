"""Nothing in Tuckbox may exist twice under the same name."""

__import__("support")  # keeps the tests off this machine
import tempfile
import unittest
from pathlib import Path

from tuckbox import kinds, packs
from tuckbox.db import Database, Entry


class NoDuplicates(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Database(str(Path(self.tmp.name) / "t.db"))
        self.addCleanup(self.db.close)

    # ----------------------------------------------------------- entries

    def test_two_entries_cannot_share_a_key(self):
        """Enforced by the database, not only by the editor."""
        import sqlite3
        self.db.save(Entry(key="gmail", kind="text", body="one"))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.conn.execute(
                "INSERT INTO entries (key, kind, body) VALUES (?,?,?)",
                ("gmail", "text", "two"))

    def test_saving_over_a_key_replaces_rather_than_adds(self):
        first = Entry(key="gmail", kind="text", body="one")
        self.db.save(first)
        again = self.db.get_by_key("gmail")
        again.body = "two"
        self.db.save(again)
        rows = [e for e in self.db.all_entries() if e.key == "gmail"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].body, "two")

    # ------------------------------------------------------------- types

    def test_a_type_name_cannot_be_used_twice(self):
        settings = {"custom_kinds": []}
        key, err = kinds.add_custom(settings, "Recipes")
        self.assertIsNotNone(key)
        key, err = kinds.add_custom(settings, "Recipes")
        self.assertIsNone(key)
        self.assertIn("already exists", err)

    def test_only_spacing_is_tidied_away(self):
        """Spacing is noise; case is what the person meant to write."""
        settings = {"custom_kinds": []}
        kinds.add_custom(settings, "Meeting Notes")
        for same in ("Meeting-Notes", "  Meeting   Notes ", "Meeting  Notes"):
            key, err = kinds.add_custom(settings, same)
            self.assertIsNone(key, same)
            self.assertIn("already exists", err, same)
        self.assertEqual(len(settings["custom_kinds"]), 1)

    def test_a_different_case_is_a_different_name(self):
        settings = {"custom_kinds": []}
        kinds.add_custom(settings, "Work")
        key, err = kinds.add_custom(settings, "work")
        self.assertIsNotNone(key)
        self.assertIsNone(err)
        self.assertEqual(settings["custom_kinds"], ["Work", "work"])

    # ------------------------------------------------------------- packs

    def _pack(self, name="mylib"):
        src = Database(str(Path(self.tmp.name) / f"{name}-src.db"))
        self.addCleanup(src.close)
        src.save(Entry(key="a", kind="text", body="x"))
        src.save(Entry(key="b", kind="text", body="y"))
        out = Path(self.tmp.name) / f"{name}.tuckpack"
        packs.export_pack(src, out, name=name)
        return out

    def test_a_pack_cannot_be_installed_twice(self):
        path = self._pack()
        packs.import_pack(self.db, path, settings={})
        with self.assertRaises(packs.PackAlreadyInstalled):
            packs.import_pack(self.db, path, settings={})

    def test_a_refused_pack_import_adds_nothing(self):
        path = self._pack()
        packs.import_pack(self.db, path, settings={})
        before = sorted(e.key for e in self.db.all_entries())
        try:
            packs.import_pack(self.db, path, settings={})
        except packs.PackAlreadyInstalled:
            pass
        self.assertEqual(sorted(e.key for e in self.db.all_entries()), before)

    def test_a_differently_named_pack_is_fine(self):
        packs.import_pack(self.db, self._pack("mylib"), settings={})
        packs.import_pack(self.db, self._pack("work"), settings={})
        self.assertEqual(sorted(self.db.packs()), ["mylib", "work"])


if __name__ == "__main__":
    unittest.main()


class PackNamesFollowTheFile(unittest.TestCase):
    """Renaming a pack file is how you install a second copy."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Database(str(Path(self.tmp.name) / "t.db"))
        self.addCleanup(self.db.close)
        src = Database(str(Path(self.tmp.name) / "src.db"))
        self.addCleanup(src.close)
        src.save(Entry(key="gmail-login", kind="text", body="a"))
        src.save(Entry(key="vpn", kind="text", body="b"))
        self.original = Path(self.tmp.name) / "test.tuckbox"
        packs.export_pack(src, self.original, name="test")

    def _copy_as(self, name):
        import shutil
        folder = Path(self.tmp.name) / "copies"
        folder.mkdir(exist_ok=True)
        target = folder / name
        shutil.copy(self.original, target)
        return target

    def test_the_same_file_twice_is_still_refused(self):
        packs.import_pack(self.db, self.original, settings={})
        with self.assertRaises(packs.PackAlreadyInstalled):
            packs.import_pack(self.db, self.original, settings={})

    def test_one_extra_letter_makes_a_separate_pack(self):
        packs.import_pack(self.db, self.original, settings={})
        name, added, _ = packs.import_pack(
            self.db, self._copy_as("tests.tuckbox"), settings={})
        self.assertEqual(name, "tests")
        self.assertEqual(added, 2)
        self.assertEqual(sorted(self.db.packs()), ["test", "tests"])

    def test_a_different_case_makes_a_separate_pack(self):
        packs.import_pack(self.db, self.original, settings={})
        name, _, _ = packs.import_pack(
            self.db, self._copy_as("Test.tuckbox"), settings={})
        self.assertEqual(name, "Test")
        self.assertEqual(sorted(self.db.packs()), ["Test", "test"])

    def test_each_copy_keeps_its_own_prefix(self):
        packs.import_pack(self.db, self.original, settings={})
        packs.import_pack(self.db, self._copy_as("tests.tuckbox"),
                          settings={})
        keys = sorted(e.key for e in self.db.all_entries())
        self.assertEqual(keys, ["test/gmail-login", "test/vpn",
                                "tests/gmail-login", "tests/vpn"])

    def test_renaming_onto_a_name_already_taken_is_refused(self):
        packs.import_pack(self.db, self.original, settings={})
        packs.import_pack(self.db, self._copy_as("tests.tuckbox"),
                          settings={})
        with self.assertRaises(packs.PackAlreadyInstalled):
            packs.import_pack(self.db, self._copy_as("tests.tuckbox"),
                              settings={})

    def test_an_explicit_name_is_never_second_guessed(self):
        packs.import_pack(self.db, self.original, settings={})
        with self.assertRaises(packs.PackAlreadyInstalled):
            packs.import_pack(self.db, self._copy_as("tests.tuckbox"),
                              pack_name="test", settings={})
