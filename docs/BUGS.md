# Bugs fixed before 1.0.0, and what caused them

Found by reading through the code and by using the app. Each one has a test.
The numbers match the test names, so `bug07` is `test_bug07_...` in the file
named above its table.

"Reproduced" means the fault was made to happen before it was fixed. "Read"
means it was found in the code and could not be run at the time.

## Global shortcuts

Tests: `tests/test_bugs_shortcuts.py`

| # | What went wrong | What caused it | The fix | Found |
|--:|---|---|---|---|
| 1 | On Niri, Sway, Hyprland and River, setting the library key replaced the picker key | One marker comment for both, and the line was always built for the picker | One marker and one line for each action | Reproduced |
| 2 | **Remove** left the key bound on those compositors | Unbinding only knew about GNOME's settings | The line is taken out of the compositor's file too | Reproduced |
| 3 | The Niri line broke the config | It was added at the end of the file, outside `binds {}`, with a `#` comment that Niri does not accept | Added inside `binds {}`, commented with `//`. No `binds` block means no edit | Reproduced |
| 6 | On KDE and other portal desktops the library key was never set | Only the picker was registered with the portal | Both are registered. A key GNOME already holds is left to GNOME | Reproduced |
| 7 | Changing or removing a key did nothing while Tuckbox ran | A portal session accepts its shortcuts only once | The old session is closed and a new one opened | Reproduced |
| 8 | The portal key was often missing after start-up | Tuckbox listened for the reply after asking, so a quick reply was lost: 5 of 20 attempts worked against a stand-in desktop | Listen first, then ask: 20 of 20 | Reproduced |
| 9 | On GNOME, **Remove** could unbind your own shortcuts | Any command containing the word "tuckbox" counted as ours | Only commands that actually start Tuckbox count | Reproduced |
| 10 | Shift plus a letter could be set, so typing a capital opened the picker | Shift counted as a modifier like Ctrl | Shift alone is only accepted with keys that type nothing, such as F9 | Reproduced |
| 11 | An install folder with a space in its name broke the shortcut | The path was written without quotes | Quoted the way each file wants it: shell, `.desktop` or Niri | Read |

## Your data

Tests: `tests/test_bugs_data.py`

| # | What went wrong | What caused it | The fix | Found |
|--:|---|---|---|---|
| 12 | Uninstall deleted the library even when the backup failed | A failed backup and an empty library returned the same thing | A failed backup stops the uninstall before anything is removed | Reproduced |
| 13 | The backup left out every entry that came from a pack | It reused pack export, which skips those | The backup holds everything and remembers which pack each entry came from | Reproduced |
| 14 | **Duplicate** showed a hidden password in the picker | The copy lost the "hand over in parts" setting and the description | Every setting is copied; only the id and history start fresh | Reproduced |
| 15 | A damaged pack imported halfway, then said it was already installed | Each entry was saved on its own as it was read | The whole pack is checked first and saved in one step | Reproduced |
| 16 | A CSV saved by Excel came in with garbled letters | Anything not UTF-8 was read as Latin-1, but Excel often writes cp1252 | cp1252 is tried before Latin-1, and UTF-16 is recognised | Reproduced |

## Installing and uninstalling

Found by installing into an empty home folder and running it.

| # | What went wrong | What caused it | The fix | Found |
|--:|---|---|---|---|
| 23 | After `install.sh` or `pip install`, setup and uninstall crashed | `pyproject.toml` left out a subpackage | Listed, with a test in `tests/test_packaging.py` | Reproduced |
| 24 | The installer said **Installed** even when setup had failed | The result of `tuckbox setup` was not checked | A failed setup stops the install and says so | Reproduced |
| 25 | Uninstalling a pipx install left its folder and the `tuckbox` link | It was removed with pip, not pipx | pipx is used for a pipx install | Reproduced |

## Found by clicking through the app

| # | What went wrong | What caused it | The fix | Found |
|--:|---|---|---|---|
| 26 | A spreadsheet saying `Command` made a second **Command** type, whose entries could not run | Type names are case sensitive, and the built-in one is stored as `command` | A built-in type written as it is shown counts as that type | Reproduced |

## The tests themselves

Found by running them on a real GNOME Wayland desktop.

| # | What went wrong | What caused it | The fix | Found |
|--:|---|---|---|---|
| 27 | Running the tests used the real clipboard, settings file and notifications, and one failed on Wayland | They inherited the desktop session and home folder | Every test module starts in a temporary home with the session hidden, and `tools/test.sh` adds a virtual screen and a private bus | Reported |

## Found earlier in the same release

| # | What went wrong | What caused it | The fix |
|--:|---|---|---|
| 28 | A delete could remove more than the confirmation listed | Changing the selection left the second press armed | Any change asks again; `tests/test_gui_library.py` |
