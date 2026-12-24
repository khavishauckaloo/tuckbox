<p align="center">
  <img src=".github/icon.png" width="128" alt="Tuckbox icon">
</p>

<h1 align="center">Tuckbox</h1>

<p align="center"><i>Save the things you keep retyping and get them back with one key.</i></p>

<p align="center">
  <a href="https://github.com/khavishauckaloo/tuckbox/actions/workflows/tests.yml"><img src="https://github.com/khavishauckaloo/tuckbox/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <img src="https://img.shields.io/badge/version-1.0.1-4682b4" alt="Version">
  <a href="https://github.com/khavishauckaloo/tuckbox/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/platform-Linux-lightgrey" alt="Linux">
</p>

<p align="center">
  <a href="#installing"><b>Install</b></a>
  &nbsp;&middot;&nbsp;
  <a href="#getting-started"><b>Walk through it</b></a>
  &nbsp;&middot;&nbsp;
  <a href="#more-features"><b>Features</b></a>
  &nbsp;&middot;&nbsp;
  <a href="https://github.com/khavishauckaloo/tuckbox/releases"><b>Releases</b></a>
  &nbsp;&middot;&nbsp;
  <a href="TESTING.md"><b>Testing</b></a>
  &nbsp;&middot;&nbsp;
  <a href="ARCHITECTURE.md"><b>Architecture</b></a>
</p>

<p align="center">
  <img src="docs/screenshots/picker-search.png" width="720"
     alt="The Tuckbox picker during a search">
</p>

## Contents

