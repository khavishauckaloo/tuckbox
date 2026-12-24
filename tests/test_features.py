"""Tests for types, sorting, dates and shortcut handling."""

from __future__ import annotations

__import__("support")  # keeps the tests off this machine
import importlib.util
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tuckbox import config, kinds, sheets, shortcuts  # noqa: E402
from tuckbox.db import (Database, Entry, format_size,  # noqa: E402
                        seed_examples)


class TestKinds(unittest.TestCase):
    def setUp(self):
        self.settings = {"custom_kinds": []}
        patcher = mock.patch("tuckbox.config.save_settings", lambda *_a: None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_builtins_are_listed_first(self):
        listed = kinds.all_kinds(self.settings)
        self.assertEqual(listed[:5], kinds.BUILTIN)

    def test_adding_a_custom_type(self):
        key, error = kinds.add_custom(self.settings, "SQL Queries")
        self.assertEqual(key, "SQL-Queries")
        self.assertIsNone(error)
        self.assertIn("SQL-Queries", kinds.all_kinds(self.settings))

    def test_custom_type_label_is_readable(self):
        self.assertEqual(kinds.label("SQL-Queries"), "SQL Queries")

    def test_empty_name_is_rejected(self):
        key, error = kinds.add_custom(self.settings, "   ")
        self.assertIsNone(key)
        self.assertIn("name", error)

    def test_a_duplicate_type_is_refused(self):
        kinds.add_custom(self.settings, "Meeting Notes")
        key, error = kinds.add_custom(self.settings, "Meeting-Notes")
        self.assertIsNone(key)
        self.assertIn("already exists", error)
        self.assertEqual(self.settings["custom_kinds"], ["Meeting-Notes"])

    def test_duplicate_check_ignores_spacing_but_not_case(self):
        """Spacing is tidying; case is what the person wrote."""
        kinds.add_custom(self.settings, "Meeting Notes")
        for same in ("  Meeting   Notes ", "Meeting-Notes", "Meeting  Notes"):
            key, error = kinds.add_custom(self.settings, same)
            self.assertIsNone(key, same)
            self.assertIn("already exists", error, same)

        for different in ("meeting notes", "MEETING NOTES", "meeting Notes"):
            key, error = kinds.add_custom(self.settings, different)
            self.assertIsNotNone(key, different)
            self.assertIsNone(error, different)

    def test_the_old_shipped_names_are_free_to_use(self):
        """Only Command is reserved; the rest are yours to make."""
        settings = {"custom_kinds": []}
        for name in ("Text", "Emoji", "Image", "Template"):
            key, err = kinds.add_custom(settings, name)
            self.assertIsNotNone(key, name)
            self.assertIsNone(err, name)
        self.assertEqual(len(settings["custom_kinds"]), 4)

    def test_command_is_taken_because_it_already_exists(self):
        settings = {"custom_kinds": []}
        key, err = kinds.add_custom(settings, "command")
        self.assertIsNone(key)
        self.assertIn("already exists", err)

    def test_a_type_already_in_the_database_is_refused(self):
        key, error = kinds.add_custom(
            self.settings, "From A Pack", known=["From-A-Pack"]
        )
        self.assertIsNone(key)
        self.assertIn("already exists", error)

    def test_new_types_start_with_the_default_icon(self):
        key, _ = kinds.add_custom(self.settings, "Recipes")
        self.assertEqual(kinds.icon(key, self.settings), kinds.DEFAULT_ICON)
        self.assertTrue(kinds.is_default_icon(key, self.settings))

    def test_builtin_icons_are_not_the_default_marker(self):
        for name in kinds.BUILTIN:
            self.assertNotEqual(kinds.icon(name, self.settings),
                                kinds.DEFAULT_ICON, name)

    def test_setting_an_icon_sticks(self):
        key, _ = kinds.add_custom(self.settings, "Recipes")
        self.assertEqual(kinds.set_icon(self.settings, key, "🍲"), "🍲")
        self.assertFalse(kinds.is_default_icon(key, self.settings))

    def test_clearing_an_icon_restores_the_default(self):
        key, _ = kinds.add_custom(self.settings, "Recipes")
        kinds.set_icon(self.settings, key, "🍲")
        self.assertEqual(kinds.set_icon(self.settings, key, ""),
                         kinds.DEFAULT_ICON)
        self.assertTrue(kinds.is_default_icon(key, self.settings))

    def test_a_builtin_icon_can_be_overridden(self):
        kinds.set_icon(self.settings, "text", "✍️")
        self.assertEqual(kinds.icon("text", self.settings), "✍️")

    def test_an_overlong_icon_is_trimmed(self):
        key, _ = kinds.add_custom(self.settings, "Recipes")
        value = kinds.set_icon(self.settings, key, "abcdefgh")
        self.assertLessEqual(len(value), 4)

    def test_slug_strips_punctuation(self):
        self.assertEqual(kinds.slug("Meeting Notes!!"), "Meeting-Notes")
        self.assertEqual(kinds.slug("a///b"), "a-b")

    def test_a_name_already_in_use_is_refused(self):
        settings = {"custom_kinds": []}
        kinds.add_custom(settings, "Recipes")
        key, err = kinds.add_custom(settings, "Recipes")
        self.assertIsNone(key)
        self.assertIn("already", err.lower())
        self.assertEqual(settings["custom_kinds"], ["Recipes"])

    def test_the_same_word_in_another_case_is_another_type(self):
        settings = {"custom_kinds": []}
        for name in ("text", "Text", "tExt"):
            key, err = kinds.add_custom(settings, name)
            self.assertIsNotNone(key, name)
            self.assertIsNone(err, name)
        self.assertEqual(settings["custom_kinds"], ["text", "Text", "tExt"])

    def test_a_fresh_install_has_command_and_nothing_else(self):
        """Command ships because running an entry is defined by it."""
        self.assertEqual(kinds.all_kinds({}), ["command"])
        self.assertEqual(kinds.BUILTIN, ["command"])

    def test_command_cannot_be_deleted(self):
        with self.assertRaises(ValueError):
            kinds.remove({}, "command")
        self.assertTrue(kinds.is_protected("command"))
        # "Command" with a capital is a different name, and free.
        self.assertFalse(kinds.is_protected("Command"))
        self.assertFalse(kinds.is_protected("text"))

    def test_only_command_carries_a_shipped_icon(self):
        """Naming a type "text" must not hand it a notepad."""
        self.assertEqual(set(kinds.BUILTIN_ICONS), {"command"})
        settings = {"custom_kinds": []}
        kinds.add_custom(settings, "Text")
        self.assertEqual(kinds.icon("text", settings), kinds.DEFAULT_ICON)
        self.assertEqual(kinds.icon("command", settings), "⌨️")

    def test_a_type_in_the_library_shows_even_if_never_declared(self):
        """An imported pack can bring entries of a type nobody made."""
        self.assertIn("from-a-pack", kinds.all_kinds({}, ["from-a-pack"]))

    def test_removing_a_custom_type(self):
        kinds.add_custom(self.settings, "sql")
        kinds.remove_custom(self.settings, "sql")
        self.assertNotIn("sql", kinds.all_kinds(self.settings))

    def test_kinds_found_in_the_database_are_included(self):
        listed = kinds.all_kinds(self.settings, extra=["from-a-pack"])
        self.assertIn("from-a-pack", listed)

    def test_colours_are_stable_and_distinct(self):
        first = kinds.colour("sql")
        self.assertEqual(first, kinds.colour("sql"))
        self.assertNotEqual(first, kinds.colour("notes"))

    def test_colour_is_a_hex_triplet(self):
        for name in ("sql", "notes", "a", "zzz-long-name"):
            value = kinds.colour(name)
            self.assertRegex(value, r"^#[0-9a-f]{6}$")

    def test_css_covers_every_kind(self):
        css = kinds.css_for_kinds(["text", "sql"])
        self.assertIn(".chip-text", css)
        self.assertIn(".chip-sql", css)

    def test_only_images_are_binary(self):
        self.assertTrue(kinds.is_binary("image"))
        self.assertFalse(kinds.is_binary("text"))
        self.assertFalse(kinds.is_binary("sql"))


class TestSortingAndDates(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Database(Path(self.tmp.name) / "t.db")
        self.addCleanup(self.db.close)
        now = int(time.time())
        for index, (key, created, uses) in enumerate([
            ("charlie", now - 300, 5),
            ("alpha", now - 100, 1),
            ("bravo", now - 200, 9),
        ]):
            entry = Entry(key=key, body="x", created=created, uses=uses)
            self.db.save(entry)
            self.db.conn.execute(
                "UPDATE entries SET created = ?, uses = ?, last_used = ? "
                "WHERE id = ?",
                (created, uses, created + index, entry.id),
            )
        self.db.conn.commit()

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def _keys(self, order):
        return [e.key for e in self.db.all_entries(order=order)]

    def test_alphabetical(self):
        self.assertEqual(self._keys("key"), ["alpha", "bravo", "charlie"])

    def test_reverse_alphabetical(self):
        self.assertEqual(self._keys("key_desc"), ["charlie", "bravo", "alpha"])

    def test_newest_first(self):
        self.assertEqual(self._keys("created"), ["alpha", "bravo", "charlie"])

    def test_oldest_first(self):
        self.assertEqual(self._keys("created_asc"), ["charlie", "bravo", "alpha"])

    def test_most_used(self):
        self.assertEqual(self._keys("uses")[0], "bravo")

    def test_unknown_order_falls_back_to_name(self):
        self.assertEqual(self._keys("nonsense"), ["alpha", "bravo", "charlie"])

    def test_every_advertised_order_works(self):
        for order in Database.ORDERS:
            self.assertEqual(len(self.db.all_entries(order=order)), 3, order)

    def test_created_text_is_populated(self):
        entry = self.db.get_by_key("alpha")
        self.assertTrue(entry.created_text())
        self.assertIn(time.strftime("%Y"), entry.created_text())

    def test_created_text_empty_when_unknown(self):
        self.assertEqual(Entry(key="k", created=0).created_text(), "")

    def test_used_text_reports_never(self):
        self.assertEqual(Entry(key="k").used_text(), "never used")

    def test_new_entries_get_a_created_stamp(self):
        entry = Entry(key="fresh", body="x")
        self.db.save(entry)
        self.assertGreater(self.db.get(entry.id).created, 0)

    def test_format_size_units(self):
        self.assertEqual(format_size(12), "12 B")
        self.assertEqual(format_size(2048), "2 KB")
        self.assertEqual(format_size(3 * 1024 * 1024), "3.0 MB")


class TestShortcutParsing(unittest.TestCase):
    def test_parses_modifiers(self):
        mods, key = shortcuts.parse_accel("<Control><Alt>space")
        self.assertEqual(mods, ["Control", "Alt"])
        self.assertEqual(key, "space")

    def test_super_is_recognised(self):
        mods, key = shortcuts.parse_accel("<Super>space")
        self.assertEqual(mods, ["Super"])
        self.assertEqual(key, "space")

    def test_primary_maps_to_control(self):
        mods, _ = shortcuts.parse_accel("<Primary>k")
        self.assertEqual(mods, ["Control"])

    def test_modifier_order_is_normalised(self):
        first, _ = shortcuts.parse_accel("<Shift><Control>a")
        second, _ = shortcuts.parse_accel("<Control><Shift>a")
        self.assertEqual(first, second)

    def test_rejects_empty(self):
        self.assertIsNone(shortcuts.parse_accel(""))
        self.assertIsNone(shortcuts.parse_accel("<Control>"))

    def test_pretty_is_human(self):
        self.assertEqual(shortcuts.pretty("<Control><Alt>F1"), "Ctrl + Alt + F1")
        self.assertEqual(shortcuts.pretty(""), "None set")

    def test_portal_syntax(self):
        self.assertEqual(shortcuts.to_portal("<Super>space"), "LOGO+space")
        self.assertEqual(shortcuts.to_portal("<Control><Shift>p"), "CTRL+SHIFT+p")

    def test_hyprland_syntax(self):
        self.assertEqual(shortcuts.to_hyprland("<Alt>F1"), "ALT, F1")

    def test_sway_syntax(self):
        self.assertEqual(shortcuts.to_sway("<Super>space"), "Mod4+space")

    def test_nothing_is_bound_by_default(self):
        """A key free on one desktop is taken on the next, so none is picked."""
        self.assertEqual(shortcuts.DEFAULT_ACCEL, "")
        self.assertIsNone(shortcuts.parse_accel(shortcuts.DEFAULT_ACCEL))

    def test_the_shipped_settings_carry_no_shortcut(self):
        from tuckbox import config
        self.assertEqual(config.DEFAULTS["shortcut"], "")

    def test_compositor_lines_mention_the_command(self):
        for name in ("hyprland", "sway", "niri", "river"):
            with mock.patch("tuckbox.integration.compositor", lambda n=name: n):
                line = shortcuts.compositor_line("<Alt>F1")
                self.assertIsNotNone(line, name)
                self.assertIn("pick", line, name)

    def test_no_compositor_means_no_line(self):
        with mock.patch("tuckbox.integration.compositor", lambda: None):
            self.assertIsNone(shortcuts.compositor_line("<Alt>F1"))

    def test_apply_rejects_rubbish(self):
        ok, message = shortcuts.apply("not-an-accel")
        self.assertFalse(ok)
        self.assertIn("valid", message)


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestSheets(unittest.TestCase):
    def setUp(self):
        from tuckbox import sheets
        self.sheets = sheets
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.db = Database(self.dir / "s.db")
        self.addCleanup(self.db.close)
        self.settings = {"custom_kinds": []}
        patcher = mock.patch("tuckbox.config.save_settings", lambda *_a: None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def _csv(self, text: str) -> Path:
        path = self.dir / "in.csv"
        path.write_text(text, encoding="utf-8")
        return path

    def test_template_round_trips(self):
        path = self.sheets.write_template(self.dir / "t.csv")
        report = self.sheets.import_sheet(self.db, path, self.settings)
        self.assertEqual(report.added, 4)
        self.assertEqual(report.total_skipped, 0)

    def test_header_spellings_are_flexible(self):
        path = self._csv("Trigger,Type,Content,Keywords\n"
                         "a thing,text,hello,one\n")
        mapping, _ = self.sheets.preview(path)
        self.assertEqual(set(mapping), {"key", "kind", "body", "tags"})

    def test_a_title_column_is_no_longer_taken(self):
        """Entries have one name now, so a Title column is ignored."""
        path = self._csv("Key,Type,Title,Content\n"
                         "a thing,text,Something else,hello\n")
        mapping, _ = self.sheets.preview(path)
        self.assertNotIn("label", mapping)

    def test_missing_columns_explain_themselves(self):
        path = self._csv("colour,size\nred,big\n")
        with self.assertRaises(self.sheets.SheetError) as caught:
            self.sheets.preview(path)
        self.assertIn("key", str(caught.exception))

    def test_image_rows_are_skipped_with_a_reason(self):
        path = self._csv("key,kind,body\n"
                         "img=x,image,cannot-work\n"
                         "text=y,text,fine\n")
        report = self.sheets.import_sheet(self.db, path, self.settings)
        self.assertEqual(report.skipped_image, 1)
        self.assertEqual(report.added, 1)
        self.assertTrue(any("image" in p for p in report.problems))

    def test_duplicates_are_skipped_not_overwritten(self):
        path = self._csv("key,body\nk=1,first\n")
        self.sheets.import_sheet(self.db, path, self.settings)
        self._csv("key,body\nk=1,second\n")
        report = self.sheets.import_sheet(self.db, path, self.settings)
        self.assertEqual(report.skipped_duplicate, 1)
        self.assertEqual(self.db.get_by_key("k=1").body, "first")

    def test_overwrite_updates_in_place(self):
        path = self._csv("key,body\nk=1,first\n")
        self.sheets.import_sheet(self.db, path, self.settings)
        self._csv("key,body\nk=1,second\n")
        report = self.sheets.import_sheet(
            self.db, path, self.settings, overwrite=True
        )
        self.assertEqual(report.updated, 1)
        self.assertEqual(self.db.get_by_key("k=1").body, "second")

    def test_empty_rows_are_skipped(self):
        path = self._csv("key,body\n,nothing\nk=1,\nk=2,ok\n")
        report = self.sheets.import_sheet(self.db, path, self.settings)
        self.assertEqual(report.added, 1)
        self.assertEqual(report.skipped_empty, 2)

    def test_unknown_type_becomes_a_new_kind(self):
        path = self._csv("key,kind,body\nq=1,SQL Queries,SELECT 1\n")
        report = self.sheets.import_sheet(self.db, path, self.settings)
        self.assertEqual(report.added, 1)
        self.assertIn("SQL-Queries", report.new_kinds)
        self.assertEqual(self.db.get_by_key("q=1").kind, "SQL-Queries")

    def test_sheets_never_grant_execution(self):
        path = self._csv("key,kind,body\nc=1,command,rm -rf /tmp/x\n")
        self.sheets.import_sheet(self.db, path, self.settings)
        self.assertFalse(self.db.get_by_key("c=1").exec_ok,
                         "a spreadsheet must not be able to arm a command")

    def test_semicolon_delimited_file(self):
        path = self._csv("key;kind;body\nk=1;text;hello there\n")
        report = self.sheets.import_sheet(self.db, path, self.settings)
        self.assertEqual(report.added, 1)

    def test_multiline_body_survives(self):
        path = self._csv('key,body\nk=1,"line one\nline two"\n')
        self.sheets.import_sheet(self.db, path, self.settings)
        self.assertIn("\n", self.db.get_by_key("k=1").body)

    def test_unsupported_extension_is_refused(self):
        bad = self.dir / "x.pdf"
        bad.write_bytes(b"%PDF")
        with self.assertRaises(self.sheets.SheetError):
            self.sheets.read_rows(bad)

    def test_missing_file_is_refused(self):
        with self.assertRaises(self.sheets.SheetError):
            self.sheets.read_rows(self.dir / "nope.csv")

    @unittest.skipUnless(
        importlib.util.find_spec("openpyxl"), "openpyxl not installed"
    )
    def test_xlsx_round_trip(self):
        path = self.sheets.write_template(self.dir / "t.xlsx")
        report = self.sheets.import_sheet(self.db, path, self.settings)
        self.assertEqual(report.added, 4)

    def test_summary_reads_sensibly(self):
        report = self.sheets.SheetReport(added=2, skipped_image=1)
        self.assertIn("2 added", report.summary())
        self.assertIn("image", report.summary())
        self.assertEqual(self.sheets.SheetReport().summary(),
                         "Nothing to import.")


class TestDuplicateLookups(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Database(Path(self.tmp.name) / "d.db")
        self.addCleanup(self.db.close)
        self.a = Entry(key="a=1", label="Shared label", body="same text")
        self.b = Entry(key="b=1", label="Other", body="different")
        self.db.save(self.a)
        self.db.save(self.b)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_finds_a_duplicate_label(self):
        found = self.db.find_by_label("Shared label")
        self.assertIsNotNone(found)
        self.assertEqual(found.key, "a=1")

    def test_label_match_ignores_case(self):
        self.assertIsNotNone(self.db.find_by_label("shared LABEL"))

    def test_excludes_the_entry_being_edited(self):
        self.assertIsNone(
            self.db.find_by_label("Shared label", exclude_id=self.a.id)
        )

    def test_finds_identical_content(self):
        found = self.db.find_by_body("same text")
        self.assertEqual(found.key, "a=1")

    def test_blank_lookups_find_nothing(self):
        self.assertIsNone(self.db.find_by_label("   "))
        self.assertIsNone(self.db.find_by_body(""))

    def test_content_lookup_excludes_self(self):
        self.assertIsNone(
            self.db.find_by_body("same text", exclude_id=self.a.id)
        )


class TestIconImages(unittest.TestCase):
    def setUp(self):
        from tuckbox import config, kinds as kinds_mod

        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.kinds = kinds_mod

        patches = [
            mock.patch.object(config, "DATA_DIR", self.dir / "data"),
            mock.patch.object(kinds_mod, "ICON_DIR", self.dir / "icons"),
            mock.patch.object(config, "save_settings", lambda *_a: None),
        ]
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

        self.settings = {"custom_kinds": [], "kind_icons": {},
                         "kind_icon_files": {}}
        self.png = self.dir / "logo.png"
        self.png.write_bytes(bytes.fromhex(
            "89504e470d0a1a0a0000000d49484452000000010000000108060000"
            "001f15c4890000000d4944415478da63f8ffff3f0005fe02fea6b7d4"
            "0c0000000049454e44ae426082"
        ))

    def test_uploading_copies_the_file_in(self):
        stored, error = self.kinds.set_icon_image(
            self.settings, "text", self.png
        )
        self.assertIsNone(error)
        self.assertTrue(stored.is_file())
        self.assertNotEqual(stored, self.png, "it must be a copy")

    def test_the_icon_survives_losing_the_original(self):
        self.kinds.set_icon_image(self.settings, "text", self.png)
        self.png.unlink()
        self.assertIsNotNone(
            self.kinds.icon_image_path("text", self.settings)
        )

    def test_an_image_counts_as_customised(self):
        self.kinds.set_icon_image(self.settings, "text", self.png)
        self.assertFalse(self.kinds.is_default_icon("text", self.settings))

    def test_an_image_replaces_a_text_icon(self):
        self.kinds.set_icon(self.settings, "text", "✍️")
        self.kinds.set_icon_image(self.settings, "text", self.png)
        self.assertNotIn("text", self.settings["kind_icons"])

    def test_a_text_icon_removes_the_image(self):
        self.kinds.set_icon_image(self.settings, "text", self.png)
        self.kinds.set_icon(self.settings, "text", "✍️")
        self.assertIsNone(self.kinds.icon_image_path("text", self.settings))

    def test_use_default_clears_an_uploaded_image(self):
        self.kinds.set_icon_image(self.settings, "text", self.png)
        self.assertEqual(self.kinds.set_icon(self.settings, "text", ""),
                         self.kinds.DEFAULT_ICON)
        self.assertIsNone(self.kinds.icon_image_path("text", self.settings))
        self.assertTrue(self.kinds.is_default_icon("text", self.settings))

    def test_uploading_twice_leaves_one_file(self):
        self.kinds.set_icon_image(self.settings, "text", self.png)
        other = self.dir / "second.png"
        other.write_bytes(self.png.read_bytes()
                          if self.png.exists() else b"\x89PNG")
        self.kinds.set_icon_image(self.settings, "text", other)
        self.assertEqual(
            len(list((self.dir / "icons").glob("text.*"))), 1
        )

    def test_a_missing_file_is_refused(self):
        stored, error = self.kinds.set_icon_image(
            self.settings, "text", self.dir / "nope.png"
        )
        self.assertIsNone(stored)
        self.assertIn("No such file", error)

    def test_a_non_image_is_refused(self):
        doc = self.dir / "notes.txt"
        doc.write_text("hello")
        stored, error = self.kinds.set_icon_image(self.settings, "text", doc)
        self.assertIsNone(stored)
        self.assertIn("not an image", error)

    def test_an_empty_file_is_refused(self):
        empty = self.dir / "empty.png"
        empty.touch()
        stored, error = self.kinds.set_icon_image(self.settings, "text", empty)
        self.assertIsNone(stored)
        self.assertIn("empty", error)

    def test_an_oversized_file_is_refused(self):
        big = self.dir / "big.png"
        big.write_bytes(b"\x00" * (self.kinds.MAX_ICON_BYTES + 1))
        stored, error = self.kinds.set_icon_image(self.settings, "text", big)
        self.assertIsNone(stored)
        self.assertIn("capped", error)

    def test_ico_files_are_accepted(self):
        self.assertIn(".ico", self.kinds.IMAGE_SUFFIXES)
        ico = self.dir / "favicon.ico"
        ico.write_bytes(b"\x00\x00\x01\x00" + b"\x00" * 60)
        stored, error = self.kinds.set_icon_image(self.settings, "text", ico)
        self.assertIsNone(error)
        self.assertEqual(stored.suffix, ".ico")

    def test_a_dangling_reference_falls_back(self):
        stored, _ = self.kinds.set_icon_image(self.settings, "text", self.png)
        stored.unlink()
        self.assertIsNone(self.kinds.icon_image_path("text", self.settings))
        self.assertEqual(self.kinds.icon("text", self.settings),
                         self.kinds.DEFAULT_ICON)


class TestBulkOperations(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Database(Path(self.tmp.name) / "b.db")
        self.addCleanup(self.db.close)
        self.made = []
        for key, kind in [("a=1", "text"), ("a=2", "text"),
                          ("r=1", "recipes"), ("r=2", "recipes"),
                          ("e=1", "emoji")]:
            entry = Entry(key=key, kind=kind, body="x")
            self.db.save(entry)
            self.made.append(entry)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_delete_many_removes_exactly_those(self):
        ids = [e.id for e in self.made[:2]]
        self.assertEqual(self.db.delete_many(ids), 2)
        keys = {e.key for e in self.db.all_entries()}
        self.assertEqual(keys, {"r=1", "r=2", "e=1"})

    def test_delete_many_with_nothing_is_a_no_op(self):
        self.assertEqual(self.db.delete_many([]), 0)
        self.assertEqual(len(self.db.all_entries()), 5)

    def test_delete_many_ignores_unknown_ids(self):
        self.assertEqual(self.db.delete_many([9999]), 0)
        self.assertEqual(len(self.db.all_entries()), 5)

    def test_delete_all_of_them(self):
        self.assertEqual(
            self.db.delete_many([e.id for e in self.made]), 5
        )
        self.assertEqual(self.db.all_entries(), [])

    def test_reassign_kind_moves_entries(self):
        self.assertEqual(self.db.reassign_kind("recipes", "text"), 2)
        self.assertEqual(self.db.kind_counts().get("recipes"), None)
        self.assertEqual(self.db.kind_counts()["text"], 4)

    def test_reassign_keeps_the_content(self):
        self.db.reassign_kind("recipes", "text")
        self.assertEqual(self.db.get_by_key("r=1").body, "x")

    def test_delete_by_kind_removes_the_lot(self):
        self.assertEqual(self.db.delete_by_kind("recipes"), 2)
        self.assertNotIn("recipes", self.db.kind_counts())
        self.assertEqual(len(self.db.all_entries()), 3)

    def test_delete_by_kind_of_an_unused_type(self):
        self.assertEqual(self.db.delete_by_kind("nothing-here"), 0)
        self.assertEqual(len(self.db.all_entries()), 5)


class TestRemovableTypes(unittest.TestCase):
    def setUp(self):
        self.settings = {"custom_kinds": ["recipes"]}

    def test_a_type_in_use_can_be_removed(self):
        settings = {"custom_kinds": ["recipes", "notes"]}
        kinds.remove(settings, "recipes")
        self.assertNotIn("recipes", kinds.all_kinds(settings))
        self.assertIn("notes", kinds.all_kinds(settings))

    def test_a_removed_builtin_stays_gone(self):
        kinds.remove(self.settings, "emoji")
        again = dict(self.settings)
        self.assertNotIn("emoji", kinds.all_kinds(again))

    def test_entries_still_in_the_database_keep_their_type_visible(self):
        kinds.remove(self.settings, "image")
        self.assertIn("image", kinds.all_kinds(self.settings, ["image"]))

    def test_a_removed_type_stays_out_of_the_list(self):
        kinds.remove(self.settings, "recipes")
        self.assertNotIn("recipes", kinds.all_kinds(self.settings))
        self.assertIn("recipes", kinds.removed(self.settings))

    def test_the_name_is_free_again_after_removal(self):
        kinds.remove(self.settings, "Template")
        self.assertIsNone(kinds.exists(self.settings, "Template"))
        key, err = kinds.add_custom(self.settings, "Template")
        self.assertIsNone(err)
        self.assertEqual(key, "Template")
        self.assertEqual(kinds.removed(self.settings), [])

    def test_restore_undoes_a_removal(self):
        settings = {"custom_kinds": ["notes"]}
        kinds.remove(settings, "notes")
        settings["custom_kinds"] = ["notes"]
        kinds.restore(settings, "notes")
        self.assertIn("notes", kinds.all_kinds(settings))

    def test_removing_everything_leaves_only_command(self):
        """Command stays whatever else goes; it cannot be deleted."""
        for kind in kinds.all_kinds(self.settings) + ["recipes"]:
            if kinds.is_protected(kind):
                continue
            kinds.remove(self.settings, kind)
        self.assertEqual(kinds.all_kinds(self.settings), ["command"])


class TestGlyphFitting(unittest.TestCase):
    def fit(self, text):
        return kinds.fit_icon(text)

    def test_a_word_is_cut_to_two_letters(self):
        self.assertEqual(self.fit("fndf"), "fn")

    def test_an_emoji_passes_through_whole(self):
        self.assertEqual(self.fit("🖼️"), "🖼️")

    def test_a_single_letter_is_left_alone(self):
        self.assertEqual(self.fit("S"), "S")

    def test_blank_stays_blank(self):
        self.assertEqual(self.fit("   "), "")


class TestSpreadsheetRoundTrip(unittest.TestCase):
    """The shape of file people actually hand this thing."""

    def setUp(self):
        if importlib.util.find_spec("openpyxl") is None:
            self.skipTest("openpyxl not installed")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Database(Path(self.tmp.name) / "s.db")
        self.addCleanup(self.db.close)
        self.settings = {"custom_kinds": []}
        self.path = Path(self.tmp.name) / "entries.xlsx"

        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.append(["Key", "Type", "Content", "Keywords"])
        ws.append(["go to the project folder", "command",
                   "cd ~/projects", "cd, folder"])
        ws.append(["standup notes", "meeting notes",
                   "Attendees:\nYesterday:\nToday:", "standup"])
        ws.append(["tick", "emoji", "✅", "done, yes"])
        notes = wb.create_sheet("Read me")
        notes.append(["ignored"])
        wb.save(self.path)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def _import(self):
        return sheets.import_sheet(self.db, str(self.path), self.settings)

    def test_every_row_lands(self):
        report = self._import()
        self.assertEqual(report.added, 3)
        self.assertEqual(len(self.db.all_entries()), 3)

    def test_only_the_first_sheet_is_read(self):
        self._import()
        self.assertIsNone(self.db.get_by_key("ignored"))

    def test_a_phrase_key_survives_whole(self):
        self._import()
        self.assertIsNotNone(self.db.get_by_key("go to the project folder"))

    def test_line_breaks_in_content_are_kept(self):
        self._import()
        body = self.db.get_by_key("standup notes").body
        self.assertEqual(body.count("\n"), 2)

    def test_an_unknown_type_is_created(self):
        report = self._import()
        self.assertIn("meeting-notes", report.new_kinds)
        self.assertIn("meeting-notes", self.settings["custom_kinds"])

    def test_keywords_are_split_on_commas(self):
        self._import()
        self.assertEqual(
            self.db.get_by_key("go to the project folder").tag_list,
            ["cd", "folder"],
        )

    def test_emoji_come_through_intact(self):
        self._import()
        self.assertEqual(self.db.get_by_key("tick").body, "✅")

    def test_importing_twice_adds_nothing_the_second_time(self):
        self._import()
        again = sheets.import_sheet(self.db, str(self.path), self.settings)
        self.assertEqual(again.added, 0)
        self.assertEqual(len(self.db.all_entries()), 3)


class TestTerminalLookup(unittest.TestCase):
    """`tuckbox ?key` resolving to exactly one thing."""

    def setUp(self):
        from tuckbox import shell
        self.shell = shell
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Database(Path(self.tmp.name) / "t.db")
        self.addCleanup(self.db.close)
        for key, body in [
            ("list listening ports", "ss -tulpn"),
            ("list files", "ls -la"),
            ("go to projects", "cd ~/projects"),
        ]:
            self.db.save(Entry(key=key, kind="command", body=body))

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_an_exact_key_wins_outright(self):
        entry = self.shell.resolve(self.db, "list files")
        self.assertEqual(entry.body, "ls -la")

    def test_a_partial_key_resolves_when_only_one_fits(self):
        entry = self.shell.resolve(self.db, "projects")
        self.assertEqual(entry.body, "cd ~/projects")

    def test_an_unknown_key_says_so(self):
        with self.assertRaises(self.shell.NotFound):
            self.shell.resolve(self.db, "nothing like this")

    def test_an_empty_query_is_refused(self):
        with self.assertRaises(self.shell.NotFound):
            self.shell.resolve(self.db, "   ")

    def test_a_file_entry_is_not_offered_to_the_shell(self):
        self.db.save(Entry(key="a picture", kind="image",
                           blob=b"\x89PNG", mime="image/png"))
        with self.assertRaises(self.shell.NotFound):
            self.shell.resolve(self.db, "a picture")

    def test_insert_is_what_happens_unless_asked_otherwise(self):
        self.assertEqual(self.shell.mode_of({}), "insert")
        self.assertEqual(self.shell.mode_of({"terminal_action": "run"}),
                         "run")
        self.assertEqual(self.shell.mode_of({"terminal_action": "???"}),
                         "insert")

    def test_every_shell_gets_a_function_that_defers_to_the_real_command(self):
        for name in ("bash", "zsh", "fish"):
            text = self.shell.snippet(name)
            self.assertIn("command tuckbox", text, name)
            self.assertIn("resolve", text, name)

    def test_an_unknown_shell_is_refused_by_name(self):
        with self.assertRaises(ValueError):
            self.shell.snippet("csh")

    def test_the_rc_line_matches_the_shell(self):
        self.assertIn("shell-init bash", self.shell.rc_line("bash"))
        self.assertIn("source", self.shell.rc_line("fish"))

    def test_the_rc_line_does_nothing_once_tuckbox_is_gone(self):
        """Otherwise every shell start would print an error after removal."""
        self.assertIn("command -v tuckbox", self.shell.rc_line("bash"))
        self.assertIn("command -v tuckbox", self.shell.rc_line("zsh"))
        self.assertIn("type -q tuckbox", self.shell.rc_line("fish"))


class TestDescriptionField(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Database(Path(self.tmp.name) / "d.db")
        self.addCleanup(self.db.close)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_a_description_survives_a_save(self):
        self.db.save(Entry(key="ports", body="ss -tulpn",
                           note="which process holds a port"))
        self.assertEqual(self.db.get_by_key("ports").note,
                         "which process holds a port")

    def test_it_defaults_to_nothing(self):
        self.db.save(Entry(key="plain", body="x"))
        self.assertEqual(self.db.get_by_key("plain").note, "")

    def test_it_leads_the_line_under_the_name(self):
        entry = Entry(key="ports", body="ss -tulpn", note="why", tags="net")
        self.assertTrue(entry.subtitle().startswith("why"))

    def test_the_line_copes_without_one(self):
        entry = Entry(key="ports", body="ss -tulpn", tags="net")
        self.assertIn("ss -tulpn", entry.subtitle())
        self.assertNotIn("·  ·", entry.subtitle())

    def test_it_is_never_searched(self):
        self.db.save(Entry(key="ports", body="ss", note="unique-note-word"))
        from tuckbox.search import search
        self.assertEqual(search(self.db.all_entries(), "unique-note-word"), [])


class TestPhraseKeys(unittest.TestCase):
    """Everything after the ? is the key, however it was typed."""

    def setUp(self):
        from tuckbox import shell
        self.shell = shell
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Database(Path(self.tmp.name) / "p.db")
        self.addCleanup(self.db.close)
        self.db.save(Entry(key="go to folder downloads", kind="command",
                           body="cd ~/Downloads"))
        self.db.save(Entry(key="go to downloads", kind="command",
                           body="cd ~/Downloads && ls"))

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_a_long_phrase_finds_its_entry(self):
        entry = self.shell.resolve(self.db, "go to folder downloads")
        self.assertEqual(entry.body, "cd ~/Downloads")

    def test_trailing_spaces_are_ignored(self):
        entry = self.shell.resolve(self.db, "go to downloads     ")
        self.assertEqual(entry.body, "cd ~/Downloads && ls")

    def test_leading_spaces_are_ignored(self):
        entry = self.shell.resolve(self.db, "   go to downloads")
        self.assertEqual(entry.body, "cd ~/Downloads && ls")

    def test_doubled_spaces_inside_are_ignored(self):
        entry = self.shell.resolve(self.db, "go  to   downloads")
        self.assertEqual(entry.body, "cd ~/Downloads && ls")

    def test_a_tab_counts_as_a_space(self):
        entry = self.shell.resolve(self.db, "go\tto\tdownloads")
        self.assertEqual(entry.body, "cd ~/Downloads && ls")

    def test_case_does_not_matter(self):
        entry = self.shell.resolve(self.db, "GO TO Downloads")
        self.assertEqual(entry.body, "cd ~/Downloads && ls")

    def test_the_longer_key_is_not_shadowed_by_the_shorter_one(self):
        """An exact phrase wins even though another key is a prefix of it."""
        entry = self.shell.resolve(self.db, "go to folder downloads")
        self.assertEqual(entry.key, "go to folder downloads")

    def test_tidy_leaves_a_normal_key_alone(self):
        self.assertEqual(self.shell.tidy("go to downloads"),
                         "go to downloads")

    def test_each_shell_takes_the_whole_line_after_the_question_mark(self):
        for name in ("bash", "zsh"):
            self.assertIn('"$*"', self.shell.snippet(name), name)
        self.assertIn("string join", self.shell.snippet("fish"))

    def test_zsh_turns_off_globbing_after_defining_the_function(self):
        text = self.shell.snippet("zsh")
        self.assertIn("noglob", text)
        self.assertLess(text.index("tuckbox() {"), text.index("alias"),
                        "the alias would expand inside the definition")


class TestDescriptionInLists(unittest.TestCase):
    def test_a_multiline_description_is_flattened_for_the_row(self):
        entry = Entry(key="k", body="b",
                      note="first line\nsecond line\n\nthird")
        line = entry.subtitle()
        self.assertNotIn("\n", line)
        self.assertIn("first line second line third", line)

    def test_a_very_long_description_is_cut(self):
        entry = Entry(key="k", body="b", note="word " * 60)
        self.assertLessEqual(len(entry.subtitle().split("·")[0].strip()), 70)


class TestFishQuirks(unittest.TestCase):
    """fish needs more care than the other two shells."""

    def setUp(self):
        from tuckbox import shell
        self.shell = shell

    def test_the_question_mark_is_tested_with_a_regex(self):
        """A glob test breaks once qmark-noglob is on, and fails silently."""
        text = self.shell.snippet("fish")
        self.assertIn("string match -qr", text)
        self.assertNotIn("string match -q '\\?*'", text)

    def test_both_ways_round_the_wildcard_are_offered(self):
        text = self.shell.snippet("fish")
        self.assertIn("qmark-noglob", text)
        self.assertIn('"?go to downloads"', text)

    def test_the_note_names_the_flag(self):
        note = self.shell.NOTES["fish"]
        self.assertIn("set -U fish_features qmark-noglob", note)

    def test_the_other_shells_need_no_note(self):
        self.assertNotIn("bash", self.shell.NOTES)
        self.assertNotIn("zsh", self.shell.NOTES)


class TestShellFunctionMarker(unittest.TestCase):
    """A shell opened before setup ran has no function, and cannot say so."""

    def setUp(self):
        from tuckbox import shell
        self.shell = shell

    def test_every_snippet_exports_the_marker(self):
        for name in ("bash", "zsh", "fish"):
            self.assertIn(self.shell.MARKER, self.shell.snippet(name), name)

    def test_the_marker_is_set_before_the_function_is_used(self):
        """It must survive even if the function body is never called."""
        for name in ("bash", "zsh", "fish"):
            text = self.shell.snippet(name)
            self.assertLess(text.index(self.shell.MARKER),
                            text.index("resolve"), name)

    def test_fish_sets_it_as_an_environment_variable(self):
        self.assertIn("set -gx TUCKBOX_SHELL_FUNCTION 1",
                      self.shell.snippet("fish"))

    def test_the_posix_shells_export_it(self):
        for name in ("bash", "zsh"):
            self.assertIn("export TUCKBOX_SHELL_FUNCTION=1",
                          self.shell.snippet(name), name)


class TestPasteBackendChoice(unittest.TestCase):
    """Having a tool installed is not the same as it working here."""

    def setUp(self):
        from tuckbox import clipboard
        self.clipboard = clipboard

    def _with(self, session, compositor, tools):
        return (
            mock.patch.object(self.clipboard, "session_type",
                              return_value=session),
            mock.patch("tuckbox.integration.compositor",
                       return_value=compositor),
            mock.patch("shutil.which",
                       side_effect=lambda n: f"/usr/bin/{n}"
                       if n in tools else None),
        )

    def _available(self, session, compositor, tools):
        a, b, c = self._with(session, compositor, tools)
        with a, b, c:
            return self.clipboard.paste_available()

    def test_wtype_is_chosen_on_a_wlroots_compositor(self):
        self.assertEqual(
            self._available("wayland", "sway", {"wtype", "ydotool"}), "wtype")

    def test_gnome_gets_ydotool_even_when_wtype_is_installed(self):
        """wtype speaks a protocol GNOME does not implement."""
        self.assertEqual(
            self._available("wayland", None, {"wtype", "ydotool"}), "ydotool")

    def test_x11_gets_xdotool(self):
        self.assertEqual(
            self._available("x11", None, {"xdotool", "ydotool"}), "xdotool")

    def test_nothing_installed_means_no_backend(self):
        self.assertIsNone(self._available("wayland", None, set()))

    def test_the_problem_names_the_tool_to_install(self):
        a, b, c = self._with("wayland", None, set())
        with a, b, c:
            self.assertIn("ydotool", self.clipboard.paste_problem())
        a, b, c = self._with("wayland", "sway", set())
        with a, b, c:
            self.assertIn("wtype", self.clipboard.paste_problem())
        a, b, c = self._with("x11", None, set())
        with a, b, c:
            self.assertIn("xdotool", self.clipboard.paste_problem())

    def test_ydotool_without_its_daemon_is_reported(self):
        a, b, c = self._with("wayland", None, {"ydotool"})
        with a, b, c, \
             mock.patch.object(self.clipboard, "_ydotoold_running",
                               return_value=False), \
             mock.patch("os.access", return_value=True), \
             mock.patch("pathlib.Path.exists", return_value=True):
            self.assertIn("ydotoold", self.clipboard.paste_problem())

    def test_a_working_setup_reports_no_problem(self):
        a, b, c = self._with("x11", None, {"xdotool"})
        with a, b, c:
            self.assertIsNone(self.clipboard.paste_problem())


class TestFocusPolicyReport(unittest.TestCase):
    """A desktop set to 'strict' overrides anything the app can do."""

    def _gsettings(self, value, code=0):
        from tuckbox import integration
        result = mock.Mock(returncode=code, stdout=f"'{value}'\n")
        return mock.patch.object(integration.subprocess, "run",
                                 return_value=result)

    def test_smart_is_reported_without_a_complaint(self):
        from tuckbox import integration
        with self._gsettings("smart"):
            self.assertEqual(integration.focus_policy(), ("smart", None))

    def test_strict_names_the_setting_and_how_to_change_it(self):
        from tuckbox import integration
        with self._gsettings("strict"):
            value, trouble = integration.focus_policy()
        self.assertEqual(value, "strict")
        self.assertIn("focus-new-windows", trouble)
        self.assertIn("smart", trouble)

    def test_a_desktop_without_gsettings_says_nothing(self):
        from tuckbox import integration
        with mock.patch.object(integration.subprocess, "run",
                               side_effect=FileNotFoundError):
            self.assertEqual(integration.focus_policy(), ("unknown", None))

    def test_a_failed_lookup_says_nothing(self):
        from tuckbox import integration
        with self._gsettings("", code=1):
            self.assertEqual(integration.focus_policy(), ("unknown", None))


class TestManualContent(unittest.TestCase):
    """The manual is prose, but its shape still has to hold."""

    def setUp(self):
        from tuckbox import manual
        self.manual = manual

    def test_every_section_has_a_heading_and_something_in_it(self):
        for heading, blocks in self.manual.SECTIONS:
            self.assertTrue(heading.strip(), "a section has no heading")
            self.assertTrue(blocks, f"{heading!r} is empty")

    def test_every_block_is_a_kind_the_renderer_knows(self):
        known = {"p", "h", "list", "rows", "tip", "image"}
        for heading, blocks in self.manual.SECTIONS:
            for kind, _content in blocks:
                self.assertIn(kind, known, f"{heading}: unknown block {kind}")

    def test_row_blocks_are_pairs_of_real_text(self):
        for heading, blocks in self.manual.SECTIONS:
            for kind, content in blocks:
                if kind != "rows":
                    continue
                for pair in content:
                    self.assertEqual(len(pair), 2, f"{heading}: not a pair")
                    term, meaning = pair
                    self.assertTrue(term.strip(), f"{heading}: blank term")
                    self.assertTrue(meaning.strip(),
                                    f"{heading}: {term} explains nothing")

    def test_no_markup_leaks_into_the_prose(self):
        """render() escapes, so raw tags here would show up literally."""
        for heading, blocks in self.manual.SECTIONS:
            for kind, content in blocks:
                if kind == "image":
                    continue
                texts = ([content] if isinstance(content, str)
                         else [t for pair in content for t in pair]
                         if kind == "rows" else list(content))
                for text in texts:
                    self.assertNotIn("<b>", text, f"{heading}: markup in text")
                    self.assertNotIn("</", text, f"{heading}: markup in text")

    def test_every_picture_the_manual_names_is_actually_shipped(self):
        """A missing file is skipped silently, so nothing else catches it."""
        import pathlib as _p

        assets = _p.Path(self.manual.__file__).parent / "assets" / "manual"
        named = [content[0]
                 for _heading, blocks in self.manual.SECTIONS
                 for kind, content in blocks if kind == "image"]
        self.assertTrue(named, "the manual has no pictures at all")
        for name in named:
            self.assertTrue((assets / name).is_file(),
                            f"manual names {name}, which is not in assets")

    def test_pictures_carry_a_caption(self):
        for _heading, blocks in self.manual.SECTIONS:
            for kind, content in blocks:
                if kind != "image":
                    continue
                name, caption = content
                self.assertTrue(caption.strip(), f"{name} has no caption")

    def test_the_manual_documents_every_setting_that_exists(self):
        """The thing most likely to rot: a setting added and not written up.

        Pulls the switch and field labels straight out of the settings
        page source and checks each one is named somewhere in the manual.
        """
        import pathlib
        import re

        source = (pathlib.Path(self.manual.__file__).parent
                  / "ui_settings.py").read_text("utf-8")
        start = source.index("def _build_settings_page")
        end = source.index("def ", source.index("return scroller", start))
        page = source[start:end]

        labels = set(re.findall(r'_switch_row\(\s*self\.\w+,\s*"([^"]+)"', page))
        labels |= set(re.findall(r'_field\(\s*\n?\s*"([^"]+)"', page))
        self.assertGreater(len(labels), 8, "label scrape found almost nothing")

        documented = " ".join(
            term + " " + meaning
            for _heading, blocks in self.manual.SECTIONS
            for kind, content in blocks if kind == "rows"
            for term, meaning in content
        )
        missing = [l for l in labels if l not in documented]
        self.assertEqual(missing, [],
                         f"settings with no entry in the manual: {missing}")


class TestUsageCounting(unittest.TestCase):
    """Ranking is only as good as the paths that feed it."""

    def setUp(self):
        import tempfile
        from tuckbox.db import Database
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Database(Path(self.tmp.name) / "t.db")
        self.addCleanup(self.db.close)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def _add(self, key, uses=0):
        from tuckbox.db import Entry
        entry_id = self.db.save(Entry(key=key, kind="text", body=key))
        for _ in range(uses):
            self.db.bump_use(entry_id)
        return entry_id

    def test_bump_use_counts_and_timestamps(self):
        entry_id = self._add("alpha")
        self.db.bump_use(entry_id)
        again = self.db.get(entry_id)
        self.assertEqual(again.uses, 1)
        self.assertGreater(again.last_used, 0)

    def test_an_empty_query_ranks_by_usage(self):
        from tuckbox.search import search
        self._add("rare", uses=0)
        self._add("common", uses=9)
        self._add("sometimes", uses=3)
        order = [e.key for e in search(self.db.all_entries(), "", limit=10)]
        self.assertEqual(order, ["common", "sometimes", "rare"])

    def test_usage_breaks_ties_but_does_not_beat_relevance(self):
        """A heavily used entry must not outrank an exact name match."""
        from tuckbox.search import search
        self._add("zebra", uses=99)
        self._add("ant", uses=0)
        order = [e.key for e in search(self.db.all_entries(), "ant", limit=10)]
        self.assertEqual(order[0], "ant")

    def test_two_equal_matches_are_split_by_usage(self):
        from tuckbox.search import search
        self._add("note alpha", uses=0)
        self._add("note beta", uses=5)
        order = [e.key for e in search(self.db.all_entries(), "note", limit=10)]
        self.assertEqual(order[0], "note beta")


class TestClipboardQueue(unittest.TestCase):
    """Handing one entry over a part at a time."""

    def setUp(self):
        from tuckbox.queue import Queue
        self.q = Queue()

    def test_blank_lines_and_padding_are_not_parts(self):
        from tuckbox.queue import split_parts
        self.assertEqual(split_parts("user\n\n  pass  \n\n"), ["user", "pass"])

    def test_a_single_line_is_not_a_queue(self):
        """Starting one would leave a pending state nothing can advance."""
        self.assertIsNone(self.q.start(1, "pin", "4815"))
        self.assertIsNone(self.q.start(1, "blank", "  \n  "))
        self.assertIsNone(self.q.peek())

    def test_parts_come_out_in_order_and_then_stop(self):
        first, _ = self.q.start(1, "gmail", "me@x.com\nhunter2\n2FA")
        self.assertEqual(first, "me@x.com")
        self.assertEqual(self.q.take_next()[0], "hunter2")
        self.assertEqual(self.q.take_next()[0], "2FA")
        self.assertIsNone(self.q.take_next())
        self.assertIsNone(self.q.peek())

    def test_the_counter_names_the_part_just_handed_over(self):
        _first, pending = self.q.start(1, "gmail", "a\nb\nc")
        self.assertEqual(pending.position, "1 of 3")
        self.assertEqual(pending.next_position, "2 of 3")
        _part, pending = self.q.take_next()
        self.assertEqual(pending.position, "2 of 3")

    def test_a_forgotten_queue_goes_stale(self):
        from tuckbox.queue import STALE_SECONDS
        self.q.start(1, "gmail", "a\nb")
        self.assertIsNotNone(self.q.peek())
        later = time.time() + STALE_SECONDS + 1
        self.assertIsNone(self.q.peek(now=later),
                          "a pending password must not wait indefinitely")

    def test_starting_another_entry_replaces_the_queue(self):
        self.q.start(1, "first", "a\nb\nc")
        self.q.start(2, "second", "x\ny")
        pending = self.q.peek()
        self.assertEqual(pending.key, "second")
        self.assertEqual(pending.next_position, "2 of 2")

    def test_clear_abandons_it(self):
        self.q.start(1, "gmail", "a\nb")
        self.q.clear()
        self.assertIsNone(self.q.peek())

    def test_the_queued_flag_survives_a_round_trip(self):
        import tempfile
        from tuckbox.db import Database, Entry
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "q.db")
            self.addCleanup(db.close)
            eid = db.save(Entry(key="login", kind="text",
                                body="user\npass", queued=True))
            self.assertTrue(db.get(eid).queued)
            stored = db.get(eid)
            stored.queued = False
            db.save(stored)
            self.assertFalse(db.get(eid).queued)
            db.close()


class TestSheetFlags(unittest.TestCase):
    """Switches carried in from a spreadsheet."""

    def test_truthy_reads_what_people_actually_type(self):
        from tuckbox.sheets import truthy
        for yes in ("yes", "Y", "TRUE", "1", "on", "x", "✓"):
            self.assertIs(truthy(yes), True, yes)
        for no in ("", "no", "FALSE", "0", "off", "-"):
            self.assertIs(truthy(no), False, no)

    def test_an_unrecognised_cell_is_not_guessed(self):
        from tuckbox.sheets import truthy
        self.assertIsNone(truthy("maybe"))
        self.assertIsNone(truthy("later"))

    def test_the_template_rows_are_all_the_same_width(self):
        from tuckbox.sheets import TEMPLATE_ROWS
        widths = {len(row) for row in TEMPLATE_ROWS}
        self.assertEqual(len(widths), 1, f"ragged template: {widths}")

    def _import(self, rows):
        import csv
        import tempfile
        from tuckbox import config, sheets
        from tuckbox.db import Database
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "in.csv"
        with open(path, "w", newline="") as fh:
            csv.writer(fh).writerows(rows)
        db = Database(Path(tmp.name) / "s.db")
        self.addCleanup(db.close)
        report = sheets.import_sheet(db, str(path),
                                     settings=dict(config.DEFAULTS),
                                     create_kinds=True)
        return db, report

    def test_the_queue_column_is_read(self):
        db, report = self._import([
            ["key", "type", "body", "queue"],
            ["login", "text", "user\npass", "yes"],
            ["plain", "text", "hello", "no"],
        ])
        by_key = {e.key: e for e in db.all_entries()}
        self.assertTrue(by_key["login"].queued)
        self.assertFalse(by_key["plain"].queued)
        self.assertEqual(report.queued, 1)

    def test_a_runnable_row_is_flagged_in_the_summary(self):
        """A sheet can arrive by email; this must never pass unremarked."""
        db, report = self._import([
            ["key", "type", "body", "run"],
            ["ports", "command", "ss -tulpn", "true"],
        ])
        self.assertTrue(db.get_by_key("ports").exec_ok)
        self.assertEqual(report.runnable, 1)
        self.assertIn("runnable", report.summary())
        self.assertIn("⚠", report.summary())

    def test_runnable_needs_the_command_type(self):
        db, _report = self._import([
            ["key", "type", "body", "run"],
            ["notes", "text", "just text", "yes"],
        ])
        self.assertFalse(db.get_by_key("notes").exec_ok)

    def test_an_unclear_flag_is_reported_not_guessed(self):
        db, report = self._import([
            ["key", "type", "body", "queue"],
            ["thing", "text", "a\nb", "maybe"],
        ])
        self.assertFalse(db.get_by_key("thing").queued)
        self.assertIn("unclear", report.summary())

    def test_queued_survives_a_pack_round_trip_but_exec_ok_does_not(self):
        import tempfile
        from tuckbox import packs
        from tuckbox.db import Database, Entry
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        src = Database(Path(tmp.name) / "a.db")
        self.addCleanup(src.close)
        src.save(Entry(key="login", kind="command", body="user\npass",
                       queued=True, exec_ok=True))
        out = Path(tmp.name) / "p.tuckbox"
        packs.export_pack(src, out, name="t")
        src.close()

        dst = Database(Path(tmp.name) / "b.db")
        self.addCleanup(dst.close)
        packs.import_pack(dst, out)
        # Imported entries are namespaced under the pack name, so they
        # cannot collide with anything already in the library.
        got = dst.get_by_key("t/login")
        self.assertTrue(got.queued, "line-by-line is harmless, keep it")
        self.assertFalse(got.exec_ok, "packs must import inert")
        dst.close()


class TestQueuedPreview(unittest.TestCase):
    """A queued entry is often a login. Its content must not be on show."""

    def test_the_preview_counts_parts_instead_of_printing_them(self):
        from tuckbox.db import Entry
        entry = Entry(key="gmail", note="Work account",
                      body="me@example.com\nhunter2\n2FA-9931",
                      queued=True, tags="login")
        line = entry.subtitle()
        self.assertNotIn("hunter2", line)
        self.assertNotIn("me@example.com", line)
        self.assertIn("3 parts", line)
        self.assertIn("Work account", line, "the description still shows")
        self.assertIn("login", line, "keywords still show")

    def test_an_ordinary_entry_still_previews_its_content(self):
        from tuckbox.db import Entry
        entry = Entry(key="addr", body="14 Royal Road\nCurepipe")
        self.assertIn("Royal Road", entry.subtitle())

    def test_blank_lines_do_not_inflate_the_count(self):
        from tuckbox.db import Entry
        entry = Entry(key="x", body="a\n\n\nb\n", queued=True)
        self.assertIn("2 parts", entry.subtitle())


class TestRunFlagIsNeverSilentlyDropped(unittest.TestCase):
    """Running is tied to the type literally named 'command'."""

    def _import(self, rows):
        import csv
        import tempfile
        from tuckbox import config, sheets
        from tuckbox.db import Database
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "in.csv"
        with open(path, "w", newline="") as fh:
            csv.writer(fh).writerows(rows)
        db = Database(Path(tmp.name) / "s.db")
        self.addCleanup(db.close)
        return db, sheets.import_sheet(db, str(path),
                                       settings=dict(config.DEFAULTS),
                                       create_kinds=True)

    def test_a_plural_type_name_is_reported_not_swallowed(self):
        """'Commands' is the name a person would naturally choose."""
        db, report = self._import([
            ["key", "type", "body", "run"],
            ["restart nginx", "Commands", "systemctl restart nginx", "yes"],
        ])
        self.assertFalse(db.get_by_key("restart nginx").exec_ok)
        self.assertIn("run ignored", report.summary())
        self.assertIn("restart nginx", report.summary())

    def test_the_exact_type_still_works(self):
        db, report = self._import([
            ["key", "type", "body", "run"],
            ["ports", "command", "ss -tulpn", "yes"],
        ])
        self.assertTrue(db.get_by_key("ports").exec_ok)
        self.assertEqual(report.ignored_run, [])


try:
    import gi as _gi_probe

    _gi_probe.require_version("Gtk", "4.0")
    import tuckbox.served

    HAVE_GTK = tuckbox.served is not None
except Exception:  # noqa: BLE001 - any failure here means no GTK
    HAVE_GTK = False


@unittest.skipUnless(HAVE_GTK, "PyGObject/GTK4 not available")
class TestServedClipboardGrace(unittest.TestCase):
    """A read moments after copying is a clipboard manager, not a paste."""

    def _served(self):
        from tuckbox import served
        # No display needed: the grace rule is arithmetic on a timestamp.
        obj = served.ServedClipboard.__new__(served.ServedClipboard)
        obj._clipboard = None
        obj._provider = object()
        obj._changed_handler = None
        obj._served_at = 0.0
        obj.on_paste = None
        obj.on_lost = None
        return obj, served

    def test_an_instant_read_is_ignored(self):
        import time as _t
        obj, served = self._served()
        seen = []
        obj.on_paste = lambda: seen.append(1)
        obj._served_at = _t.monotonic()
        obj._on_read()
        self.assertEqual(seen, [], "a manager's read must not advance")

    def test_a_read_after_the_grace_window_counts(self):
        import time as _t
        obj, served = self._served()
        seen = []
        obj.on_paste = lambda: seen.append(1)
        obj._served_at = _t.monotonic() - served.GRACE_SECONDS - 0.1
        obj._on_read()
        self.assertEqual(seen, [1])

    def test_a_read_with_nothing_served_does_nothing(self):
        obj, _served = self._served()
        obj._provider = None
        seen = []
        obj.on_paste = lambda: seen.append(1)
        obj._on_read()
        self.assertEqual(seen, [])

    def test_losing_the_clipboard_reports_once_and_stops(self):
        obj, _served = self._served()
        lost = []
        obj.on_lost = lambda: lost.append(1)

        class FakeClipboard:
            def get_content(self):
                return "something else entirely"

        obj._on_changed(FakeClipboard())
        obj._on_changed(FakeClipboard())
        self.assertEqual(lost, [1], "losing it twice is still losing it once")

    def test_our_own_set_content_is_not_a_loss(self):
        obj, _served = self._served()
        lost = []
        obj.on_lost = lambda: lost.append(1)

        class FakeClipboard:
            def __init__(self, provider):
                self._p = provider

            def get_content(self):
                return self._p

        obj._on_changed(FakeClipboard(obj._provider))
        self.assertEqual(lost, [])


class TestUpdateManifest(unittest.TestCase):
    """Reading app-update.txt and deciding whether it offers anything."""

    def setUp(self):
        from tuckbox import updates
        self.updates = updates

    def test_version_ordering_is_numeric_not_alphabetical(self):
        self.assertTrue(self.updates.is_newer("1.10.0", "1.9.0"))
        self.assertFalse(self.updates.is_newer("1.9.0", "1.10.0"))
        self.assertTrue(self.updates.is_newer("2.0", "1.99.99"))

    def test_the_same_version_is_not_newer(self):
        self.assertFalse(self.updates.is_newer("1.1.0", "1.1.0"))
        self.assertFalse(self.updates.is_newer("1.1", "1.1.0"))

    def test_a_leading_v_is_tolerated(self):
        self.assertTrue(self.updates.is_newer("v1.2.0", "1.1.9"))

    def test_headings_and_notes_are_read(self):
        text = (
            "# a comment, ignored\n"
            "\n"
            "## 1.2.0 - 2027-01-02\n"
            "- did a thing\n"
            "- did another\n"
            "\n"
            "## 1.1.0 - 2026-12-20\n"
            "- the first thing\n"
        )
        releases = self.updates.parse(text)
        self.assertEqual([r.version for r in releases], ["1.2.0", "1.1.0"])
        self.assertEqual(releases[0].date, "2027-01-02")
        self.assertEqual(releases[0].notes, ["did a thing", "did another"])

    def test_a_wrapped_note_stays_one_note(self):
        """So the file can be kept inside 79 columns."""
        text = ("## 1.0.0 - 2026-01-01\n"
                "- a change described at some\n"
                "  length over two lines\n"
                "- a short one\n")
        notes = self.updates.parse(text)[0].notes
        self.assertEqual(notes,
                         ["a change described at some length over two lines",
                          "a short one"])

    def test_releases_come_back_newest_first_whatever_the_file_order(self):
        text = "## 1.0.0 - a\n- x\n\n## 1.3.0 - b\n- y\n\n## 1.1.0 - c\n- z\n"
        order = [r.version for r in self.updates.parse(text)]
        self.assertEqual(order, ["1.3.0", "1.1.0", "1.0.0"])

    def test_an_empty_file_offers_nothing_and_says_why(self):
        found, problem = self.updates.check(
            "1.0.0", url=Path(__file__).parent.as_uri() + "/does-not-exist")
        self.assertEqual(found, [])
        self.assertTrue(problem)

    def test_the_shipped_manifest_parses_and_matches_the_version(self):
        """Pagesmith's own file warns about exactly this drift."""
        from tuckbox import __version__

        manifest = Path(__file__).resolve().parent.parent / "app-update.txt"
        releases = self.updates.parse(manifest.read_text("utf-8"))
        self.assertTrue(releases, "app-update.txt lists no versions")
        self.assertEqual(
            releases[0].version, __version__,
            "the newest version in app-update.txt must match __version__, "
            "or the app offers an update that is already installed",
        )
        for release in releases:
            self.assertTrue(release.notes, f"{release.version} has no notes")

    def test_nothing_is_offered_when_you_are_on_the_newest(self):
        from tuckbox import __version__

        manifest = Path(__file__).resolve().parent.parent / "app-update.txt"
        found, problem = self.updates.check(__version__,
                                            url=manifest.as_uri())
        self.assertEqual(problem, "")
        self.assertEqual(found, [])

    def test_the_upgrade_command_targets_the_repository(self):
        command = self.updates.upgrade_command("/usr/bin/python3")
        self.assertIn("pip", command)
        self.assertIn("--upgrade", command)
        self.assertTrue(command[-1].startswith("git+https://github.com/"))
        self.assertIn("tuckbox", command[-1])

    def test_the_upgrade_installs_the_released_tag(self):
        command = self.updates.upgrade_command("/usr/bin/python3", "1.4.0")
        self.assertTrue(command[-1].endswith("@v1.4.0"))


class TestShortcutReadback(unittest.TestCase):
    """What the desktop has bound, not what our settings file believes."""

    def _desktop(self, bindings):
        """bindings: {path: (command, accelerator)}."""
        from tuckbox import shortcuts

        def fake(*args):
            if args[:3] == ("get", shortcuts.GNOME_SCHEMA,
                            "custom-keybindings"):
                listed = ", ".join(f"'{p}'" for p in bindings)
                return (True, f"[{listed}]")
            if args[0] == "get" and args[1].startswith(shortcuts.GNOME_CUSTOM):
                path = args[1].split(":", 1)[1]
                command, accel = bindings.get(path, ("", ""))
                return (True, f"'{command if args[2] == 'command' else accel}'")
            return (True, "")

        return mock.patch.multiple(
            shortcuts,
            is_gnome=mock.DEFAULT,
            _gsettings=mock.DEFAULT,
        ), fake

    def _current(self, bindings):
        from tuckbox import shortcuts
        patcher, fake = self._desktop(bindings)
        with patcher as patched:
            patched["is_gnome"].return_value = True
            patched["_gsettings"].side_effect = fake
            return shortcuts.current_binding()

    def test_tuckboxs_own_slot_is_read_back(self):
        from tuckbox import shortcuts
        self.assertEqual(
            self._current({shortcuts.GNOME_PATH:
                           ("/home/me/.local/bin/tuckbox pick",
                            "<Ctrl><Alt>space")}),
            "<Ctrl><Alt>space")

    def test_a_shortcut_added_by_hand_is_found_too(self):
        """The bug: GNOME puts a hand-made one in custom0, not ours, so
        looking only at our own slot reported nothing while the key
        worked perfectly well."""
        custom0 = ("/org/gnome/settings-daemon/plugins/media-keys/"
                   "custom-keybindings/custom0/")
        self.assertEqual(
            self._current({custom0: ("tuckbox pick", "<Ctrl><Shift>q")}),
            "<Ctrl><Shift>q")

    def test_somebody_elses_shortcut_is_not_claimed(self):
        other = ("/org/gnome/settings-daemon/plugins/media-keys/"
                 "custom-keybindings/custom0/")
        self.assertEqual(
            self._current({other: ("gnome-terminal", "<Ctrl><Alt>t")}), "")

    def test_an_empty_binding_is_not_a_shortcut(self):
        from tuckbox import shortcuts
        for empty in ("", "@as []", "[]"):
            self.assertEqual(
                self._current({shortcuts.GNOME_PATH:
                               ("tuckbox pick", empty)}), "", repr(empty))

    def test_nothing_bound_at_all(self):
        self.assertEqual(self._current({}), "")

    def test_other_desktops_are_not_guessed_at(self):
        from tuckbox import shortcuts
        with mock.patch.object(shortcuts, "is_gnome", return_value=False):
            self.assertEqual(shortcuts.current_binding(), "")


class TestQueueAdvanceSetting(unittest.TestCase):
    """One setting, because two would both fire and skip a part."""

    def test_the_default_is_to_advance_as_you_paste(self):
        from tuckbox import config
        self.assertEqual(config.DEFAULTS["queue_advance"], "paste")

    def test_the_old_two_switches_are_gone(self):
        """They could both advance one queue, which skipped parts."""
        from tuckbox import config
        self.assertNotIn("queue_auto_advance", config.DEFAULTS)
        self.assertNotIn("queue_shortcut_next", config.DEFAULTS)

    def test_every_reader_falls_back_to_the_same_default(self):
        """A call site defaulting differently would behave differently
        for anyone whose settings file predates the setting."""
        import re

        from tuckbox import config

        root = Path(__file__).resolve().parent.parent / "tuckbox"
        source = "".join((root / name).read_text("utf-8") for name in
                         ("app.py", "ui_picker.py", "ui_manager.py",
                          "ui_editor.py", "ui_selection.py",
                          "ui_settings.py"))
        fallbacks = set(re.findall(
            r'\.get\(\s*"queue_advance"\s*,\s*"(\w+)"\s*\)', source))
        self.assertTrue(fallbacks, "no call site reads queue_advance")
        self.assertEqual(fallbacks, {config.DEFAULTS["queue_advance"]},
                         f"call sites disagree with DEFAULTS: {fallbacks}")


class TestPasteProblemIsSurfaced(unittest.TestCase):
    """A broken paste setup must never look healthy."""

    def test_installed_is_not_the_same_as_working(self):
        """ydotool present but its daemon dead: available, yet broken."""
        from tuckbox import clipboard
        with mock.patch.object(clipboard, "session_type",
                               return_value="wayland"), \
             mock.patch("tuckbox.integration.compositor", return_value=None), \
             mock.patch("shutil.which",
                        side_effect=lambda n: "/usr/bin/ydotool"
                        if n == "ydotool" else None), \
             mock.patch("pathlib.Path.exists", return_value=True), \
             mock.patch("os.access", return_value=True), \
             mock.patch.object(clipboard, "_ydotoold_running",
                               return_value=False):
            self.assertEqual(clipboard.paste_available(), "ydotool")
            self.assertIn("ydotoold", clipboard.paste_problem())

    def test_not_being_in_the_group_is_named(self):
        from tuckbox import clipboard
        with mock.patch.object(clipboard, "session_type",
                               return_value="wayland"), \
             mock.patch("tuckbox.integration.compositor", return_value=None), \
             mock.patch("shutil.which",
                        side_effect=lambda n: "/usr/bin/ydotool"
                        if n == "ydotool" else None), \
             mock.patch("pathlib.Path.exists", return_value=True), \
             mock.patch("os.access", return_value=False):
            problem = clipboard.paste_problem()
            self.assertIn("/dev/uinput", problem)

    def test_a_working_setup_reports_nothing(self):
        from tuckbox import clipboard
        with mock.patch.object(clipboard, "session_type",
                               return_value="x11"), \
             mock.patch("tuckbox.integration.compositor", return_value=None), \
             mock.patch("shutil.which",
                        side_effect=lambda n: "/usr/bin/xdotool"
                        if n == "xdotool" else None):
            self.assertIsNone(clipboard.paste_problem())


class TestPasteProbe(unittest.TestCase):
    """Running the tool, rather than reasoning about it."""

    def _probe(self, backend, returncode=0, stderr=""):
        from tuckbox import clipboard
        result = mock.Mock(returncode=returncode, stderr=stderr, stdout="")
        with mock.patch.object(clipboard, "paste_available",
                               return_value=backend), \
             mock.patch.object(clipboard.subprocess, "run",
                               return_value=result):
            return clipboard.paste_probe()

    def test_a_working_tool_says_so(self):
        works, said = self._probe("xdotool")
        self.assertTrue(works)
        self.assertIn("xdotool", said)

    def test_a_failing_tool_passes_on_what_it_said(self):
        works, said = self._probe(
            "ydotool", returncode=1,
            stderr="failed to connect socket /tmp/.ydotool_socket")
        self.assertFalse(works)
        self.assertIn("socket", said)

    def test_a_socket_failure_suggests_the_restart(self):
        _works, said = self._probe(
            "ydotool", returncode=1, stderr="failed to connect socket")
        self.assertIn("systemctl --user restart ydotool", said)

    def test_no_backend_falls_back_to_the_reasoned_answer(self):
        from tuckbox import clipboard
        with mock.patch.object(clipboard, "paste_available",
                               return_value=None), \
             mock.patch.object(clipboard, "paste_problem",
                               return_value="no paste tool installed"):
            works, said = clipboard.paste_probe()
        self.assertFalse(works)
        self.assertIn("no paste tool", said)

    def test_a_hung_tool_is_not_a_success(self):
        from tuckbox import clipboard
        with mock.patch.object(clipboard, "paste_available",
                               return_value="ydotool"), \
             mock.patch.object(
                 clipboard.subprocess, "run",
                 side_effect=clipboard.subprocess.TimeoutExpired("x", 10)):
            works, said = clipboard.paste_probe()
        self.assertFalse(works)
        self.assertIn("hung", said)


class TestYdotoolSocket(unittest.TestCase):
    """Client and daemon ship different socket defaults often enough."""

    def test_an_existing_setting_is_respected(self):
        from tuckbox import clipboard
        with mock.patch.dict("os.environ",
                             {"YDOTOOL_SOCKET": "/custom/sock"}, clear=False):
            self.assertEqual(clipboard.ydotool_env()["YDOTOOL_SOCKET"],
                             "/custom/sock")

    def test_the_runtime_socket_is_found(self):
        import tempfile
        from tuckbox import clipboard
        with tempfile.TemporaryDirectory() as tmp:
            sock = Path(tmp) / ".ydotool_socket"
            sock.touch()
            env = {"XDG_RUNTIME_DIR": tmp}
            with mock.patch.dict("os.environ", env, clear=True):
                self.assertEqual(clipboard.ydotool_env()["YDOTOOL_SOCKET"],
                                 str(sock))

    def test_nothing_is_invented_when_no_socket_exists(self):
        from tuckbox import clipboard
        with mock.patch.dict("os.environ",
                             {"XDG_RUNTIME_DIR": "/nonexistent"}, clear=True), \
             mock.patch("pathlib.Path.exists", return_value=False):
            self.assertNotIn("YDOTOOL_SOCKET", clipboard.ydotool_env())


@unittest.skipUnless(HAVE_GTK, "PyGObject/GTK4 not available")
class TestWaylandCannotHoldTheClipboard(unittest.TestCase):
    """Setting the selection needs an input serial the picker has lost.

    Verified against a real compositor: serve() reported success while
    wl-paste still returned the previous contents, so every part of a
    multi-part entry went nowhere.
    """

    def _served(self, session):
        from tuckbox import served
        obj = served.ServedClipboard.__new__(served.ServedClipboard)
        obj._clipboard = object()
        obj._provider = None
        obj._changed_handler = None
        obj._served_at = 0.0
        obj.on_paste = None
        obj.on_lost = None
        with mock.patch("tuckbox.clipboard.session_type",
                        return_value=session):
            return obj.available

    def test_wayland_cannot_hold_it(self):
        self.assertFalse(self._served("wayland"))

    def test_x11_can(self):
        self.assertTrue(self._served("x11"))

    def test_no_display_cannot(self):
        from tuckbox import served
        obj = served.ServedClipboard.__new__(served.ServedClipboard)
        obj._clipboard = None
        self.assertFalse(obj.available)


class OnlyCommandShips(unittest.TestCase):
    """Nothing but Command should exist in a library nobody has touched."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Database(str(Path(self.tmp.name) / "fresh.db"))
        self.addCleanup(self.db.close)
        self.settings = dict(config.DEFAULTS)

    def _types(self):
        return kinds.all_kinds(self.settings, list(self.db.kind_counts()))

    def test_a_fresh_library_shows_command_alone(self):
        self.assertEqual(self._types(), ["command"])

    def test_seeding_adds_no_new_types(self):
        """The examples used to bring emoji, template and text with them."""
        added = seed_examples(self.db)
        self.assertGreater(added, 0)
        self.assertEqual(self._types(), ["command"])

    def test_nothing_seeded_is_set_to_run(self):
        seed_examples(self.db)
        self.assertEqual([e.key for e in self.db.all_entries() if e.exec_ok],
                         [])

    def test_an_entry_with_no_type_given_lands_in_command(self):
        """Any other default would invent a type that does not exist."""
        self.assertEqual(Entry(key="k", body="b").kind, kinds.RUNNABLE)

    def test_only_command_has_a_shipped_label(self):
        self.assertEqual(set(kinds.BUILTIN_LABELS), {"command"})

    def test_only_command_has_a_shipped_colour(self):
        own = kinds.colour("command")
        self.assertTrue(own.startswith("#"))
        # Anything else is hashed from its name, so two different names
        # must not come back with the stock colour.
        self.assertNotEqual(kinds.colour("text"), own)
        self.assertNotEqual(kinds.colour("emoji"), own)

    def test_a_type_named_text_is_just_a_type(self):
        """No special label, no special colour, nothing shipped."""
        key, err = kinds.add_custom(self.settings, "text")
        self.assertIsNone(err)
        self.assertEqual(key, "text")
        self.assertEqual(kinds.label("text"), "text")
        self.assertEqual(kinds.icon("text", self.settings), kinds.DEFAULT_ICON)
