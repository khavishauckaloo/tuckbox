"""Bugs 12-16 and 23 in docs/BUGS.md: losing, hiding or garbling data."""

import json
import unittest
import tempfile
import zipfile
from pathlib import Path
from unittest import mock

from support import GuiSandbox, Sandbox, spin

from tuckbox import cli, integration, notify, packs, sheets
from tuckbox.db import Database, Entry


class Library(Sandbox):
    def setUp(self):
        super().setUp()
        self.db = Database()
        self.addCleanup(self.db.close)
        self.patch(notify, "send")
        self.patch(integration, "ensure_desktop_entry")
        self.patch(integration, "stop_running_instance", return_value=False)
        self.patch(integration, "disable_autostart", return_value=[])
        self.patch(integration, "remove_shortcuts", return_value=[])
        self.patch(integration, "refresh_desktop_caches")
        self.patch(integration, "desktop_shortcut_path", return_value=None)
        self.patch(integration, "menu_locations", return_value=[])
        self.patch(integration, "removable_paths", return_value=[])
        self.patch(integration, "ICON_FILE", self.tmp / "none.svg")


class Uninstall(Library):
    def test_bug12_no_backup_means_nothing_is_deleted(self):
        self.db.save(Entry(key="only-copy", body="a"))
        with mock.patch.object(packs, "export_pack",
                               side_effect=OSError("disk full")):
            with self.assertRaises(integration.BackupError):
                integration.uninstall(remove_package=False)
            self.assertIsNotNone(self.db.get_by_key("only-copy"))
            self.patch(cli, "Database", return_value=self.db)
            with mock.patch("builtins.print"):
                self.assertEqual(
                    cli.main(["uninstall", "--yes", "--keep-package"]), 1)
        self.assertEqual(list(self.tmp.glob("*.tuckbox")), [])

    def test_bug13_the_backup_holds_imported_entries_too(self):
        self.db.save(Entry(key="mine", body="a"))
        self.db.save(Entry(key="work/vpn", body="edited", pack="work"))
        backup = integration.backup_library()
        other = Database(self.tmp / "restored.db")
        self.addCleanup(other.close)
        packs.import_pack(other, backup, namespace=False)
        self.assertEqual(other.get_by_key("work/vpn").pack, "work")
        self.assertEqual(other.get_by_key("work/vpn").body, "edited")
        self.assertIsNotNone(other.get_by_key("mine"))


class Import(Library):
    def pack(self, *records, assets=()):
        path = self.tmp / "bad.tuckbox"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("manifest.json",
                             json.dumps({"entries": list(records)}))
            for name in assets:
                archive.writestr(name, b"x")
        return path

    def test_bug15_a_damaged_pack_adds_nothing(self):
        good = {"key": "a", "body": "x"}
        for broken in ({"key": "b", "asset": 5},
                       {"key": "b", "asset": "assets/missing.bin"},
                       {"key": "b", "asset": "../outside"},
                       "not a record"):
            with self.subTest(broken=broken):
                with self.assertRaises(packs.PackError):
                    packs.import_pack(self.db, self.pack(good, broken))
                self.assertEqual(self.db.all_entries(), [])

    def test_bug15_a_failed_write_is_rolled_back(self):
        path = self.pack({"key": "a", "body": "x"}, {"key": "a", "body": "y"})
        real = self.db.save

        def fail_second(entry, commit=True):
            if entry.body == "y":
                raise OSError("disk full")
            return real(entry, commit)

        with mock.patch.object(self.db, "save", side_effect=fail_second):
            with self.assertRaises(OSError):
                packs.import_pack(self.db, path)
        self.assertEqual(self.db.all_entries(), [])
        self.assertEqual(packs.import_pack(self.db, path)[1], 2)

    def test_bug16_a_cp1252_csv_keeps_its_characters(self):
        text = "key,content\nquote,“hello” — 5€\n"
        for encoding in ("cp1252", "utf-8", "utf-8-sig", "utf-16"):
            with self.subTest(encoding=encoding):
                path = self.tmp / f"{encoding}.csv"
                path.write_bytes(text.encode(encoding))
                sheets.import_sheet(self.db, path, {}, overwrite=True)
                self.assertEqual(self.db.get_by_key("quote").body,
                                 "“hello” — 5€")


class Duplicate(GuiSandbox):
    def test_bug14_a_copy_of_a_parts_entry_still_hides_its_content(self):
        self.add("login", "user\nhunter2", queued=True, note="work")
        self.app.show_manager()
        window = self.app._manager
        spin()
        window.reveal_entry("login")
        window.duplicate_current()
        copy = self.db.get_by_key("login-2")
        self.assertTrue(copy.queued)
        self.assertEqual(copy.note, "work")
        self.assertNotIn("hunter2", copy.subtitle())


class SheetTypeTest(unittest.TestCase):
    def test_bug26_command_in_a_sheet_is_the_built_in_type(self):
        from tuckbox import kinds, sheets
        from tuckbox.db import Database

        with tempfile.TemporaryDirectory() as tmp:
            sheet = Path(tmp, "in.csv")
            sheet.write_text("key,kind,content\nhi,Command,echo hi\n")
            db = Database(Path(tmp, "t.db"))
            settings = {}
            report = sheets.import_sheet(db, sheet, settings=settings)
            saved = [entry.kind for entry in db.all_entries()]
            db.close()
        self.assertEqual(saved, ["command"])
        self.assertEqual(report.new_kinds, [])
        self.assertEqual(kinds.exists(settings, "Command"), "command")


if __name__ == "__main__":
    unittest.main()
