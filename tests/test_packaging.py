"""Installing it without being a developer.

These check what can go wrong before a package is built: a missing icon, a
library kept in the wrong folder, a release that leaves a package out.
"""

__import__("support")  # keeps the tests off this machine
import pathlib
import re
import sys
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "tuckbox" / "assets"


class Icons(unittest.TestCase):

    def test_every_icon_the_packaging_needs_is_committed(self):
        for name in ("tuckbox-512.png", "tuckbox-256.png", "tuckbox-128.png"):
            with self.subTest(icon=name):
                self.assertTrue((ASSETS / name).is_file(),
                                f"{name} is missing — run tools/make-icons.py")

    def test_they_still_match_the_drawing(self):
        """One drawing, and every icon rendered from it."""
        import subprocess
        import shutil
        if not shutil.which("rsvg-convert"):
            self.skipTest("needs rsvg-convert")
        done = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "make-icons.py"), "--check"],
            capture_output=True, text=True, cwd=str(ROOT))
        self.assertEqual(done.returncode, 0,
                         f"the icons have drifted from ICON_SVG.\n"
                         f"{done.stderr}")


class WhereThingsAreKept(unittest.TestCase):
    """A library in the wrong folder is invisible to the person who owns it."""

    def _folders(self, env):
        import importlib
        import os

        from tuckbox import config
        with mock.patch.dict(os.environ, env, clear=False):
            for key in ("XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
                if key not in env:
                    os.environ.pop(key, None)
            importlib.reload(config)
            found = (config.DATA_DIR, config.CONFIG_DIR, config.CACHE_DIR)
        importlib.reload(config)          # put it back for everyone else
        return found

    def test_the_xdg_folders_are_used(self):
        data, conf, _cache = self._folders({})
        self.assertIn(".local/share", data.as_posix())
        self.assertIn(".config", str(conf))

    def test_an_explicit_xdg_setting_wins(self):
        data, _conf, _cache = self._folders({"XDG_DATA_HOME": "/tmp/chosen"})
        self.assertIn("chosen", str(data))


class RunnableAnywhere(unittest.TestCase):

    def test_python_dash_m_tuckbox_works(self):
        """Works even when the script is not on the PATH."""
        self.assertTrue((ROOT / "tuckbox" / "__main__.py").is_file())

    def test_the_version_flag_needs_no_desktop(self):
        """No display is needed to ask which version this is."""
        import subprocess
        done = subprocess.run(
            [sys.executable, "-m", "tuckbox", "--version"],
            capture_output=True, text=True, cwd=str(ROOT))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Tuckbox", done.stdout)


class TheReleaseWorkflow(unittest.TestCase):

    def setUp(self):
        self.text = (ROOT / ".github" / "workflows"
                     / "release.yml").read_text("utf-8")

    def test_it_builds_both_packages(self):
        for job in ("deb:", "rpm:"):
            with self.subTest(job=job):
                self.assertIn(job, self.text)

    def test_every_package_is_attached_to_the_release(self):
        for pattern in ("*.deb", "*.rpm"):
            with self.subTest(pattern=pattern):
                self.assertIn(pattern, self.text)

    def test_a_missing_package_fails_the_release(self):
        self.assertIn("fail_on_unmatched_files: true", self.text)

    def test_nothing_is_published_until_everything_built(self):
        self.assertIn("needs: [deb, rpm]", self.text)

class PipPackagesTest(unittest.TestCase):
    def test_pip_installs_every_package(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        text = (root / "pyproject.toml").read_text(encoding="utf-8")
        listed = text.split("\npackages = [")[1].split("]")[0]
        for init in (root / "tuckbox").rglob("__init__.py"):
            name = ".".join(init.parent.relative_to(root).parts)
            self.assertIn(f'"{name}"', listed)


class IsolationTest(unittest.TestCase):
    def test_settings_go_to_a_temporary_home(self):
        from tuckbox import config

        self.assertIn("tuckbox-tests-", str(config.SETTINGS_PATH))

    def test_every_test_module_imports_support_first(self):
        for path in pathlib.Path(__file__).parent.glob("test_*.py"):
            first = next(
                line for line in path.read_text("utf-8").splitlines()
                if re.match(r'\s*(from|import) (support|tuckbox)\b'
                            r'|__import__\("support"\)', line))
            self.assertIn("support", first, path.name)


if __name__ == "__main__":
    unittest.main()
