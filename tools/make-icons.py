#!/usr/bin/env python3
"""Make the icon files from the one drawing in `tuckbox/integration.py`
(`ICON_SVG`).

Writes into `tuckbox/assets/`:

    tuckbox-512.png
    tuckbox-256.png
    tuckbox-128.png

Needs `rsvg-convert` (librsvg) and Pillow. CI uses them to check that the
committed icons match the drawing.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "tuckbox" / "assets"

PNG_SIZES = (128, 256, 512)


def svg_source() -> str:
    """The drawing, read from the module that owns it."""
    sys.path.insert(0, str(ROOT))
    from tuckbox.integration import ICON_SVG
    return ICON_SVG


def render(svg: Path, size: int) -> bytes:
    """One PNG at one size, rasterised rather than scaled."""
    done = subprocess.run(
        ["rsvg-convert", "-w", str(size), "-h", str(size),
         "-f", "png", str(svg)],
        capture_output=True)
    if done.returncode != 0:
        raise SystemExit(
            f"rsvg-convert failed at {size}px: "
            f"{done.stderr.decode('utf-8', 'replace').strip()}")
    return done.stdout


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="fail if the files on disk are out of date")
    args = parser.parse_args()

    ASSETS.mkdir(parents=True, exist_ok=True)
    wanted = PNG_SIZES

    with tempfile.TemporaryDirectory() as tmp:
        svg = Path(tmp) / "tuckbox.svg"
        svg.write_text(svg_source(), "utf-8")
        frames = {size: render(svg, size) for size in wanted}

        made: dict[Path, bytes] = {}

        for size in PNG_SIZES:
            made[ASSETS / f"tuckbox-{size}.png"] = frames[size]

    if args.check:
        stale = [p.name for p, data in made.items()
                 if not p.is_file() or p.read_bytes() != data]
        if stale:
            print("These icons no longer match the drawing: "
                  + ", ".join(sorted(stale)), file=sys.stderr)
            print("Run: python3 tools/make-icons.py", file=sys.stderr)
            return 1
        print(f"All {len(made)} icons match the drawing.")
        return 0

    for path, data in made.items():
        path.write_bytes(data)

    print(f"Rendered from ICON_SVG at {len(wanted)} sizes:")
    for size in PNG_SIZES:
        name = f"tuckbox-{size}.png"
        print(f"  {name:<16} {len(made[ASSETS / name]):>7} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
