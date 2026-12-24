# Architecture

Tuckbox is one long-running GTK application with a SQLite file behind it. The
shortcut, the tray icon and the `tuckbox` command all send a request to that
one process, which opens the window that was asked for.

```mermaid
flowchart TD
    A[Shortcut, tray, command line] --> B[app.py: one resident process]
    B --> C[Picker and library windows]
    C --> D[search, queue, kinds, packs, sheets]
    D --> E[(db.py: snips.db)]
    C --> F[clipboard.py]
    B --> G[shortcuts.py, integration.py]
    F --> H[wl-copy, xclip, ydotool]
    G --> I[desktop settings, portal, config files]
```

## Modules

| File | Job |
|---|---|
| `cli.py` | The `tuckbox` command and its sub-commands |
| `app.py` | The resident application: windows, shortcuts, tray, one instance |
| `ui_picker.py` | The small search window |
| `ui_manager.py`, `ui_editor.py` | The library and the entry editor |
| `ui_settings.py` | Preferences, manual, updates and uninstall |
| `ui_selection.py`, `ui_scopes.py`, `ui_files.py`, `ui_icons.py` | Parts shared by the windows |
| `db.py` | Schema, entries and migrations |
| `search.py` | Ranking entries against what was typed |
| `kinds.py` | Entry types |
| `packs.py`, `sheets.py` | Import and export |
| `queue.py`, `served.py` | Handing an entry over one part at a time |
| `shell.py`, `runner.py` | `?key` lookups and running a Command |
| `clipboard.py` | Copy and paste |
| `shortcuts.py` | The global shortcut on every desktop |
| `tray.py` | The tray icon |
| `ui_uninstall.py` | Uninstall window with a progress bar |
| `integration.py` | Menu entry, autostart and uninstall |
| `config.py`, `updates.py`, `notify.py`, `manual.py` | Settings, version check, notifications, in-app manual |

## One process

`app.py` is a `Gio.Application`. A second `tuckbox pick` does not start a
second program; it passes its command to the one already running and exits.
That is why a shortcut can simply run a command.

```mermaid
flowchart LR
    K[Key press] --> C[tuckbox pick] --> R[Running app] --> P[New picker window]
```

## Global shortcuts

There is no single way to own a key, so `shortcuts.py` picks by desktop.

```mermaid
flowchart LR
    A[Apply] --> B{Where?}
    B -->|GNOME| G[gsettings custom keybinding]
    B -->|Niri, Sway, Hyprland, River| F[a marked line in the config file]
    B -->|KDE and others| P[desktop portal, held by the app]
```

There are two actions, the picker and the library, and they are kept apart in
every branch. A portal session takes its shortcuts once, so a change means
closing it and opening another.

## Data

One SQLite file holds everything, pictures included. An entry from a pack
records the pack's name, which also prefixes its search key. A pack is checked
in full and then saved in a single transaction.

```mermaid
flowchart LR
    F[.tuckbox file] --> V[Check every record] -->|all good| T[One transaction] --> D[(snips.db)]
    V -->|anything wrong| X[Nothing saved]
```

## Safety rules

- A Command runs only if running is turned on for that entry, and the picker
  shows the exact command before a second key press.
- Content handed over in parts is never shown in the picker.
- A failed backup stops an uninstall.
- Delete asks again whenever the selection changes.
- Tuckbox only edits lines in a config file that carry its own marker.
- The only network request is for `app-update.txt` and, if you choose to
  update, the release itself.

## Decisions

- **GTK 4.** It is the toolkit of the GNOME desktop and runs well on the
  others. The work a toolkit cannot do (clipboard, shortcut, tray) goes
  through the desktop's own tools and D-Bus.
- **No default shortcut.** None is free on every desktop.
- **The picker is rebuilt each time,** because Wayland will not raise a window
  that was hidden.

## Built with

Python 3.10+, GTK 4 through PyGObject and SQLite.

## Release

Change the version in `pyproject.toml`, `tuckbox/__init__.py`,
`packaging/PKGBUILD` and `packaging/tuckbox.spec`, add a section to
`app-update.txt`, and push a `v*` tag. The release workflow builds and
attaches the packages. See [CONTRIBUTING.md](CONTRIBUTING.md).
