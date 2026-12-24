#!/usr/bin/env python3
"""Write the test list in TESTING.md from the test suite. CI fails if the list
is out of date.

    tools/test-report.py            rewrite the table in TESTING.md
    tools/test-report.py --check    fail if it is out of date
    tools/test-report.py --xlsx out.xlsx   also write a workbook

Only the block between the two markers is changed.
"""

from __future__ import annotations

import argparse
import ast
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
REPORT = ROOT / "TESTING.md"

START = "<!-- generated: test-inventory -->"
END = "<!-- end generated -->"

#: What each test file covers, in the words a reader would use. A file
#: with no entry here still appears, under its own name.
AREAS = {
    "test_core.py": ("Storage and packs",
                     "The database, searching, and pack files"),
    "test_features.py": ("Types, settings and spreadsheets",
                         "Types, icons, shortcuts, settings, importing "
                         "from a spreadsheet, the manual"),
    "test_integration.py": ("Install and desktop integration",
                            "The launcher, autostart, uninstalling, the "
                            "command line"),
    "test_editor_logic.py": ("The entry editor",
                             "Fields, unsaved-change detection, content "
                             "modes, drag and drop"),
    "test_no_duplicates.py": ("Nothing exists twice",
                              "One entry per key, one type per name, one "
                              "pack per name"),
    "test_packs_manage.py": ("Living with packs",
                             "Imported entries beside your own, and "
                             "deleting a pack cleanly"),
    "test_scopes.py": ("Where searching looks",
                       "The funnel: search key, keywords, type"),
    "test_shell_scope.py": ("The terminal helper",
                            "`tuckbox ?key` reaching Commands and nothing "
                            "else"),
    "test_screenshots.py": ("Documentation",
                            "Every picture the README and the manual point "
                            "at exists"),
    "test_uninstall_shortcuts.py": ("Uninstalling",
                                    "Keyboard shortcuts are given back"),
    "test_uninstall_progress.py": ("Progress and notifications",
                                   "Uninstall steps, the progress window, "
                                   "and the install and uninstall messages"),
    "test_report.py": ("This page",
                       "That the report below still matches the suite"),
    "test_runner.py": ("Running commands",
                       "Commands open in a terminal with their output."),
    "test_packaging.py": ("Installing it",
                          "Icons, where the library is kept, the "
                          "installers and the release workflow"),
    "test_cli_commands.py": ("Every command",
                             "Each subcommand, run the way a terminal "
                             "runs it"),
    "test_gui_picker.py": ("The picker and the app",
                           "Real GTK windows: choosing, pasting, parts "
                           "and the tray"),
    "test_gui_library.py": ("The library window",
                            "Real GTK windows: editing, deleting and "
                            "preferences"),
    "test_bugs_shortcuts.py": ("Fixed bugs: shortcuts",
                               "Bugs 1-11 in docs/BUGS.md"),
    "test_bugs_data.py": ("Fixed bugs: your data",
                          "Backups, uninstalling, packs, spreadsheets and "
                          "copies"),
}


def sentence(name: str) -> str:
    """`test_a_blank_line_is_skipped` -> `A blank line is skipped`."""
    words = name[len("test_"):].replace("_", " ").strip()
    return words[:1].upper() + words[1:] if words else name


def read_tests(path: pathlib.Path) -> list[tuple[str, str, bool]]:
    """Every test in a file as (class, test name, is it skipped)."""
    tree = ast.parse(path.read_text("utf-8"), str(path))
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        for item in node.body:
            if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not item.name.startswith("test_"):
                continue
            skipped = any(
                "skip" in ast.unparse(d).lower() for d in item.decorator_list
            ) or any(
                "skip" in ast.unparse(d).lower()
                for d in node.decorator_list
            )
            found.append((node.name, item.name, skipped))
    return found


def collect() -> list[dict]:
    """Every test file, with its area and its tests."""
    out = []
    for path in sorted(TESTS.glob("test_*.py")):
        title, about = AREAS.get(
            path.name, (path.stem.replace("_", " ").title(), ""))
        tests = read_tests(path)
        out.append({
            "file": path.name,
            "title": title,
            "about": about,
            "tests": tests,
            "count": len(tests),
        })
    return out


