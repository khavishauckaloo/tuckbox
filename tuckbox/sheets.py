"""Loading entries from a spreadsheet.

CSV and TSV need nothing extra. .xlsx needs openpyxl. Images cannot be
imported this way; those rows are reported as skipped.
"""

from __future__ import annotations

import csv
import importlib.util
import io
from dataclasses import dataclass, field
from pathlib import Path

from . import kinds
from .db import Database, Entry

# Accepted spellings for each column, lowercased with spaces and
# underscores stripped.
COLUMNS = {
    "key": {"key", "searchkey", "trigger", "shortcode", "code", "name"},
    "kind": {"kind", "type", "category", "tag"},
    "note": {"description", "note", "purpose", "about", "why", "comment"},
    "body": {"body", "content", "text", "value", "snippet", "command"},
    "tags": {"tags", "keywords", "terms"},
    "queued": {"queue", "queued", "clipboardqueue", "oneatatime",
               "sequential", "lines"},
    "runnable": {"run", "autorun", "runcommand", "exec", "executable",
                 "runnable"},
    "split": {"split", "splitby", "divide", "parts", "partby"},
}

# What counts as a tick in a spreadsheet. People write all of these, and
# a blank cell means no rather than an error.
TRUTHY = {"yes", "y", "true", "t", "1", "on", "x", "✓", "✔", "tick", "✅"}
FALSY = {"", "no", "n", "false", "f", "0", "off", "-", "✗", "❌"}


def truthy(value: str) -> bool | None:
    """True, False, or None when the cell says something unrecognised."""
    text = str(value or "").strip().lower()
    if text in TRUTHY:
        return True
    if text in FALSY:
        return False
    return None

TEMPLATE_ROWS = [
    ["key", "kind", "description", "body", "tags", "queue", "run"],
    ["waving hand", "emoji", "", "👋", "emoji,hello", "", ""],
    ["home address", "text", "For forms and deliveries",
     "Royal Road\nCurepipe\nMauritius", "personal,address", "yes", ""],
    ["list listening ports", "command",
     "Which process is holding a port",
     "ss -tulpn | grep LISTEN", "network,debug", "", ""],
    ["thank you note", "template", "After a meeting or a call",
     "Hi {{name}},\n\nThank you for your time.\n\nBest,\n{{sender}}",
     "email,template", "", ""],
]

SPREADSHEET_SUFFIXES = (".csv", ".tsv", ".txt", ".xlsx", ".xlsm")
IMAGE_WARNING = (
    "Spreadsheets hold text only, so image entries cannot come in this way. "
    "Add images from the library window instead."
)


class SheetError(RuntimeError):
    pass


@dataclass
class SheetReport:
    added: int = 0
    updated: int = 0
    skipped_duplicate: int = 0
    skipped_image: int = 0
    skipped_empty: int = 0
    queued: int = 0
    runnable: int = 0
    unclear_flags: list = field(default_factory=list)
    ignored_run: list = field(default_factory=list)
    new_kinds: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    @property
    def total_skipped(self) -> int:
        return (self.skipped_duplicate + self.skipped_image
                + self.skipped_empty)

    def summary(self) -> str:
        bits = []
        if self.added:
            bits.append(f"{self.added} added")
        if self.updated:
            bits.append(f"{self.updated} updated")
        if self.skipped_duplicate:
            bits.append(f"{self.skipped_duplicate} already existed")
        if self.skipped_image:
            bits.append(f"{self.skipped_image} image rows skipped")
        if self.skipped_empty:
            bits.append(f"{self.skipped_empty} empty rows skipped")
        if self.queued:
            bits.append(f"{self.queued} set to hand over line by line")
        if self.runnable:
            # Said plainly: a sheet can arrive from anywhere, and this
            # is the one flag in it that lets an entry run a command.
            bits.append(f"⚠ {self.runnable} marked runnable")
        if self.ignored_run:
            shown = ", ".join(self.ignored_run[:2])
            more = (f" and {len(self.ignored_run) - 2} more"
                    if len(self.ignored_run) > 2 else "")
            bits.append(f"run ignored for {shown}{more} — only the type "
                        f"named 'command' may run")
        if self.unclear_flags:
            shown = ", ".join(self.unclear_flags[:3])
            more = (f" and {len(self.unclear_flags) - 3} more"
                    if len(self.unclear_flags) > 3 else "")
            bits.append(f"unclear yes/no in {shown}{more} — treated as no")
        if not bits:
            return "Nothing to import."
        return ", ".join(bits) + "."


