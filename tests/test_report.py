"""The testing report has to describe the suite as it is now.

A test case list nothing checks is one that quietly stops being true.
These make sure the generator still works, that the file on disk agrees
with it, and that CI is actually running the check.
"""

__import__("support")  # keeps the tests off this machine
import pathlib
import re
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPORT = ROOT / "TESTING.md"
GENERATOR = ROOT / "tools" / "test-report.py"
WORKFLOWS = ROOT / ".github" / "workflows"


class TheReport(unittest.TestCase):

    def setUp(self):
        self.text = REPORT.read_text("utf-8")

    def test_it_exists_and_says_something(self):
        self.assertGreater(len(self.text), 2000)

    def test_it_is_up_to_date(self):
        """The same check CI runs, so drift fails here first."""
        done = subprocess.run(
            [sys.executable, str(GENERATOR), "--check"],
            capture_output=True, text=True, cwd=str(ROOT))
        self.assertEqual(done.returncode, 0,
                         f"TESTING.md is stale. Run "
                         f"`python3 tools/test-report.py`.\n{done.stderr}")

    def test_the_count_matches_the_suite(self):
        """Counted independently of the generator, not taken from it."""
        real = 0
        for path in sorted((ROOT / "tests").glob("test_*.py")):
            real += len(re.findall(r"^    def test_", path.read_text("utf-8"),
                                   re.MULTILINE))
        claimed = re.search(r"\*\*(\d+) automated tests\*\*", self.text)
        self.assertIsNotNone(claimed, "the report states no total")
        self.assertEqual(int(claimed.group(1)), real)

    def test_every_test_file_is_accounted_for(self):
        for path in sorted((ROOT / "tests").glob("test_*.py")):
            with self.subTest(file=path.name):
                self.assertIn(f"tests/{path.name}", self.text,
                              f"{path.name} is missing from the report")

    def test_the_manual_checklist_is_still_there(self):
        """The part a machine cannot do is the part worth writing down."""
        self.assertIn("What has to be checked by hand", self.text)

    def test_the_checklist_has_its_rows(self):
        rows = re.findall(r"\| L-\d\d \|", self.text)
        self.assertGreaterEqual(len(rows), 10, f"only {len(rows)} checks")

    def test_the_manual_checklist_names_what_it_was_run_on(self):
        """A result with no version or system behind it says nothing."""
        for needed in ("Tested on:", "Version:", "Tester:"):
            self.assertIn(needed, self.text)

class TheWiring(unittest.TestCase):

    def test_a_workflow_runs_on_every_push(self):
        """A badge is only worth having if ordinary commits are tested."""
        tests_yml = WORKFLOWS / "tests.yml"
        self.assertTrue(tests_yml.is_file(), "no tests workflow")
        text = tests_yml.read_text("utf-8")
        self.assertIn("push:", text)
        self.assertIn('branches: ["main"]', text)

    def test_ci_checks_the_report_is_current(self):
        text = (WORKFLOWS / "tests.yml").read_text("utf-8")
        self.assertIn("tools/test-report.py --check", text)

    def test_the_readme_shows_the_badge_and_links_the_report(self):
        readme = (ROOT / "README.md").read_text("utf-8")
        self.assertIn("workflows/tests.yml/badge.svg", readme)
        self.assertIn("TESTING.md", readme)

    def test_the_readme_states_no_test_count_of_its_own(self):
        """It said 331 for a long time after the real number passed it.

        Nothing regenerates the README, so a number typed into it is a
        number that goes stale. The count belongs in the generated
        table, and the badge says whether it passes.
        """
        readme = (ROOT / "README.md").read_text("utf-8")
        stale = re.findall(r"(\d{2,4})\s+tests\b", readme)
        self.assertEqual(stale, [],
                         f"README hardcodes a test count ({stale}); "
                         f"link to TESTING.md instead")

    def test_both_pages_say_how_to_make_the_spreadsheet(self):
        command = "tools/test-report.py --xlsx"
        for name in ("README.md", "TESTING.md"):
            with self.subTest(page=name):
                self.assertIn(command, (ROOT / name).read_text("utf-8"),
                              f"{name} does not say how to make the "
                              f"spreadsheet")

    def test_contributing_says_what_to_run_before_committing(self):
        """A rule nobody can find is a rule nobody follows."""
        guide = ROOT / "CONTRIBUTING.md"
        self.assertTrue(guide.is_file(), "no CONTRIBUTING.md")
        text = guide.read_text("utf-8")
        self.assertIn("unittest discover -s tests", text)
        self.assertIn("tools/test-report.py", text)

    def test_the_routine_is_in_testing_md_too(self):
        text = REPORT.read_text("utf-8")
        self.assertIn("If you are changing the code", text)
        self.assertIn("tools/test-report.py --check", text)

    def test_the_readme_points_at_the_guide(self):
        readme = (ROOT / "README.md").read_text("utf-8")
        self.assertIn("CONTRIBUTING.md", readme)

    def test_ci_fails_on_a_leaked_handle(self):
        """Warnings that are merely noisy get ignored, then so does CI."""
        text = (WORKFLOWS / "tests.yml").read_text("utf-8")
        self.assertIn("-W error::ResourceWarning", text)

    def test_the_spreadsheet_is_not_committed(self):
        """A stored copy would be free to disagree with the suite."""
        ignore = (ROOT / ".gitignore").read_text("utf-8")
        self.assertIn("test-cases.xlsx", ignore)
        self.assertEqual(list(ROOT.glob("*test-cases.xlsx")), [])


if __name__ == "__main__":
    unittest.main()
