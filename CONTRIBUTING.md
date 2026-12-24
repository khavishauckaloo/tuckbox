# Working on Tuckbox

[ARCHITECTURE.md](ARCHITECTURE.md) describes the code.

Run this before every commit. If it passes, CI should pass.

```bash
python3 -m unittest discover -s tests && python3 tools/test-report.py --check
```

## Setting up

```bash
git clone https://github.com/khavishauckaloo/tuckbox
cd tuckbox
pip install --break-system-packages -e .
./bin/tuckbox manage
```

You need GTK 4 and PyGObject (`python3-gi` and `gir1.2-gtk-4.0` on Debian and
Ubuntu). Tests that need them are skipped if they are missing.

## Before you commit

| When | Do this |
|---|---|
| Always | `python3 -m unittest discover -s tests` |
| You added, removed or renamed a test | `python3 tools/test-report.py`, then commit `TESTING.md` |
| You fixed a bug found by using the app | Add a row to the bugs table in [TESTING.md](TESTING.md) |
| You are making a release | Run the manual checklist in TESTING.md and update its version and date |

## What CI runs

On every push to `main` and every pull request:

1. The tests, with `-W error::ResourceWarning`, so an
   unclosed file or database fails the build.
2. A coverage check.
3. `pyflakes` over `tuckbox/`, `tests/` and `tools/`.
4. `bash -n` on the shell scripts.
5. `tools/test-report.py --check`.

Pushing a `v*` tag runs the release workflow, which builds the `.deb` and
`.rpm`.

## Writing tests

Name tests as sentences, because `TESTING.md` lists them by name:

```python
def test_a_blank_line_is_never_copied(self):
```

Close what you open:

```python
self.db = Database(Path(self.tmp.name) / "t.db")
self.addCleanup(self.db.close)
```

Put a test in the file for its area. If you add a new test file, describe it
in `tools/test-report.py`.

## Versions

`MAJOR.MINOR.PATCH`:

- **PATCH** — a bug fixed, nothing new
- **MINOR** — something new that does not break what was there
- **MAJOR** — something that breaks for existing users

Changes to documentation, CI or tooling do not need a new version.

When you do bump, change all four together:

```
pyproject.toml          version = "..."
tuckbox/__init__.py     __version__ = "..."
packaging/PKGBUILD      pkgver=...
packaging/tuckbox.spec  Version: ...
```

Then add a section at the top of `app-update.txt`. Users read it in the app,
so write it for them.

---

## Screenshots

Put the new PNGs in a folder and run:

```bash
tools/update-screenshots.sh ~/shots
pip install --break-system-packages -e .
```

This copies them to `docs/screenshots/` and `tuckbox/assets/manual/`.
Reinstall so the in-app manual picks them up.