def openpyxl_available() -> bool:
    """Is the optional Excel reader installed?"""
    return importlib.util.find_spec("openpyxl") is not None


def _normalise(name: str) -> str:
    return "".join(c for c in str(name).lower() if c.isalnum())


def _map_header(header: list) -> dict[str, int]:
    """Work out which column holds what, from the header row."""
    found: dict[str, int] = {}
    for index, cell in enumerate(header):
        token = _normalise(cell or "")
        if not token:
            continue
        for canonical, spellings in COLUMNS.items():
            if canonical in found:
                continue
            if token in {_normalise(s) for s in spellings}:
                found[canonical] = index
                break
    return found


def _read_csv(path: Path) -> list[list[str]]:
    raw = path.read_bytes()
    # Excel often saves "CSV" as cp1252, and "Unicode text" as UTF-16. latin-1 goes last: it accepts any byte,
    # so anything after it would never be tried.
    encodings = ("utf-8-sig", "cp1252", "latin-1")
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        encodings = ("utf-16",)
    for encoding in encodings:
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise SheetError("Could not decode that file as text.")

    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
        if path.suffix.lower() == ".tsv":
            dialect = csv.excel_tab
    return [row for row in csv.reader(io.StringIO(text), dialect)]


def _read_xlsx(path: Path) -> list[list]:
    if not openpyxl_available():
        raise SheetError(
            "Reading .xlsx needs openpyxl, which is not installed.\n"
            "  Debian/Ubuntu:  sudo apt install python3-openpyxl\n"
            "  Fedora:         sudo dnf install python3-openpyxl\n"
            "  Arch:           sudo pacman -S python-openpyxl\n"
            "Or save the sheet as CSV, which needs nothing extra."
        )
    import openpyxl

    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        sheet = book.active
        return [list(row) for row in sheet.iter_rows(values_only=True)]
    finally:
        book.close()


def read_rows(path: Path | str) -> list[list]:
    path = Path(path)
    if not path.is_file():
        raise SheetError(f"No such file: {path}")
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xlsm"):
        return _read_xlsx(path)
    if suffix in (".csv", ".tsv", ".txt", ""):
        return _read_csv(path)
    raise SheetError(
        f"{suffix or 'that'} files are not supported — use .csv or .xlsx"
    )


def preview(path: Path | str, limit: int = 5) -> tuple[dict[str, int], list[dict]]:
    """Header mapping and the first few rows, for showing before importing."""
    rows = [r for r in read_rows(path) if any(
        str(c).strip() for c in r if c is not None)]
    if not rows:
        raise SheetError("That file has no rows.")

    mapping = _map_header(rows[0])
    if "key" not in mapping or "body" not in mapping:
        missing = [n for n in ("key", "body") if n not in mapping]
        raise SheetError(
            "Could not find the "
            + " and ".join(f"'{n}'" for n in missing)
            + " column. The first row of the sheet has to name its columns.\n"
            "Accepted headings:\n"
            + "\n".join(
                f"  {name:<6} {', '.join(sorted(spellings))}"
                for name, spellings in COLUMNS.items()
            )
            + "\n\nRun 'tuckbox sheet-template example.csv' for a starting point."
        )

    sample = []
    for row in rows[1:limit + 1]:
        sample.append({
            name: (str(row[index]).strip()
                   if index < len(row) and row[index] is not None else "")
            for name, index in mapping.items()
        })
    return mapping, sample


