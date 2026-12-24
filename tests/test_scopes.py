"""Where a search looks, and what the funnel offers."""

__import__("support")  # keeps the tests off this machine
import unittest

from tuckbox import config

try:
    from tuckbox import ui_scopes
    HAVE_GTK = True
except Exception:          # no GTK in this interpreter
    HAVE_GTK = False


@unittest.skipUnless(HAVE_GTK, "needs GTK")
class ScopeFields(unittest.TestCase):

    def test_default_is_the_key_alone(self):
        self.assertEqual(ui_scopes.DEFAULT_FIELDS, ("key",))

    def test_settings_agree_with_the_module(self):
        """A fresh install searches the key only, nothing more."""
        self.assertEqual(list(config.DEFAULTS["search_fields"]),
                         list(ui_scopes.DEFAULT_FIELDS))

    def test_nothing_chosen_falls_back_to_the_default(self):
        self.assertEqual(ui_scopes.normalise([]), ("key",))
        self.assertEqual(ui_scopes.normalise(None), ("key",))

    def test_junk_is_dropped(self):
        self.assertEqual(ui_scopes.normalise(["key", "nonsense"]), ("key",))

    def test_order_is_the_shown_order_not_the_stored_one(self):
        self.assertEqual(ui_scopes.normalise(["kind", "key"]), ("key", "kind"))

    def test_all_three_survive(self):
        self.assertEqual(ui_scopes.normalise(["key", "tags", "kind"]),
                         ("key", "tags", "kind"))

    def test_every_scope_is_a_field_search_understands(self):
        from tuckbox.search import FIELDS
        for field in ui_scopes.ALL_FIELDS:
            self.assertIn(field, FIELDS, f"search() cannot look in {field}")

    def test_each_scope_has_a_name_and_a_reason(self):
        for field, label, hint in ui_scopes.SCOPES:
            self.assertTrue(label.strip())
            self.assertTrue(hint.strip())

    def test_describe_reads_like_a_sentence(self):
        self.assertEqual(ui_scopes.describe(("key",)), "search key")
        self.assertEqual(ui_scopes.describe(("key", "tags")),
                         "search key and keywords")
        self.assertEqual(ui_scopes.describe(("key", "tags", "kind")),
                         "search key, keywords and type")


if __name__ == "__main__":
    unittest.main()
