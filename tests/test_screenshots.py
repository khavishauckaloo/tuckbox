"""The pictures the README and the manual point at are really there.

How a screenshot looks is a judgement call and not something a test
should have an opinion about. What a test can usefully catch is a
caption pointing at a file nobody ever added, or a picture renamed in
one place and not the other — which breaks a broken-image icon into
the README and an empty gap into the manual.
"""

__import__("support")  # keeps the tests off this machine
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
README_SHOTS = ROOT / "docs" / "screenshots"
MANUAL_SHOTS = ROOT / "tuckbox" / "assets" / "manual"


def manual_sections():
    from tuckbox import manual
    return manual.SECTIONS


class ReadmePictures(unittest.TestCase):

    def named(self):
        text = README.read_text("utf-8")
        return sorted(set(re.findall(r"docs/screenshots/([\w.-]+)", text)))

    def test_the_readme_shows_some(self):
        self.assertGreater(len(self.named()), 3)

    def test_every_one_it_names_exists(self):
        for name in self.named():
            with self.subTest(shot=name):
                self.assertTrue((README_SHOTS / name).is_file(),
                                f"README points at {name}, which is not in "
                                f"docs/screenshots/")

    def test_nothing_is_left_lying_around(self):
        named = set(self.named())
        for path in README_SHOTS.glob("*.png"):
            with self.subTest(shot=path.name):
                self.assertIn(path.name, named,
                              f"{path.name} is not used by the README")


class ManualPictures(unittest.TestCase):

    def named(self):
        out = []
        for _heading, blocks in manual_sections():
            for kind, content in blocks:
                if kind == "image":
                    out.append(content[0])
        return out

    def test_the_manual_shows_some(self):
        self.assertGreater(len(self.named()), 3)

    def test_every_one_it_names_ships_with_the_app(self):
        for name in self.named():
            with self.subTest(shot=name):
                self.assertTrue((MANUAL_SHOTS / name).is_file(),
                                f"the manual points at {name}, which is not "
                                f"in tuckbox/assets/manual/")

    def test_each_has_a_caption(self):
        for _heading, blocks in manual_sections():
            for kind, content in blocks:
                if kind == "image":
                    name, caption = content
                    self.assertTrue(str(caption).strip(),
                                    f"{name} has no caption")

    def test_the_helper_knows_about_every_one(self):
        """tools/update-screenshots.sh is how they get replaced."""
        script = (ROOT / "tools" / "update-screenshots.sh").read_text("utf-8")
        for name in set(self.named()):
            with self.subTest(shot=name):
                self.assertIn(name, script,
                              f"{name} is in the manual but the update "
                              f"script would not copy it")


if __name__ == "__main__":
    unittest.main()