def import_sheet(
    db: Database,
    path: Path | str,
    settings: dict | None = None,
    overwrite: bool = False,
    create_kinds: bool = True,
) -> SheetReport:
    """Load entries from a spreadsheet into the library."""
    report = SheetReport()
    rows = [r for r in read_rows(path) if any(
        str(c).strip() for c in r if c is not None)]
    if not rows:
        raise SheetError("That file has no rows.")

    mapping, _ = preview(path, limit=0)
    known = set(kinds.all_kinds(settings or {}, list(db.kind_counts())))

    def cell(row: list, name: str) -> str:
        index = mapping.get(name)
        if index is None or index >= len(row) or row[index] is None:
            return ""
        return str(row[index]).strip()

    for number, row in enumerate(rows[1:], start=2):
        key = cell(row, "key")
        body = cell(row, "body")
        kind_raw = cell(row, "kind") or kinds.RUNNABLE
        kind = (kinds.builtin_for(kind_raw) or kinds.slug(kind_raw)
                or kinds.RUNNABLE)

        if not key:
            report.skipped_empty += 1
            continue

        if kinds.is_binary(kind):
            report.skipped_image += 1
            report.problems.append(
                f"row {number}: '{key}' is an image — {IMAGE_WARNING}"
            )
            continue

        if not body:
            report.skipped_empty += 1
            report.problems.append(f"row {number}: '{key}' has no content")
            continue

        existing = db.get_by_key(key)
        if existing is not None and not overwrite:
            report.skipped_duplicate += 1
            continue

        if kind not in known:
            if create_kinds and settings is not None:
                created, problem = kinds.add_custom(
                    settings, kind_raw, known=list(known)
                )
                if created:
                    kind = created
                    known.add(created)
                    report.new_kinds.append(created)
                elif problem:
                    # The slug already exists, so just use it.
                    kind = kinds.slug(kind_raw) or kinds.RUNNABLE
                    known.add(kind)
            else:
                kind = kinds.RUNNABLE

        entry = existing or Entry()
        entry.key = key
        entry.kind = kind
        entry.body = body
        entry.note = cell(row, "note")
        entry.tags = cell(row, "tags")
        entry.blob = None
        entry.mime = None

        queued = truthy(cell(row, "queued"))
        if queued is None and cell(row, "queued"):
            report.unclear_flags.append(f"row {number}: queue")
            queued = False
        entry.queued = bool(queued)
        asked = str(cell(row, "split") or "").strip().lower()
        wanted = next((m for m in ("line", "paragraph", "sentence")
                       if asked.startswith(m[:4])), None)
        if asked and wanted is None:
            report.unclear_flags.append(f"row {number}: split")
        entry.split = wanted or "line"
        if entry.queued:
            report.queued += 1

        # A spreadsheet may come from someone else, so running is off unless a
        # row asks for it, and the report counts those rows.
        runnable = truthy(cell(row, "runnable"))
        if runnable is None and cell(row, "runnable"):
            report.unclear_flags.append(f"row {number}: run")
            runnable = False
        # Only the "command" type can run. Report a run flag on any other
        # type.
        entry.exec_ok = bool(runnable) and entry.kind == "command"
        if entry.exec_ok:
            report.runnable += 1
        elif runnable:
            report.ignored_run.append(f"{key} (type is '{entry.kind}')")

        db.save(entry)

        if existing is not None:
            report.updated += 1
        else:
            report.added += 1

    return report


def write_template(path: Path | str) -> Path:
    """Write a starter spreadsheet showing the expected columns."""
    path = Path(path)
    suffix = path.suffix.lower()

    if suffix in (".xlsx", ".xlsm"):
        if not openpyxl_available():
            raise SheetError(
                "Writing .xlsx needs openpyxl. Use a .csv name instead."
            )
        import openpyxl

        book = openpyxl.Workbook()
        sheet = book.active
        sheet.title = "Tuckbox"
        for row in TEMPLATE_ROWS:
            sheet.append(row)
        for column, width in zip("ABCDE", (24, 12, 26, 48, 24)):
            sheet.column_dimensions[column].width = width
        book.save(path)
        return path

    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerows(TEMPLATE_ROWS)
    return path