- [What it does](#what-it-does)
- [Distributions tested](#distributions-tested)
- [Installing](#installing)
- [Getting started](#getting-started)
- [The picker](#the-picker)
- [The library](#the-library)
- [More features](#more-features)
- [Settings](#settings)
- [Updating](#updating)
- [Troubleshooting](#troubleshooting)
- [Your data](#your-data)
- [Uninstalling](#uninstalling)
- [For developers](#for-developers)

## What it does

Tuckbox keeps the short things you type often: addresses, signatures,
reference numbers, commands. Press a shortcut in any app, type a few letters,
press Enter, and the entry is on your clipboard.

It is made for Linux. Everything is stored on your computer. There is
no account and no sync, and it only goes online to check for updates. The data
file is not encrypted, so do not store passwords or other secrets in it.

## Distributions tested

| Distribution | Tested on | Status |
|---|---|:---:|
| Ubuntu | 26.04 | ✅ Tested by hand |
| Fedora | not yet | ⚠️ Automated only |
| Arch | not yet | ⚠️ Automated only |
| Debian | not yet | ⚠️ Automated only |
| openSUSE | not yet | ⚠️ Automated only |

"Automated only" means the tests and builds pass but nobody has tried it on a
real desktop. [TESTING.md](TESTING.md) lists what needs checking by hand.

Tuckbox does copying, a global shortcut, automatic pasting, start at login, a
menu entry and a tray icon, on Wayland and X11, under GNOME, KDE, Sway and
Hyprland.

## Installing

### Ubuntu and Debian

Download the `.deb` from the
[latest release](https://github.com/khavishauckaloo/tuckbox/releases/latest),
then run:

```bash
sudo apt install ./tuckbox_*_all.deb
tuckbox setup
```

### Fedora

```bash
sudo dnf install ./tuckbox-*.noarch.rpm
```

### Arch

```bash
makepkg -si   # from packaging/PKGBUILD
```

### From source

```bash
git clone https://github.com/khavishauckaloo/tuckbox.git
cd tuckbox
./install.sh
```

The installer asks before it does any of these:

| Question | What it does |
|---|---|
| Install missing pieces? | Installs GTK 4 and a clipboard tool. Needs your password. |
| Add `~/.local/bin` to your PATH? | Lets you type `tuckbox` in a terminal. |
| Set up terminal lookups? | Adds one line to your shell so `tuckbox ?something` works. |
| Set up automatic pasting? | Installs a helper that presses Ctrl+V for you. |

`python -m tuckbox` also works if the `tuckbox` command is not on your PATH.
To update a source install, run `git pull` and then `./setup.py`. Your entries
and settings are kept.

## Getting started

### 1. Set a shortcut

Open Tuckbox, click **Preferences**, click the key field under **Global
shortcut**, press the keys you want and click **Apply**. `Ctrl+Alt+Space` is
a good choice. There is no default. A second field sets an optional shortcut
for the library window.

<p align="center">
  <img src="docs/screenshots/preferences.png" alt="Preferences with both shortcut fields">
</p>

| Desktop | Where the key is kept | Needs Tuckbox running? |
|---|---|:---:|
| GNOME | GNOME's custom keyboard shortcuts | No |
| Niri, Sway, Hyprland, River | A marked line in the compositor config. Reload it afterwards. | No |
| KDE and others with the shortcut portal | The desktop, which may ask you to confirm | Yes |

A shortcut needs `Ctrl`, `Alt` or `Super`. `Shift` alone only works with keys
that type nothing, such as `F9`.

### 2. Make a type

Types group your entries. Click **New type**, enter a name and pick an icon if
you like. Tuckbox starts with one type, **Command**.

### 3. Add an entry

Click **New entry** and fill in:

- **Search key**: what you will type to find it, such as `work email`.
- **Type**: the group it belongs to.
- **Content**: the text or file.

**Description** and **Keywords** are optional.

<p align="center">
  <img src="docs/screenshots/editor.png" alt="An entry in the editor">
</p>

### 4. Use it

In any window, press your shortcut, type part of the search key and press
Enter. Then paste with `Ctrl+V`. `Esc` closes the picker without copying.

### 5. Choose where search looks

Click the funnel in the search box to search keys, keywords, types or a mix,
then click **Save**. Only the search key is on by default. Entry content is
never searched.

<p align="center">
  <img src="docs/screenshots/search-funnel.png" alt="The search filter">
</p>

## The picker

Spaces are part of the search, so `invoice footer note` is one phrase.

| Key | What it does |
|---|---|
| `Enter` | Copy the selected entry and close |
| `Shift` + `Enter` | Other action, see below |
| `↑` `↓` | Move between results |
| Right-click | Show the entry's details |
| `Esc` | Close without copying |

`Shift`+`Enter` depends on the entry:

- A command with running allowed: the first press shows the command, the
  second runs it.
- A picture: copies it as a file instead of an image. 
- Anything else: same as `Enter`.

## The library

Types are on the left, entries in the middle and the editor on the right.

<p align="center">
  <img src="docs/screenshots/library.png" alt="The library window">
</p>

| Field | Use |
|---|---|
| Search key | What you type to find the entry. Must be unique. |
| Type | The group it belongs to. |
| Keywords | Extra search words, separated by commas. |
| Description | A note, shown under the key in the picker. |
| Content | Text, or a file up to 20 MB. |

Tuckbox asks before discarding unsaved changes.

**Types.** Add one with `＋`, or remove several with **Delete types…**, where
you choose whether to keep their entries. Types cannot be renamed. Names are
case-sensitive. Command cannot be deleted, because only its entries can be run
or found with `tuckbox ?key`.

**Deleting.** Click **Delete entries**, tick what you want and confirm. The
confirmation names everything that will be removed.

## More features

### Commands

Turn on **Allow running this command** for a Command entry. In the picker,
`Shift`+`Enter` shows it and a second `Shift`+`Enter` runs it. Plain `Enter`
only copies.

<p align="center">
  <img src="docs/screenshots/command.png" alt="A command with running allowed">
</p>

### Entries in parts

Turn on **Hand this over in parts** to copy one line at a time, for example a
username and then a password. The line numbers in the editor are the parts.
Blank lines are skipped, and a long wrapped line is still one part. You can
also split by paragraph or sentence. The picker shows the number of parts, not
the content.

In Preferences, choose how to move to the next part:

- **As I paste**: the next part is copied after you paste. X11 only.
- **When I press the picker shortcut**: each press gives the next part. Use
  this if a clipboard history tool makes parts skip.

### Automatic pasting

Turn on **Paste automatically after choosing** and Tuckbox presses Ctrl+V in
the window you were in. Increase **Paste delay** if it misses.

| Session | Helper | Extra setup |
|---|---|---|
| X11 | `xdotool` | None |
| Sway, Hyprland, other wlroots | `wtype` | None |
| GNOME, KDE | `ydotool` | Device access, then log out and in |

`./setup.py` offers to install the right one.

### Import from a spreadsheet

**From sheet** reads `.xlsx` and `.csv` (UTF-8, UTF-16 or cp1252, which Excel
often writes). The first row holds column names:

| Column | Holds | Required |
|---|---|:---:|
| `key` | Search key | ✅ |
| `body` | Content | ✅ |
| `kind` | Type, created if missing. Blank means `command` | |
| `note` | Description (also `description`, `purpose`, `about`, `why`, `comment`) | |
| `tags` | Keywords, separated by commas | |
| `queue` | `yes` to hand the entry over in parts | |
| `split` | `line` (the default), `paragraph` or `sentence` | |
| `run` | `yes` to allow running it. `command` entries only | |

A row with no key or no content is skipped.

The first press shows a preview. The second imports.

### Terminal lookups

```
tuckbox ?git undo
```

The matching command appears at your next prompt. It does not run until you
press Enter. This only finds Command entries, and works in bash, zsh and fish.
In fish, run `set -U fish_features qmark-noglob` or quote it:
`tuckbox "?git undo"`.

### Packs

**Export** saves your entries to a `.tuckbox` file and **Import** installs
one. Imported keys are prefixed with the pack name, such as
`starter/gmail-login`. A pack can only be installed once. To install a second
copy, rename the file. A damaged pack is rejected completely. **Delete
packs…** removes them.

<p align="center">
  <img src="docs/screenshots/packs.png" alt="Selecting a pack to delete">
</p>

`tuckbox seed` adds a few example entries.

### Other

- Files can be entries too, and can be dragged onto the editor.
- Frequently used entries appear first in the picker.
- The tray icon opens the picker, or a menu on right-click.

## Settings

Changes are saved as you make them.

| Setting | What it does |
|---|---|
| Key that opens the picker | Your shortcut. |
| Start Tuckbox when I log in | Starts it in the background. |
| Show a tray icon while running | Shows an icon near the clock. |
| Closing a window keeps Tuckbox running | If off, closing quits. |
| Show created dates in lists | Shows when entries were added. |
| Paste automatically after choosing | Presses Ctrl+V for you. Off by default. |
| Send Ctrl+Shift+V instead of Ctrl+V | For terminals. |
| Move through a multi-part entry | On paste, or on each shortcut press. |
| Close the picker after choosing | If off, you can copy several entries. |
| Results shown in the picker | 5 to 200. |
| Paste delay (ms) | Wait before pasting. |
| Run the command straight away | For terminal lookups. |
| Keep my library | Keeps your entries when uninstalling. |
| Uninstall Tuckbox | Removes the app. |

The same information is in the app under **Manual**.

<p align="center">
  <img src="docs/screenshots/manual.png" alt="The manual in the app">
</p>

## Updating

Go to **Preferences**, then **Updates**, and click **Check for updates**. After
installing, restart Tuckbox. It also checks on start, at most once every six
hours, and only tells you if there is a new version.

```bash
tuckbox update          # check, then ask before installing
tuckbox update --check  # check only
```

Package installs (`.deb`, `.rpm`) are updated with `apt` or `dnf`, and Tuckbox
shows the command. The check reads [`app-update.txt`](app-update.txt) from
this repository and sends nothing about you.

## Troubleshooting

Run `tuckbox doctor`. It shows what is set up and how to fix what is not.

| Problem | Fix |
|---|---|
| Shortcut does nothing | Another program uses it. Pick a different one. |
| Picker opens behind other windows | Check `picker focus` in doctor. It shows the command to change it. |
| Automatic pasting does nothing | Press **Test pasting** in Preferences. On GNOME and KDE you may need to log out and in. |
| Changes have no effect | Run `tuckbox restart`. |
| `tuckbox ?key` does nothing | Open a new terminal. |
| App does not start | Run `tuckbox doctor`. If GTK 4 is missing, run `./setup.py`. |
| Parts skip ahead | Set parts to move on the picker shortcut. |
| Update check fails | Check that you can reach github.com. |

## Your data

| What | Location |
|---|---|
| Entries | `~/.local/share/tuckbox/snips.db` |
| Settings | `~/.config/tuckbox/settings.json` |

To back up or move your entries, copy the first file.

## Uninstalling

Run `tuckbox uninstall`, or use **Preferences**, then **Uninstall Tuckbox**.
This removes the app, launcher, icon, startup entry and both shortcuts.

It shows seven numbered steps and what each one removes. From the app, and
from a terminal on a desktop, a window shows the same with a progress bar.
Use `--no-window` for the terminal only.

<p align="center">
  <img src="docs/screenshots/uninstall.png" alt="The uninstall window">
</p>

A notification appears when installing or uninstalling starts and finishes.
On Linux this needs a desktop that shows notifications. The `.deb` sends them
only when installed with `sudo` from a desktop session. The `.rpm` sends
none.

With **Keep my library** ticked, your entries stay. Without it, a backup of
all entries is saved as `tuckbox-backup-<date>.tuckbox` in your home folder
first. If the backup fails, nothing is removed.

## For developers

Python 3.10+, GTK 4 through PyGObject and SQLite.

- [ARCHITECTURE.md](ARCHITECTURE.md): how the code fits together
- [docs/BUGS.md](docs/BUGS.md): bugs fixed before 1.0.0 and their causes
- [TESTING.md](TESTING.md): what is tested and what to check by hand
- [CONTRIBUTING.md](CONTRIBUTING.md): what to run before committing

```bash
./bin/tuckbox manage                      # run without installing
bash tools/test.sh                        # run the tests away from your desktop
python3 tools/test-report.py              # refresh the test list
python3 tools/test-report.py --check      # fail if the list is stale
python3 tools/test-report.py --xlsx test-cases.xlsx     # list as a spreadsheet
```

## License

[MIT](LICENSE) © 2026 Khavish Auckaloo.
