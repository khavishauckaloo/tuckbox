"""Finding out whether a newer Tuckbox has been released.

The repository holds a plain text file, app-update.txt, listing every
version and what changed in it. Tuckbox reads that file from GitHub,
compares the newest version in it with the one running, and offers to
install it.

A text file rather than the releases API: it is written by hand, it is
readable in the repository without running anything, and it needs no
token and no rate limit to fetch.

The format is deliberately plain:

    ## 1.1.0 - 2026-12-20
    - Entries can now be handed over one line at a time
    - The picker ranks by what you actually use

    ## 1.0.0 - 2026-12-15
    - First version

Newest first. A heading is two hashes, the version, a dash and the date.
Each line under it starting with a dash is one change; a line that does
not start with one continues the change above it, so long entries can be
wrapped. Blank lines are ignored, and so is any line starting with a
single hash, so the file can carry comments.
"""

from __future__ import annotations

import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field

OWNER = "khavishauckaloo"
REPO = "tuckbox"
BRANCH = "main"
UPDATE_URL = (f"https://raw.githubusercontent.com/{OWNER}/{REPO}/"
              f"{BRANCH}/app-update.txt")
REPO_URL = f"https://github.com/{OWNER}/{REPO}.git"
RELEASES_URL = f"https://github.com/{OWNER}/{REPO}/releases"

HEADING = re.compile(
    r"^##\s*v?(?P<version>\d+(?:\.\d+)*)\s*(?:[-–—]\s*(?P<date>.+?))?\s*$"
)


@dataclass
class Release:
    """One version, and what changed in it."""

    version: str
    date: str = ""
    notes: list[str] = field(default_factory=list)

    @property
    def number(self) -> tuple:
        return version_tuple(self.version)

    def text(self) -> str:
        head = self.version + (f"   ({self.date})" if self.date else "")
        body = "\n".join(f"  • {note}" for note in self.notes)
        return f"{head}\n{body or '  • no details given'}"


def version_tuple(version: str) -> tuple:
    """'1.10.2' -> (1, 10, 2), so 1.10 sorts above 1.9, not below it."""
    parts = []
    for piece in version.strip().lstrip("v").split("."):
        digits = "".join(c for c in piece if c.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def is_newer(candidate: str, installed: str) -> bool:
    left, right = version_tuple(candidate), version_tuple(installed)
    width = max(len(left), len(right))
    left += (0,) * (width - len(left))
    right += (0,) * (width - len(right))
    return left > right


def parse(text: str) -> list[Release]:
    """Read the file into releases, newest first."""
    releases: list[Release] = []
    current: Release | None = None
    for raw in text.splitlines():
        line = raw.strip()
        match = HEADING.match(line)
        if match:
            current = Release(
                version=match.group("version"),
                date=(match.group("date") or "").strip(),
            )
            releases.append(current)
            continue
        if not line or (line.startswith("#") and not line.startswith("##")):
            continue
        if current is None:
            continue
        if line[:1] in "-*•":
            current.notes.append(line.lstrip("-*• ").strip())
        elif current.notes:
            # A wrapped line, so the file can stay inside 79 columns
            # without every second line becoming its own bullet.
            current.notes[-1] = f"{current.notes[-1]} {line}"
        else:
            current.notes.append(line)
    releases.sort(key=lambda release: release.number, reverse=True)
    return releases


def fetch(url: str = UPDATE_URL, timeout: int = 15) -> str:
    """The update file as text. Raises OSError when it cannot be read."""
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": f"{REPO}-update-check",
            "Cache-Control": "no-cache",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        raise OSError(
            f"the update list could not be read ({exc.code})"
        ) from exc
    except urllib.error.URLError as exc:
        raise OSError(f"could not reach GitHub: {exc.reason}") from exc
    except OSError as exc:  # a timeout arrives as a bare OSError
        raise OSError(f"could not reach GitHub: {exc}") from exc


def newer_than(releases: list[Release], installed: str) -> list[Release]:
    return [r for r in releases if is_newer(r.version, installed)]


def check(installed: str, url: str = UPDATE_URL) -> tuple[list[Release], str]:
    """(releases newer than yours, the problem if there was one)."""
    try:
        text = fetch(url)
    except OSError as exc:
        return [], str(exc)
    releases = parse(text)
    if not releases:
        return [], "the update list is there but names no versions"
    return newer_than(releases, installed), ""


def upgrade_command(python: str, version: str = "") -> list[str]:
    """How to install the newest version over this one.

    --break-system-packages because Debian and Ubuntu protect the system
    Python; it only ever writes to the user's own site directory here,
    which is where the first install put Tuckbox too.
    """
    return [python, "-m", "pip", "install", "--user", "--upgrade",
            "--break-system-packages", f"git+{REPO_URL}" + (f"@v{version}" if version else "")]


def package_advice(version: str) -> str:
    """What to do instead when a distribution package owns the files."""
    from . import integration

    kind = integration.system_package()
    how = {
        "deb": f"sudo apt install ./tuckbox_{version}_all.deb",
        "rpm": f"sudo dnf upgrade ./tuckbox-{version}-1.noarch.rpm",
        "arch": "makepkg -si   (from packaging/PKGBUILD)",
    }.get(kind or "", "")
    if not how:
        return ""
    return (
        f"This copy was installed by your package manager, so pip must "
        f"not write over it.\n\n"
        f"Download the new package from\n{RELEASES_URL}\nthen run:\n\n"
        f"    {how}"
    )