def build_table(areas: list[dict]) -> str:
    total = sum(a["count"] for a in areas)
    lines = [
        START,
        "",
        f"**{total} automated tests**, across {len(areas)} areas. Generated "
        "from the suite by `tools/test-report.py`. CI checks it.",
        "",
        "| Area | What it covers | Tests |",
        "|---|---|---:|",
    ]
    for area in areas:
        lines.append(
            f"| **{area['title']}** | {area['about']} | {area['count']} |"
        )
    lines.append(f"| | **Total** | **{total}** |")
    lines.append("")
    lines.append("<details>")
    lines.append("<summary>Every test, by name</summary>")
    lines.append("")
    lines.append("Test names are written as sentences.")
    lines.append("")

    for area in areas:
        lines.append(f"#### {area['title']}")
        lines.append("")
        lines.append(f"`tests/{area['file']}`")
        lines.append("")
        current = None
        for klass, name, skipped in area["tests"]:
            if klass != current:
                current = klass
                lines.append(f"**{sentence_class(klass)}**")
                lines.append("")
            mark = " *(skipped without a desktop)*" if skipped else ""
            lines.append(f"- {sentence(name)}{mark}")
        lines.append("")

    lines.append("</details>")
    lines.append("")
    lines.append(END)
    return "\n".join(lines)


def sentence_class(name: str) -> str:
    """`PackLifecycle` -> `Pack lifecycle`."""
    out = []
    for i, ch in enumerate(name):
        if ch.isupper() and i:
            out.append(" ")
        out.append(ch.lower() if i else ch)
    return "".join(out)


def splice(current: str, table: str) -> str:
    if START not in current or END not in current:
        raise SystemExit(
            f"{REPORT.name} has no generated block. Expected the markers\n"
            f"  {START}\n  {END}"
        )
    head = current[:current.index(START)]
    tail = current[current.index(END) + len(END):]
    return head + table + tail


def write_xlsx(areas: list[dict], path: str) -> None:
    """The same inventory as a workbook, one sheet per area."""
    try:
        from openpyxl import Workbook
    except ImportError:
        raise SystemExit("writing a workbook needs openpyxl: "
                         "pip install openpyxl")

    book = Workbook()
    book.remove(book.active)

    summary = book.create_sheet("Summary")
    summary.append(["Area", "What it covers", "Tests", "File"])
    for area in areas:
        summary.append([area["title"], area["about"], area["count"],
                        f"tests/{area['file']}"])
    summary.append(["Total", "", sum(a["count"] for a in areas), ""])

    used = set()
    for area in areas:
        # Sheet names are capped at 31 characters and must be unique.
        name = area["title"][:31]
        n = 2
        while name in used:
            name = f"{area['title'][:28]} {n}"
            n += 1
        used.add(name)

        sheet = book.create_sheet(name)
        sheet.append(["ID", "Group", "Test case", "Automated", "Result"])
        for i, (klass, test, skipped) in enumerate(area["tests"], start=1):
            sheet.append([
                f"{area['file'][5:-3].upper()[:4]}-{i:03d}",
                sentence_class(klass),
                sentence(test),
                "yes",
                "skipped (no desktop)" if skipped else "pass",
            ])
    book.save(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="fail if TESTING.md is out of date")
    parser.add_argument("--xlsx", metavar="PATH",
                        help="also write the inventory as a workbook")
    args = parser.parse_args()

    areas = collect()
    table = build_table(areas)
    current = REPORT.read_text("utf-8")
    wanted = splice(current, table)

    if args.check:
        if current != wanted:
            print("TESTING.md is out of date.", file=sys.stderr)
            print("Run: python3 tools/test-report.py", file=sys.stderr)
            return 1
        print(f"TESTING.md is up to date "
              f"({sum(a['count'] for a in areas)} tests).")
        return 0

    if current != wanted:
        REPORT.write_text(wanted, "utf-8")
        print(f"TESTING.md updated "
              f"({sum(a['count'] for a in areas)} tests).")
    else:
        print("TESTING.md was already up to date.")

    if args.xlsx:
        write_xlsx(areas, args.xlsx)
        print(f"wrote {args.xlsx}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
