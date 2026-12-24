"""Uninstalling has to give the keyboard shortcuts back."""

__import__("support")  # keeps the tests off this machine
import unittest
from unittest import mock

from tuckbox import integration, shortcuts


class RemoveShortcuts(unittest.TestCase):

    def _run(self, unbind, bound=("<Ctrl><Shift>q", "<Ctrl><Shift>l")):
        answers = dict(zip(shortcuts.ACTIONS, bound))
        with mock.patch.object(shortcuts, "unbind", unbind), \
             mock.patch.object(shortcuts, "current_binding",
                               lambda a="pick": answers.get(a, "")):
            return integration.remove_shortcuts()

    def test_both_the_picker_and_the_library_are_unbound(self):
        """A key left bound would do nothing, with no app to explain it."""
        seen = []
        self._run(lambda action="pick": seen.append(action))
        self.assertEqual(set(seen), set(shortcuts.ACTIONS))

    def test_it_says_which_keys_it_gave_back(self):
        notes = self._run(lambda action="pick": None)
        joined = " ".join(notes)
        self.assertIn("<Ctrl><Shift>q", joined)
        self.assertIn("<Ctrl><Shift>l", joined)

    def test_nothing_bound_is_said_plainly(self):
        notes = self._run(lambda action="pick": None, bound=("", ""))
        self.assertEqual(notes, ["no keyboard shortcuts were bound"])

    def test_one_failure_does_not_strand_the_other(self):
        seen = []

        def half_broken(action="pick"):
            if action == "manage":
                raise RuntimeError("gsettings missing")
            seen.append(action)

        notes = self._run(half_broken)
        self.assertIn("pick", seen)
        self.assertTrue(any("could not remove" in n for n in notes))

    def test_uninstall_calls_it(self):
        """The wiring, not just the helper."""
        import inspect
        source = inspect.getsource(integration.uninstall)
        self.assertIn("remove_shortcuts()", source)


if __name__ == "__main__":
    unittest.main()
