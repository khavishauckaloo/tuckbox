# How Tuckbox is tested

This page lists what is tested automatically and what has to be checked by
hand.

- [If you are changing the code](#if-you-are-changing-the-code)
- [Running the tests yourself](#running-the-tests-yourself)
- [What is covered automatically](#what-is-covered-automatically)
- [What has to be checked by hand](#what-has-to-be-checked-by-hand)
- [Bugs found, and what now guards against them](#bugs-found-and-what-now-guards-against-them)
- [The test cases as a spreadsheet](#the-test-cases-as-a-spreadsheet)
- [How this page stays true](#how-this-page-stays-true)

---

## If you are changing the code

Run this before every commit:

```bash
python3 -m unittest discover -s tests && python3 tools/test-report.py --check
```

If it passes, CI should pass.

If you added, removed or renamed a test, refresh the list below and commit it:

```bash
python3 tools/test-report.py
```

CI fails if the list is out of date. Also:

- Add a bug you found by using the app to the
  [bugs table](#bugs-found-and-what-now-guards-against-them), with its test.
- Before a release, repeat the
  [manual checks](#what-has-to-be-checked-by-hand) and update the version.

See [CONTRIBUTING.md](CONTRIBUTING.md) for versions, test names and
screenshots.

---

## Running the tests yourself

```bash
git clone https://github.com/khavishauckaloo/tuckbox
cd tuckbox
python3 -m unittest discover -s tests
```

The tests take under a minute. Tests that need GTK or a display are skipped
without them. To run everything on Ubuntu or Debian:

```bash
sudo apt install python3-gi gir1.2-gtk-4.0 python3-openpyxl python3-coverage xvfb
xvfb-run -a dbus-run-session -- python3 -m coverage run -m unittest discover -s tests
python3 -m coverage report
```

`xvfb-run` provides a virtual screen. The tests use a temporary library and
fake the clipboard, shortcuts, autostart and terminal.

CI runs this on Linux for every push to `main`, and fails if line and branch
coverage drops below 70%. Child processes are not counted.

---

## What is covered automatically

<!-- generated: test-inventory -->

**543 automated tests**, across 19 areas. Generated from the suite by `tools/test-report.py`. CI checks it.

| Area | What it covers | Tests |
|---|---|---:|
| **Fixed bugs: your data** | Backups, uninstalling, packs, spreadsheets and copies | 7 |
| **Fixed bugs: shortcuts** | Bugs 1-11 in docs/BUGS.md | 12 |
| **Every command** | Each subcommand, run the way a terminal runs it | 16 |
| **Storage and packs** | The database, searching, and pack files | 42 |
| **The entry editor** | Fields, unsaved-change detection, content modes, drag and drop | 37 |
| **Types, settings and spreadsheets** | Types, icons, shortcuts, settings, importing from a spreadsheet, the manual | 240 |
| **The library window** | Real GTK windows: editing, deleting and preferences | 20 |
| **The picker and the app** | Real GTK windows: choosing, pasting, parts and the tray | 17 |
| **Install and desktop integration** | The launcher, autostart, uninstalling, the command line | 50 |
| **Nothing exists twice** | One entry per key, one type per name, one pack per name | 14 |
| **Installing it** | Icons, where the library is kept, the installers and the release workflow | 13 |
| **Living with packs** | Imported entries beside your own, and deleting a pack cleanly | 8 |
| **This page** | That the report below still matches the suite | 17 |
| **Running commands** | Commands open in a terminal with their output. | 5 |
| **Where searching looks** | The funnel: search key, keywords, type | 9 |
| **Documentation** | Every picture the README and the manual point at exists | 7 |
| **The terminal helper** | `tuckbox ?key` reaching Commands and nothing else | 7 |
| **Progress and notifications** | Uninstall steps, the progress window, and the install and uninstall messages | 17 |
| **Uninstalling** | Keyboard shortcuts are given back | 5 |
| | **Total** | **543** |

<details>
<summary>Every test, by name</summary>

Test names are written as sentences.

#### Fixed bugs: your data

`tests/test_bugs_data.py`

**Uninstall**

- Bug12 no backup means nothing is deleted
- Bug13 the backup holds imported entries too
**Import**

- Bug15 a damaged pack adds nothing
- Bug15 a failed write is rolled back
- Bug16 a cp1252 csv keeps its characters
**Duplicate**

- Bug14 a copy of a parts entry still hides its content
**Sheet type test**

- Bug26 command in a sheet is the built in type

#### Fixed bugs: shortcuts

`tests/test_bugs_shortcuts.py`

**Compositors**

- Bug01 the library key leaves the picker key alone
- Bug02 remove takes the line out
- Bug03 niri goes inside binds with a real comment
- Bug03 niri without a binds block is left alone
**Portal**

- Bug06 the library shortcut is bound too *(skipped without a desktop)*
- Bug07 a change opens a new session *(skipped without a desktop)*
- Bug08 it listens before it asks *(skipped without a desktop)*
**Gnome and general**

- Bug06 a key gnome holds is not bound twice
- Bug11 autostart files use double quotes
- Bug09 only commands that start tuckbox are claimed
- Bug10 shift alone is typing
- Bug11 a path with a space stays one word

#### Every command

`tests/test_cli_commands.py`

**Commands**

- Add list search and remove
- Add refuses a duplicate unless forced
- Add reads text and pictures from files
- Copy and paste
- Copying a picture
- Export and import
- Spreadsheets
- Seed and help
- Looking up a key for the shell
- Autostart and menu entry
- Uninstall asks first
- Uninstall uses a window from a terminal
- Shortcut
- Setup and restart
- Update
- Doctor reports without crashing

#### Storage and packs

`tests/test_core.py`

**Test database**

- Save and fetch
- Display falls back to key
- Update does not duplicate
- Unique key
- Key exists excludes self
- Bump use
- Kind counts
- Image blob round trip
- Preview for image reports size
- Preview collapses whitespace
- Preview truncates
- Tag list
- Seed only once
**Test search**

- Prefix groups a namespace
- Narrowing reaches one
- Mixed kinds for one word
- Exact key wins
- Kind filter
- Kind filter alone
- A type name finds its entries
- Fields can be narrowed to the key
- Fields can be narrowed to keywords
- A plain phrase needs no punctuation
- Tag match
- Keyword match
- Fuzzy subsequence
- Empty query returns everything
- No match returns nothing
- Limit is respected
- Use count breaks ties
- Case insensitive
- Content is never searched
- Subsequence rejects non subsequence
- Subsequence prefers contiguous
**Test packs**

- Round trip
- Imported commands are inert
- Importing the same pack twice is refused
- The refusal says which pack and how much is in it
- Deleting a pack lets it be imported again
- Restoring a backup is not blocked
- Rejects rubbish
- Delete pack

#### The entry editor

`tests/test_editor_logic.py`

**Test save logic**

- First save of a duplicate is refused and arms *(skipped without a desktop)*
- Second save overwrites the existing row *(skipped without a desktop)*
- Overwrite keeps the original created date *(skipped without a desktop)*
- Overwriting does not add a row *(skipped without a desktop)*
- A fresh key saves without confirmation *(skipped without a desktop)*
- Editing the same entry is not a clash *(skipped without a desktop)*
- Empty key is refused *(skipped without a desktop)*
- Empty content is refused *(skipped without a desktop)*
- Image mode without a file is refused *(skipped without a desktop)*
- Exec flag only sticks on commands *(skipped without a desktop)*
**Test dirty detection**

- Untouched form is clean *(skipped without a desktop)*
- Changed body is dirty *(skipped without a desktop)*
- Changed key is dirty *(skipped without a desktop)*
- Toggling the queue switch is dirty *(skipped without a desktop)*
- A swapped in file is dirty *(skipped without a desktop)*
- A dropped file is dirty *(skipped without a desktop)*
- Changed tags is dirty *(skipped without a desktop)*
- Changed type is dirty *(skipped without a desktop)*
- Changed exec flag is dirty *(skipped without a desktop)*
- A new image is dirty *(skipped without a desktop)*
- Blank new entry form is clean *(skipped without a desktop)*
- Partly filled new entry is dirty *(skipped without a desktop)*
- Whitespace only body is not work *(skipped without a desktop)*
- Preferences is never dirty *(skipped without a desktop)*
- Loading suppresses the check *(skipped without a desktop)*
**Test content mode**

- A custom type can hold an image *(skipped without a desktop)*
- Image mode without a file is refused *(skipped without a desktop)*
- The image type can hold plain text *(skipped without a desktop)*
- Switching to text drops a previously loaded image *(skipped without a desktop)*
- Text mode still needs something typed *(skipped without a desktop)*
- An image entry survives a save and reload *(skipped without a desktop)*
**Test sheet arming**

- The first press opens the chooser *(skipped without a desktop)*
- The second press imports instead of reopening *(skipped without a desktop)*
- The armed file is cleared once used *(skipped without a desktop)*
- A third press opens the chooser again *(skipped without a desktop)*
**Test drop wiring**

- Accept drops attaches a target for files and text *(skipped without a desktop)*
- A blank text drop is refused *(skipped without a desktop)*

#### Types, settings and spreadsheets

`tests/test_features.py`

**Test kinds**

- Builtins are listed first
- Adding a custom type
- Custom type label is readable
- Empty name is rejected
- A duplicate type is refused
- Duplicate check ignores spacing but not case
- The old shipped names are free to use
- Command is taken because it already exists
- A type already in the database is refused
- New types start with the default icon
- Builtin icons are not the default marker
- Setting an icon sticks
- Clearing an icon restores the default
- A builtin icon can be overridden
- An overlong icon is trimmed
- Slug strips punctuation
- A name already in use is refused
- The same word in another case is another type
- A fresh install has command and nothing else
- Command cannot be deleted
- Only command carries a shipped icon
- A type in the library shows even if never declared
- Removing a custom type
- Kinds found in the database are included
- Colours are stable and distinct
- Colour is a hex triplet
- Css covers every kind
- Only images are binary
**Test sorting and dates**

- Alphabetical
- Reverse alphabetical
- Newest first
- Oldest first
- Most used
- Unknown order falls back to name
- Every advertised order works
- Created text is populated
- Created text empty when unknown
- Used text reports never
- New entries get a created stamp
- Format size units
**Test shortcut parsing**

- Parses modifiers
- Super is recognised
- Primary maps to control
- Modifier order is normalised
- Rejects empty
- Pretty is human
- Portal syntax
- Hyprland syntax
- Sway syntax
- Nothing is bound by default
- The shipped settings carry no shortcut
- Compositor lines mention the command
- No compositor means no line
- Apply rejects rubbish
**Test sheets**

- Template round trips
- Header spellings are flexible
- A title column is no longer taken
- Missing columns explain themselves
- Image rows are skipped with a reason
- Duplicates are skipped not overwritten
- Overwrite updates in place
- Empty rows are skipped
- Unknown type becomes a new kind
- Sheets never grant execution
- Semicolon delimited file
- Multiline body survives
- Unsupported extension is refused
- Missing file is refused
- Xlsx round trip *(skipped without a desktop)*
- Summary reads sensibly
**Test duplicate lookups**

- Finds a duplicate label
- Label match ignores case
- Excludes the entry being edited
- Finds identical content
- Blank lookups find nothing
- Content lookup excludes self
**Test icon images**

- Uploading copies the file in
- The icon survives losing the original
- An image counts as customised
- An image replaces a text icon
- A text icon removes the image
- Use default clears an uploaded image
- Uploading twice leaves one file
- A missing file is refused
- A non image is refused
- An empty file is refused
- An oversized file is refused
- Ico files are accepted
- A dangling reference falls back
**Test bulk operations**

- Delete many removes exactly those
- Delete many with nothing is a no op
- Delete many ignores unknown ids
- Delete all of them
- Reassign kind moves entries
- Reassign keeps the content
- Delete by kind removes the lot
- Delete by kind of an unused type
**Test removable types**

- A type in use can be removed
- A removed builtin stays gone
- Entries still in the database keep their type visible
- A removed type stays out of the list
- The name is free again after removal
- Restore undoes a removal
- Removing everything leaves only command
**Test glyph fitting**

- A word is cut to two letters
- An emoji passes through whole
- A single letter is left alone
- Blank stays blank
**Test spreadsheet round trip**

- Every row lands
- Only the first sheet is read
- A phrase key survives whole
- Line breaks in content are kept
- An unknown type is created
- Keywords are split on commas
- Emoji come through intact
- Importing twice adds nothing the second time
**Test terminal lookup**

- An exact key wins outright
- A partial key resolves when only one fits
- An unknown key says so
- An empty query is refused
- A file entry is not offered to the shell
- Insert is what happens unless asked otherwise
- Every shell gets a function that defers to the real command
- An unknown shell is refused by name
- The rc line matches the shell
- The rc line does nothing once tuckbox is gone
**Test description field**

- A description survives a save
- It defaults to nothing
- It leads the line under the name
- The line copes without one
- It is never searched
**Test phrase keys**

- A long phrase finds its entry
- Trailing spaces are ignored
- Leading spaces are ignored
- Doubled spaces inside are ignored
- A tab counts as a space
- Case does not matter
- The longer key is not shadowed by the shorter one
- Tidy leaves a normal key alone
- Each shell takes the whole line after the question mark
- Zsh turns off globbing after defining the function
**Test description in lists**

- A multiline description is flattened for the row
- A very long description is cut
**Test fish quirks**

- The question mark is tested with a regex
- Both ways round the wildcard are offered
- The note names the flag
- The other shells need no note
**Test shell function marker**

- Every snippet exports the marker
- The marker is set before the function is used
- Fish sets it as an environment variable
- The posix shells export it
**Test paste backend choice**

- Wtype is chosen on a wlroots compositor
- Gnome gets ydotool even when wtype is installed
- X11 gets xdotool
- Nothing installed means no backend
- The problem names the tool to install
- Ydotool without its daemon is reported
- A working setup reports no problem
**Test focus policy report**

- Smart is reported without a complaint
- Strict names the setting and how to change it
- A desktop without gsettings says nothing
- A failed lookup says nothing
**Test manual content**

- Every section has a heading and something in it
- Every block is a kind the renderer knows
- Row blocks are pairs of real text
- No markup leaks into the prose
- Every picture the manual names is actually shipped
- Pictures carry a caption
- The manual documents every setting that exists
**Test usage counting**

- Bump use counts and timestamps
- An empty query ranks by usage
- Usage breaks ties but does not beat relevance
- Two equal matches are split by usage
**Test clipboard queue**

- Blank lines and padding are not parts
- A single line is not a queue
- Parts come out in order and then stop
- The counter names the part just handed over
- A forgotten queue goes stale
- Starting another entry replaces the queue
- Clear abandons it
- The queued flag survives a round trip
**Test sheet flags**

- Truthy reads what people actually type
- An unrecognised cell is not guessed
- The template rows are all the same width
- The queue column is read
- A runnable row is flagged in the summary
- Runnable needs the command type
- An unclear flag is reported not guessed
- Queued survives a pack round trip but exec ok does not
**Test queued preview**

- The preview counts parts instead of printing them
- An ordinary entry still previews its content
- Blank lines do not inflate the count
**Test run flag is never silently dropped**

- A plural type name is reported not swallowed
- The exact type still works
**Test served clipboard grace**

- An instant read is ignored *(skipped without a desktop)*
- A read after the grace window counts *(skipped without a desktop)*
- A read with nothing served does nothing *(skipped without a desktop)*
- Losing the clipboard reports once and stops *(skipped without a desktop)*
- Our own set content is not a loss *(skipped without a desktop)*
**Test update manifest**

- Version ordering is numeric not alphabetical
- The same version is not newer
- A leading v is tolerated
- Headings and notes are read
- A wrapped note stays one note
- Releases come back newest first whatever the file order
- An empty file offers nothing and says why
- The shipped manifest parses and matches the version
- Nothing is offered when you are on the newest
- The upgrade command targets the repository
- The upgrade installs the released tag
**Test shortcut readback**

- Tuckboxs own slot is read back
- A shortcut added by hand is found too
- Somebody elses shortcut is not claimed
- An empty binding is not a shortcut
- Nothing bound at all
- Other desktops are not guessed at
**Test queue advance setting**

- The default is to advance as you paste
- The old two switches are gone
- Every reader falls back to the same default
**Test paste problem is surfaced**

- Installed is not the same as working
- Not being in the group is named
- A working setup reports nothing
**Test paste probe**

- A working tool says so
- A failing tool passes on what it said
- A socket failure suggests the restart
- No backend falls back to the reasoned answer
- A hung tool is not a success
**Test ydotool socket**

- An existing setting is respected
- The runtime socket is found
- Nothing is invented when no socket exists
**Test wayland cannot hold the clipboard**

- Wayland cannot hold it *(skipped without a desktop)*
- X11 can *(skipped without a desktop)*
- No display cannot *(skipped without a desktop)*
**Only command ships**

- A fresh library shows command alone
- Seeding adds no new types
- Nothing seeded is set to run
- An entry with no type given lands in command
- Only command has a shipped label
- Only command has a shipped colour
- A type named text is just a type

#### The library window

`tests/test_gui_library.py`

**Editing**

- Adding duplicating and deleting
- Missing fields are refused
- Overwriting needs a second press
- Unsaved work is guarded
- New types
- Files and parts
- Searching and sorting
**Deleting**

- Entries need confirming
- Changing the selection asks again
- A second press backs out
- Types keeping or removing their entries
- Packs
**Preferences**

- Switches are saved
- The uninstall button opens the window
- No long help under the fields
- The manual opens
- Shortcuts
- Paste test results
- Updates
**Packs**

- Choosers open without error

#### The picker and the app

`tests/test_gui_picker.py`

**Picker**

- Enter copies the top match and closes
- Nothing matching says so
- Arrows move and escape closes
- Running takes two presses
- It says when there is no terminal
- Pictures copy as picture or file
- An entry in parts waits for the next press
- The shortcut hands over the next part
- Pasting for you
- A failed copy is shown not raised
- Search places are saved
- Right click and library jump
**Application**

- Closing the library hides it
- Tray setting
- Copying something else drops the queue
- An update is announced once
**Styles**

- The stylesheet has no parsing errors *(skipped without a desktop)*

#### Install and desktop integration

`tests/test_integration.py`

**Test autostart**

- Disabled by default
- Enable writes desktop entry
- Enable then state reports on
- Disable removes it
- Disable when off is harmless
- Enable is idempotent
- Systemd unit written when requested
- Launcher command is runnable
**Test compositor hints**

- Detects hyprland from desktop var
- Detects sway from socket
- Gnome gets no hint
- Every hint names the daemon
**Test desktop entry**

- Installs icon and launcher
- Menu entry does not launch the daemon
- Ensure creates it when missing
- Ensure is a no op once present
- Ensure repairs a stale exec line
- Ensure recreates a deleted icon
**Test uninstall**

- Removes everything by default
- Writes a backup before deleting
- The backup can be imported again
- No backup when asked
- Keep library spares it
- Removable paths default includes the library
- Removable paths with keep excludes the library
- Report lists what went
- Never removes a package unasked
- Source checkout is not pip uninstalled
- Safe to run twice
- Uninstall on a clean machine is harmless
**Test package removal**

- A plain uninstall is enough when it works
- It retries past an externally managed python
- A refusal is reported not swallowed
- The report says the package is still there
**Test launcher health**

- A stale exec is rewritten
- A good entry is left alone
- A missing copy is noticed
- A path with a space is quoted
- The report names every prerequisite
**Test desktop shortcut**

- An icon lands on the desktop
- It is executable so the desktop treats it as a launcher
- No desktop folder means no shortcut and no error
- Uninstalling takes it away
- The report mentions it
**Test system package detection**

- A deb install is recognised
- Rpm and arch name their own tools
- No marker means a pip install
- An unknown marker is ignored
- Removal refuses and names the right command
- Removal still tries pip without a marker

#### Nothing exists twice

`tests/test_no_duplicates.py`

**No duplicates**

- Two entries cannot share a key
- Saving over a key replaces rather than adds
- A type name cannot be used twice
- Only spacing is tidied away
- A different case is a different name
- A pack cannot be installed twice
- A refused pack import adds nothing
- A differently named pack is fine
**Pack names follow the file**

- The same file twice is still refused
- One extra letter makes a separate pack
- A different case makes a separate pack
- Each copy keeps its own prefix
- Renaming onto a name already taken is refused
- An explicit name is never second guessed

#### Installing it

`tests/test_packaging.py`

**Icons**

- Every icon the packaging needs is committed
- They still match the drawing
**Where things are kept**

- The xdg folders are used
- An explicit xdg setting wins
**Runnable anywhere**

- Python dash m tuckbox works
- The version flag needs no desktop
**The release workflow**

- It builds both packages
- Every package is attached to the release
- A missing package fails the release
- Nothing is published until everything built
**Pip packages test**

- Pip installs every package
**Isolation test**

- Settings go to a temporary home
- Every test module imports support first

#### Living with packs

`tests/test_packs_manage.py`

**Pack lifecycle**

- An imported entry sits beside your own
- An imported entry remembers which pack it came from
- Your own entries have no pack
- The pack is listed once it is in
- Deleting a pack takes its entries and nothing else
- Deleting a pack that is not there is harmless
- Two packs can bring the same key
- Importing the same pack twice is refused

#### This page

`tests/test_report.py`

**The report**

- It exists and says something
- It is up to date
- The count matches the suite
- Every test file is accounted for
- The manual checklist is still there
- The checklist has its rows
- The manual checklist names what it was run on
**The wiring**

- A workflow runs on every push
- Ci checks the report is current
- The readme shows the badge and links the report
- The readme states no test count of its own
- Both pages say how to make the spreadsheet
- Contributing says what to run before committing
- The routine is in testing md too
- The readme points at the guide
- Ci fails on a leaked handle
- The spreadsheet is not committed

#### Running commands

`tests/test_runner.py`

**Running a command**

- The command reaches the terminal as one argument
- No terminal is reported as none
- Pipes work and the output is shown
**Run permission**

- An entry without permission is only inserted
- An entry with permission runs

#### Where searching looks

`tests/test_scopes.py`

**Scope fields**

- Default is the key alone *(skipped without a desktop)*
- Settings agree with the module *(skipped without a desktop)*
- Nothing chosen falls back to the default *(skipped without a desktop)*
- Junk is dropped *(skipped without a desktop)*
- Order is the shown order not the stored one *(skipped without a desktop)*
- All three survive *(skipped without a desktop)*
- Every scope is a field search understands *(skipped without a desktop)*
- Each scope has a name and a reason *(skipped without a desktop)*
- Describe reads like a sentence *(skipped without a desktop)*

#### Documentation

`tests/test_screenshots.py`

**Readme pictures**

- The readme shows some
- Every one it names exists
- Nothing is left lying around
**Manual pictures**

- The manual shows some
- Every one it names ships with the app
- Each has a caption
- The helper knows about every one

#### The terminal helper

`tests/test_shell_scope.py`

**Terminal scope**

- A command resolves
- An exact key of another type is refused
- The refusal names the type it found
- A partial match never reaches another type
- A partial match finds a command
- An empty command type says so usefully
- The runnable type is the built in one

#### Progress and notifications

`tests/test_uninstall_progress.py`

**Progress test**

- Every step starts and ends in order
- Each note belongs to one step
- It says when it starts and finishes
- A failed backup says nothing was removed
- Files are listed before a folder goes
**Pipx test**

- Pipx removes its own install first
**Uninstall window test**

- It shows each step and fills the bar
- It opens on its own for the terminal
- No display means no window
- A window that never opens is reported
- What was left behind is mentioned
- A failure is shown and can be closed
**Install script test**

- Step count matches the steps *(skipped without a desktop)*
- A whole install shows every step *(skipped without a desktop)*
- A failed setup is not called installed *(skipped without a desktop)*
- A failed install is announced *(skipped without a desktop)*
**Deb messages test**

- Each package script says what it is doing *(skipped without a desktop)*

#### Uninstalling

`tests/test_uninstall_shortcuts.py`

**Remove shortcuts**

- Both the picker and the library are unbound
- It says which keys it gave back
- Nothing bound is said plainly
- One failure does not strand the other
- Uninstall calls it

</details>

<!-- end generated -->

---

## What has to be checked by hand

These need a real desktop, so they are checked by hand before a release. A row
is marked `Pass` only after someone has done it on that system.

**Tested on:** Ubuntu 26.04, GNOME on Wayland, fish shell
**Tester:** the maintainer · **Version:** an earlier build, before 1.0.0

| # | What | How to check it | Result |
|---|---|---|---|
| L-01 | Global shortcut | Set one in Preferences. Press it from a browser, a terminal and a file manager. | Pass |
| L-02 | Picker comes to the front | Summon it while another window is focused and maximised. | Pass |
| L-03 | Copy to clipboard | Pick an entry, then `Ctrl+V` in another app. | Pass |
| L-04 | Handing over in parts | Pick a multi-part entry, paste, press the shortcut again, paste again. | Pass |
| L-05 | Blank lines skipped | A part-by-part entry with gaps hands over only the lines with content. | Pass |
| L-06 | Running a command | `Shift+Enter` shows the command and waits; a second press runs it. | Pass |
| L-07 | Terminal helper | `tuckbox ?key` puts a Command on the prompt and refuses other types. | Pass |
| L-08 | Drag and drop | Drag a file from the file manager onto the content box. | Pass |
| L-09 | Library shortcut | The second shortcut opens the library window. | Pass |
| L-10 | Import a spreadsheet | Load an `.xlsx` through the GUI and check the entries and types. | Pass |
| L-11 | Export and re-import | Export, delete everything, import the file back. | Pass |
| L-12 | Pack lives beside your own | An imported `pack/key` sits next to your own `key`. | Pass |
| L-13 | Install | `./install.sh`, then find Tuckbox in the applications menu. | Pass |
| L-14 | Start at login | Turn it on, log out, log back in. | Pass |
| L-15 | Uninstall | Uninstall from inside the app; the launcher and both shortcuts go. | Pass |
| L-16 | Tray icon | It appears, and its menu opens the picker. | Pass |

## Bugs found, and what now guards against them

Most of these were found by using the app, the rest by writing tests.
Each one has a test.

The shortcut and data bugs fixed before 1.0.0 are listed with their causes
in [docs/BUGS.md](docs/BUGS.md).

| What went wrong | Why | What stops it now |
|---|---|---|
| A delete confirmation covered more than it asked about | Changing the selection after the first press left the second press armed | Any change to the selection asks again; `test_gui_library.py` |
| The picker opened behind other windows | Wayland will not re-raise a surface that was mapped and then hidden | The picker is rebuilt on each summon; focus checked on a nested compositor |
| Copying silently did nothing | A Wayland client may only set the clipboard while it holds focus, and the picker hides at that moment. GTK reported success | Clipboard ownership is not attempted on Wayland; it falls back to `wl-copy` |
| The first part of a multi-part entry vanished | Auto-paste pasted part one into whatever had focus *and* advanced the queue | Auto-paste is skipped for part-by-part entries |
| Parts were skipped | Two mechanisms were advancing the queue | One setting decides which advances it |
| Export, delete all types, re-import lost most types | `import_pack` kept a hardcoded list of allowed types and dropped the rest | The real type is kept and registered; round-trip asserted field by field |
| A pasted paragraph gave one part, not many | It is one line; the box only wrapped it | Numbered lines in the margin, and a count that warns when the answer is one |
| Importing a pack twice doubled everything | Duplicate keys were renamed instead of refused | A pack already installed is refused; a renamed file installs as its own pack |
| Packs could not be ticked for deletion | The sidebar click handler assumed it only ever served types | The sidebar answers to both modes; selection driven through the real gesture in a test |
| A `Text` type appeared in a fresh library | The examples created one, and an entry with no type given defaulted to it | Only `command` ships; every fallback points at it |
| A pale frame around every window | GTK draws the window border on its own node, which the dark stylesheet never claimed | The decoration and popover arrow are styled |
| The release workflow failed on its own tarball | `tar` wrote the archive into the directory it was reading | The archive is built elsewhere and moved back |

---

## The test cases as a spreadsheet

To get the test list as a spreadsheet:

```bash
python3 tools/test-report.py --xlsx tuckbox-test-cases.xlsx
```

The workbook has a **Summary** sheet and one sheet per area.

| Column | What is in it |
|---|---|
| ID | A stable case number, e.g. `SCOP-001`, prefixed by its area |
| Group | The behaviour being tested, e.g. *Scope fields* |
| Test case | What the test checks, written as a sentence |
| Automated | Whether a machine runs it |
| Result | `pass`, or `skipped (no desktop)` for the GTK ones |

It needs `openpyxl`:

```bash
pip install --break-system-packages openpyxl
```

The file is not committed, because a stored copy would go out of date. Manual
checks are not included.

---

## How this page stays true

`tools/test-report.py` generates the table under *What is covered
automatically*, and CI checks that it is current:

```bash
python3 tools/test-report.py
```

The [spreadsheet](#the-test-cases-as-a-spreadsheet) comes from the same data.
