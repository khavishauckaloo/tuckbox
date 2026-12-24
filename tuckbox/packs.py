"""Sharing entries between people.

A pack is a zip with manifest.json and an assets/ folder. Imported keys are
prefixed with the pack name, and exec_ok is always off, so a pack cannot
give you a command that runs.
"""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

from . import kinds
from .db import Database, Entry

PACK_VERSION = 1
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


class PackError(Exception):
    """Something about this pack means it cannot be installed."""


class PackAlreadyInstalled(PackError):
    """A pack with this name is already installed. Delete it before installing
    again.
    """

    def __init__(self, pack: str, count: int):
        self.pack = pack
        self.count = count
        super().__init__(
            f"“{pack}” is already installed, with {count} "
            f"entr{'y' if count == 1 else 'ies'}. Delete it first "
            f"(“Delete packs…” in the sidebar), then import again."
        )


def _slug(name: str) -> str:
    """A pack name, tidied but not flattened.

    Case is kept: "Work" and "work" are two packs, the same way they are
    two words. Lowercasing them used to make a renamed pack collide with
    the one it was renamed from.
    """
    return _SAFE_NAME.sub("-", name.strip()).strip("-") or "pack"


def export_pack(
    db: Database,
    path: Path | str,
    entries: list[Entry] | None = None,
    name: str = "my-snippets",
    author: str = "",
    description: str = "",
) -> int:
    """Write `entries` (default: everything local) to a .tuckbox zip."""
    if entries is None:
        entries = [e for e in db.all_entries() if e.pack is None]

    path = Path(path)
    records = []

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for i, entry in enumerate(entries):
            record = {
                "key": entry.key,
                "kind": entry.kind,
                "body": entry.body,
                "note": entry.note,
                "tags": entry.tags,
                "mime": entry.mime,
                "exec_ok": bool(entry.exec_ok),
                "queued": bool(entry.queued),
                "split": entry.split or "line",
                "pack": entry.pack,
            }
            if entry.blob:
                asset = f"assets/{i:04d}.bin"
                zf.writestr(asset, entry.blob)
                record["asset"] = asset
            records.append(record)

        manifest = {
            "version": PACK_VERSION,
            "name": name,
            "author": author,
            "description": description,
            "entries": records,
        }
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))

    return len(records)


def read_manifest(path: Path | str) -> dict:
    """Read a pack's manifest without importing it, so a UI can preview."""
    with zipfile.ZipFile(path) as zf:
        with zf.open("manifest.json") as fh:
            manifest = json.load(fh)

    if not isinstance(manifest, dict) or "entries" not in manifest:
        raise ValueError("Not a tuckbox pack: manifest.json is malformed")
    if manifest.get("version", 0) > PACK_VERSION:
        raise ValueError(
            f"Pack needs a newer tuckbox (format v{manifest['version']})"
        )
    return manifest


def _register_kind(settings: dict, kind: str) -> None:
    """Make sure a type the pack uses exists and is visible.

    A type the user deleted leaves a tombstone so it does not come back
    on its own. Importing entries that use it is them asking for it back,
    so the tombstone is lifted.
    """
    if not kind:
        return
    kinds.restore(settings, kind)
    if kind not in kinds.all_kinds(settings):
        kinds.add_custom(settings, kind)


def import_pack(
    db: Database,
    path: Path | str,
    pack_name: str | None = None,
    namespace: bool = True,
    settings: dict | None = None,
) -> tuple[str, int, int]:
    """Install a pack. Returns (pack name, imported, skipped).

    `namespace` prefixes keys with the pack name. Pass False to restore your
    own backup. Pass `settings` so the pack's types are registered.
    """
    manifest = read_manifest(path)
    inside = _slug(pack_name or manifest.get("name") or Path(path).stem)
    pack = inside

    # Restoring a backup (namespace=False) has no pack name, so this does not
    # apply.
    if namespace and pack in set(db.packs()):
        # The manifest keeps the name the pack was exported under. If the file
        # has been renamed, use the new name, so it installs as a separate
        # pack.
        from_file = _slug(Path(path).stem) if pack_name is None else ""
        if from_file and from_file != inside and from_file not in set(db.packs()):
            pack = from_file
        else:
            here = sum(1 for e in db.all_entries() if e.pack == pack)
            raise PackAlreadyInstalled(pack, here)

    skipped = 0
    ready: list[Entry] = []
    used: set[str] = set()

    # Check everything before writing, so a damaged pack changes nothing.
    with zipfile.ZipFile(path) as zf:
        for record in manifest["entries"]:
            if not isinstance(record, dict):
                raise PackError("This pack is damaged: an entry is not "
                                "in the expected form.")
            raw_key = str(record.get("key") or "").strip()
            if not raw_key:
                skipped += 1
                continue

            wanted = f"{pack}/{raw_key}" if namespace else raw_key
            key, number = db.unique_key(wanted), 2
            while key in used:
                key, number = db.unique_key(f"{wanted}-{number}"), number + 1
            used.add(key)

            blob = None
            asset = record.get("asset")
            if asset:
                # Guard against a crafted manifest pointing outside the zip.
                if not isinstance(asset, str) \
                        or not asset.startswith("assets/") or ".." in asset:
                    raise PackError(f"This pack is damaged: “{raw_key}” "
                                    f"names a file it should not.")
                try:
                    blob = zf.read(asset)
                except KeyError:
                    raise PackError(f"This pack is damaged: the file for "
                                    f"“{raw_key}” is missing.") from None

            # Keep the type the entry was exported with.
            kind = (kinds.slug(str(record.get("kind") or ""))
                        or kinds.RUNNABLE)
            owner = pack if namespace else (record.get("pack") or None)
            ready.append(Entry(
                key=key,
                kind=kind,
                body=str(record.get("body") or ""),
                blob=blob,
                mime=record.get("mime"),
                note=str(record.get("note") or ""),
                tags=str(record.get("tags") or ""),
                pack=str(owner) if owner else None,
                # Handing content over line by line is harmless, so
                # unlike exec_ok it survives the trip.
                queued=bool(record.get("queued")),
                split=str(record.get("split") or "line"),
                # Permission to run is only kept when restoring your own
                # backup.
                exec_ok=bool(record.get("exec_ok")) and not namespace,
            ))

    db.save_all(ready)
    if settings is not None:
        for entry in ready:
            _register_kind(settings, entry.kind)
    imported = len(ready)

    return pack, imported, skipped
