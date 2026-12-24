"""The text of the manual shown in the app.

Each section is a heading and a list of blocks:

    ("p",     "a paragraph")
    ("list",  ["a point", "another point"])
    ("rows",  [("the thing", "what it does")])
    ("tip",   "something set apart")
    ("image", ("file.png", "the caption"))

Images are files in assets/manual/; a missing one is skipped. Write plain
text; render() does the escaping.
"""

from __future__ import annotations

SECTIONS: list[tuple[str, list[tuple[str, object]]]] = [
    (
        "What Tuckbox is for",
        [
            ("p",
             "Everyone retypes the same things. An email signature, a "
             "postal address, a reference number, a command you can "
             "never quite remember, an emoji that is three menus deep. "
             "Tuckbox is somewhere to keep those, and a way to get at "
             "them without going looking."),
            ("p",
             "You press one key combination, anywhere, in any app. A "
             "small search box appears. You type part of what you want, "
             "press Enter, and it is on your clipboard ready to paste — "
             "or, if you turn that on, pasted for you straight away."),
            ("p",
             "There are two windows. This one is the library, where you "
             "add and organise things. The other is the picker, the "
             "small search box that the shortcut opens. You will spend "
             "almost all your time in the picker and hardly any here."),
            ("image", ("library.png",
                       "The library window: your types on the left, your "
                       "entries in the middle, the editor on the right.")),
        ],
    ),
    (
        "A walk through it, start to finish",
        [
            ("p",
             "This is the whole tool, in the order you will meet it. "
             "Ten minutes and you will not need this page again."),

            ("h", "Step 1 — give the picker a key"),
            ("p",
             "Open Preferences at the bottom of the sidebar. Click the "
             "key field under Global shortcut, press the combination you "
             "want — Ctrl+Shift+Space and Ctrl+Shift+Q are both out of "
             "the way of most apps — and click Apply. Until you do this "
             "the picker has no key, and nothing else here will be much "
             "use."),
            ("p",
             "There is a second key field just under it for the library "
             "window, if you want to open this window the same way. That "
             "one is optional."),
            ("image", ("preferences.png",
                       "Preferences. The shortcut fields are near the "
                       "top; each shows the key that is bound right now, "
                       "and Remove gives it back.")),

            ("h", "Step 2 — make a type to file things under"),
            ("p",
             "A type is a label you group entries under. Press ＋ New "
             "type at the top of the sidebar, give it a name — Logins, "
             "Addresses, whatever matches how you think — and pick an "
             "icon if you want one. Tuckbox ships with one type, "
             "Command, and leaves the rest to you."),
            ("p",
             "Names keep the case you typed. Work and work are two "
             "different types, the same way they are two different "
             "words, so write them the way you want to read them."),

            ("h", "Step 3 — add your first entry"),
            ("p",
             "Press New entry. Fill in the search key — this is what you "
             "will type to find it later, so make it something you would "
             "actually think of. Choose the type. Put what you want "
             "copied in the Content box. Save."),
            ("p",
             "Description and Keywords are both optional. Keywords are "
             "extra words you might search by that are not in the key — "
             "putting postal and zip on an address means either one "
             "finds it."),
            ("image", ("editor.png",
                       "An entry open for editing. Note the numbered "
                       "lines down the left of the Content box, and "
                       "“4 parts” beside the switch above it.")),

            ("h", "Step 4 — find it and paste it"),
            ("p",
             "Press your shortcut. Anywhere — in a browser, a terminal, "
             "a form. Type a few letters of the key, press Enter, and it "
             "is on your clipboard. Paste with Ctrl+V as usual."),
            ("p",
             "The picker is deliberately almost empty: a search box and "
             "a list of what matches. Escape closes it and nothing is "
             "copied."),
            ("image", ("picker-search.png",
                       "The picker, part-way through a search. The "
                       "funnel at the right of the box decides where it "
                       "looks.")),

            ("h", "Step 5 — decide where searching looks"),
            ("p",
             "Click the funnel inside the search box. You can look in "
             "the search key, the keywords, the type, or any mix. Click "
             "a line to turn it on, click it again to turn it off, then "
             "Save. Cancel leaves things as they were and Reset goes "
             "back to the search key on its own."),
            ("p",
             "Both windows have the same funnel and share one setting. "
             "New boxes start on the search key alone, so a short word "
             "finds what you named rather than everything that mentions "
             "it."),
            ("image", ("search-funnel.png",
                       "The funnel open. Ticked lines are the ones being "
                       "searched.")),

            ("h", "Step 6 — things that go in more than one box"),
            ("p",
             "An address goes into four boxes, a login into two. Turn on "
             "Hand this over in parts and the entry stops being one "
             "lump: pick it once for the first part, press your shortcut "
             "again for the next."),
            ("p",
             "The numbers down the left of the Content box are those "
             "parts, so you can see what you will get before you pick "
             "anything. A blank line shows a dot instead of a number and "
             "is skipped entirely. If you paste a whole paragraph in, it "
             "is one line however many rows it fills on screen — the box "
             "only wraps it — so it gets one number and gives you one "
             "part until you put real line breaks in yourself."),

            ("h", "Step 7 — commands, if you want them"),
            ("p",
             "Entries of the Command type can do something no other type "
             "can: run. Turn on Allow running this command and, in the "
             "picker, Shift+Enter shows you the exact command and waits. "
             "A second Shift+Enter runs it. Two presses, so a stray key "
             "cannot run anything, and you always read it first."),
            ("p",
             "Leave the switch off and a Command behaves like everything "
             "else — Enter copies it and you run it yourself. That is "
             "the sensible default."),
            ("image", ("command.png",
                       "A Command entry. The switch below the content "
                       "is what allows running.")),

            ("h", "Step 8 — sharing, and tidying up"),
            ("p",
             "Export writes your entries to a single pack file you can "
             "keep as a backup or send to somebody. Import installs one. "
             "Everything from a pack keeps the pack name in front of its "
             "key, so an imported gmail-login shows as starter/gmail-"
             "login and sits beside your own without replacing it."),
            ("p",
             "Delete packs… at the bottom of the sidebar works like "
             "Delete types… and Delete entries: tick what you want gone, "
             "Select all and Clear are there if it is quicker, and "
             "Delete asks once before it does anything."),
            ("image", ("packs.png",
                       "Picking packs to delete. It says how many "
                       "entries will go with them.")),

            ("tip",
             "If you would rather not start from nothing, run  tuckbox "
             "seed  in a terminal and a handful of examples appear, so "
             "you can see the shape of it before writing your own."),
        ],
    ),
    (
        "The picker",
        [
            ("p",
             "The small window your shortcut opens. It is deliberately "
             "plain: a search box, some filters, and your results."),
            ("rows", [
                ("The search box",
                 "Type anything. Results narrow as you type. A whole "
                 "phrase works as well as a single word — spaces are "
                 "part of what you are searching for, not a separator."),
                ("The funnel, at the right of the box",
                 "Decides where the search looks: the search key, the "
                 "keywords, the type, or any mix of them. Click a line "
                 "to turn it on, click it again to turn it off, then "
                 "press Save. Cancel leaves things as they were, and "
                 "Reset goes back to the search key on its own. New "
                 "boxes start on the search key alone, so a short word "
                 "finds what you named rather than everything that "
                 "mentions it. The library search box has the same "
                 "funnel, and the two share one setting."),
                ("The result rows",
                 "Each row shows the search key, and underneath it the "
                 "description, a preview of the content, and the "
                 "keywords, separated by dots."),
            ]),
            ("image", ("picker-search.png",
                       "The picker, part-way through a search: the search "
                       "box with its funnel, and the results underneath.")),
            ("p", "Keys, while the picker is open:"),
            ("rows", [
                ("Enter", "Copy the highlighted entry and close."),
                ("Shift + Enter",
                 "The alternate action, and what it does depends on the "
                 "entry. On a Command with running allowed, the first "
                 "press writes the exact command into the bar at the "
                 "bottom and waits — nothing has run yet — and a second "
                 "Shift + Enter runs it. Two presses, so a stray key "
                 "cannot run anything, and you always see what you are "
                 "about to run before it happens. On an entry holding a "
                 "picture, Enter copies the picture itself and Shift + "
                 "Enter copies it as a file instead, which is what an "
                 "upload box or a file manager wants. On anything else "
                 "it does what Enter does."),
                ("Up / Down", "Move between results."),
                ("Right-click",
                 "Show everything about an entry — the full content, when "
                 "it was added, its type and keywords."),
                ("Escape", "Close without copying anything."),
            ]),
            ("p",
             "The picker never changes your library. It only reads from "
             "it, so there is nothing you can break in there by mistake."),
        ],
    ),
    (
        "The library window",
        [
            ("p",
             "This window, in three columns: the sidebar on the left, "
             "your entries in the middle, and the editor on the right."),
            ("rows", [
                ("All entries",
                 "Everything you have, with a count beside it."),
                ("The type rows",
                 "One per type, each with its icon and how many entries "
                 "it holds. Click one to see only those."),
                ("The ＋ button at the top",
                 "Create a new type. Types are yours to invent — Tuckbox "
                 "ships with none at all."),
                ("Delete types… at the bottom",
                 "Switches the sidebar into picking mode so you can tick "
                 "several types and remove them together. While you are "
                 "picking types, the entry list is locked, so the two "
                 "cannot be confused. Click a ticked row again to "
                 "untick it."),
                ("Packs",
                 "Appears only if you have installed a pack — a bundle of "
                 "ready-made entries shared as a single file. Every entry "
                 "from a pack keeps the pack's name in front of its key, "
                 "so an imported gmail-login shows as mylib/gmail-login "
                 "and sits beside your own without replacing it. That "
                 "prefix cannot be edited away. A pack can only be "
                 "installed once: importing the same one again is "
                 "refused, because it would make a second copy of every "
                 "entry it holds, and a third the time after that. "
                 "Delete it first if you want to install a newer "
                 "version. To get rid of a pack, "
                 "press “Delete packs…” at the bottom of the sidebar, "
                 "tick the ones you want gone, and press Delete twice — "
                 "the second press is the confirmation, and it says how "
                 "many entries go with it."),
                ("Preferences",
                 "Every setting, described further down this page."),
                ("Manual",
                 "This page."),
            ]),
        ],
    ),
    (
        "The middle column: your entries",
        [
            ("rows", [
                ("Sort by",
                 "Search key, type, or when it was added. Remembered "
                 "between sessions."),
                ("The filter box",
                 "Narrows the list as you type. This is for finding "
                 "things to edit — the picker is for finding things to "
                 "use."),
                ("New entry",
                 "Clears the editor and starts a blank one."),
                ("Delete entries",
                 "Puts a tick box on every row. Tick what you want gone, "
                 "then confirm. The confirmation lists exactly what will "
                 "be removed, by name, before anything happens. Click a "
                 "ticked row again to untick it."),
                ("From sheet",
                 "Reads entries out of an .xlsx or .csv file. Described "
                 "in its own section below."),
                ("Export",
                 "Saves your entries as a pack file you can keep or "
                 "share."),
                ("Import",
                 "Installs a pack somebody shared with you. It appears "
                 "as its own section in the sidebar."),
            ]),
        ],
    ),
    (
        "The editor: what each field is",
        [
            ("rows", [
                ("Search key",
                 "What you type in the picker to find this. The one field "
                 "that matters most. Two entries cannot share a key."),
                ("Type",
                 "Which group it belongs to — your own categories, "
                 "whatever you chose to make. Leave it unset and the "
                 "dropdown points you at ＋ to create one."),
                ("Keywords",
                 "Other words that should find this entry. Comma "
                 "separated. Useful when you would look for a thing "
                 "under more than one name."),
                ("Description",
                 "A note to yourself about what this is and why you "
                 "saved it. Shown under the search key in the picker. It "
                 "grows as you type."),
                ("Content",
                 "The thing itself — the text that gets copied. Two "
                 "buttons above it, Text and File, decide which kind "
                 "this is. Switching between them clears the other side, "
                 "and says so before it does."),
                ("Hand this over one line at a time",
                 "Each line is copied separately instead of all at once "
                 "— a username and then a password, say. Pick the entry "
                 "for the first line, then get the next one either by "
                 "pasting or by pressing your shortcut, whichever you "
                 "chose in Preferences. An entry set this way never "
                 "shows its content in the picker."),
                ("Text / File",
                 "Text for anything typed. File for a picture, a PDF, a "
                 "signature image — anything up to 20 MB. A file entry "
                 "puts the file on your clipboard, so it pastes into a "
                 "chat or an email as an attachment."),
                ("Save / Revert",
                 "Save writes your changes. Revert throws them away and "
                 "puts the fields back to what was last saved."),
            ]),
            ("image", ("editor.png",
                       "The editor, with a command entry open.")),
            ("tip",
             "If you start editing something and then click away — to "
             "another entry, another type, or Preferences — Tuckbox stops "
             "and asks whether to save first. It will not lose your work "
             "quietly."),
        ],
    ),
    (
        "Handing content over a part at a time",
        [
            ("p",
             "Turn on Hand this over in parts and the entry stops being "
             "one lump of text. The first time you pick it you get the "
             "first part; press your shortcut again and you get the "
             "next. Useful for anything that goes into a row of boxes — "
             "a username then a password, a street then a town then a "
             "postcode."),
            ("p",
             "The numbers down the left of the content box are those "
             "parts. Line 1 is the first thing you will get, line 2 the "
             "second, and so on, so you can see what you are going to "
             "get before you ever pick the entry."),
            ("p",
             "A blank line is marked with a dot instead of a number. "
             "Blank lines are never copied — they are spacing, not "
             "content — so the next press skips straight past them to "
             "the next line that has something on it. That is why the "
             "numbers can run 1, 2, 3 down a box that has gaps in it."),
            ("p",
             "Watch for one thing in particular. If you paste a whole "
             "paragraph into the box, it is one line, however many rows "
             "it appears to take up — the box only wraps it to fit the "
             "width. It gets one number, and you get one part. To break "
             "it up, put real line breaks in yourself where you want the "
             "parts to divide. The count beside the switch says how many "
             "parts you will actually get, and warns you when the answer "
             "is one."),
            ("tip",
             "By paragraph and by sentence are there for prose you do "
             "not want to re-type as lines. By line is the one that "
             "matches the numbers in the margin exactly."),
        ],
    ),
    (
        "Types, and why there is only one to begin with",
        [
            ("p",
             "A type is just a label you group entries under, with an "
             "icon so you can tell them apart at a glance. Addresses. "
             "Git commands. SQL snippets. Whatever matches how you "
             "actually think about your own material."),
            ("p",
             "Tuckbox ships with one type, Command, and nothing else. "
             "A set of categories somebody else chose is usually wrong "
             "for you, and half-used categories are worse than none, so "
             "every other type is one you made because you wanted it. "
             "A new type starts with a plain icon and keeps it until you "
             "pick one — Tuckbox does not guess a picture from the name "
             "you typed."),
            ("p",
             "Command is there because it is not only a label. It is the "
             "one type whose entries may be run in a terminal instead of "
             "copied, and the only type that `tuckbox ?key` can reach "
             "from a shell. Both of those are decided by the type, so "
             "the type has to exist for them to mean anything — which is "
             "why it cannot be deleted. Everything else about it is "
             "ordinary: rename nothing, file what you like under it, and "
             "an entry in it does not run unless you turn running on for "
             "that entry."),
            ("rows", [
                ("Making one",
                 "The ＋ at the top of the sidebar. Give it a name and an "
                 "icon. The icon can be an emoji, one or two letters, or "
                 "an image file you upload."),
                ("Deleting one",
                 "Delete types… at the bottom of the sidebar. You are "
                 "asked what should happen to any entries inside it — "
                 "keep them, or remove them too. Command is the one "
                 "type you cannot tick."),
                ("Two of the same name",
                 "Not allowed. Names are matched loosely, so “Meeting "
                 "Notes”, “meeting-notes” and “  MEETING  NOTES ” are "
                 "all one type, and the second attempt is refused rather "
                 "than making a near-twin you would have to tell apart "
                 "later. The same goes for entries, which are unique by "
                 "search key, and for packs, which are unique by name."),
                ("Renaming",
                 "Not directly. Make the new type, change the entries "
                 "over, then delete the old one."),
            ]),
        ],
    ),
    (
        "Importing from a spreadsheet",
        [
            ("p",
             "If you already keep this material in a spreadsheet, you do "
             "not need to retype it. The From sheet button reads .xlsx "
             "and .csv files."),
            ("p",
             "Put a header row at the top and name the columns. Tuckbox "
             "looks for these, and is relaxed about capitals and "
             "wording:"),
            ("rows", [
                ("key", "The search key. Required."),
                ("body", "The content. Required."),
                ("kind", "The type. A type that does not exist yet is "
                         "created for you. Blank means command."),
                ("note", "The description. Also accepted as description, "
                         "purpose, about, why or comment."),
                ("tags", "Keywords, comma separated."),
                ("queue", "yes to hand the entry over in parts."),
                ("split", "line (the default), paragraph or sentence."),
                ("run", "yes to allow running it. Command entries only."),
            ]),
            ("p",
             "The first time you press the button it shows you what it "
             "found — how many rows, how many new types, anything it "
             "could not read — without changing anything. Press it again "
             "to go ahead. Nothing is imported until that second press."),
        ],
    ),
    (
        "Looking things up in a terminal",
        [
            ("p",
             "Separate from the picker, and useful if you live in a "
             "shell. Type a question mark and your search key:"),
            ("p", "    tuckbox ?git undo"),
            ("p",
             "and the matching command appears on your next prompt, "
             "written out and ready to read. Nothing runs until you "
             "press Enter yourself. Everything after the question mark "
             "is the search key, spaces and all."),
            ("p",
             "This only ever finds entries of the Command type. The rest "
             "of your library is for the clipboard, and a prompt is a "
             "place where the next keypress may run what is sitting "
             "there — a password or a signature has no business being "
             "put there by accident. If the key you ask for belongs to "
             "another type, Tuckbox says so and does nothing."),
            ("p",
             "This needs a line in your shell's startup file, which "
             "./setup.py offers to add for you. It works in bash, zsh "
             "and fish. Run  tuckbox doctor  to see whether it is loaded "
             "in the shell you are in."),
            ("p", "To add it yourself, use the line for your shell:"),
            ("rows", [
                ("Bash, in ~/.bashrc", 'eval "$(tuckbox shell-init bash)"'),
                ("Zsh, in ~/.zshrc", 'eval "$(tuckbox shell-init zsh)"'),
                ("Fish, in config.fish",
                 "tuckbox shell-init fish | source"),
            ]),
            ("tip",
             "The setting Run the command straight away changes this: "
             "with it on, the command runs the moment you press Enter on "
             "the tuckbox line, instead of waiting on your prompt."),
        ],
    ),
    (
        "Pasting for you, instead of copying",
        [
            ("p",
             "Choosing an entry always copies it. Turn on Paste "
             "automatically after choosing and Tuckbox goes one step "
             "further and presses Ctrl+V for you, so the text lands "
             "where you were typing."),
            ("p",
             "It never needs to know which window that is. The picker "
             "hides, your desktop hands focus back to whatever had it "
             "before, and a moment later the keystroke goes in at system "
             "level — landing wherever focus now is. That is what Paste "
             "delay is for: handing focus back is not instant."),
            ("p",
             "This needs a helper tool, and which one depends on your "
             "desktop. ./setup.py works out which, offers to install it, "
             "and explains any permission it needs before changing "
             "anything. On GNOME and KDE the tool is ydotool, which "
             "needs access to a device file and a log out and back in "
             "afterwards."),
            ("p",
             "If a paste fails you get a notification saying why. The "
             "entry is on your clipboard either way, so Ctrl+V still "
             "works."),
            ("tip",
             "Not pasting? Press Test pasting in Preferences. It runs "
             "the tool and tells you exactly what is wrong, including "
             "the common case of the switch simply being off. "
             "tuckbox doctor says the same from a terminal."),
        ],
    ),
    (
        "Every setting in Preferences",
        [
            ("image", ("preferences.png",
                       "Preferences. Everything saves as you change it — "
                       "there is no save button and nothing to confirm.")),
            ("rows", [
                ("Key that opens the picker",
                 "The shortcut. None is set until you choose one. Click "
                 "the field, press the keys, click Apply. Combinations "
                 "are not free on every desktop — if nothing happens "
                 "when you press it, something else already owns it, so "
                 "pick another. A shortcut needs Ctrl, Alt or Super; "
                 "Shift alone only works with keys such as F9."),
                ("Start Tuckbox when I log in",
                 "Runs the background process at login, so your shortcut "
                 "works straight after a reboot without you opening "
                 "anything."),
                ("Show a tray icon while running",
                 "Puts an icon near your clock. Click it for the picker, "
                 "right-click for a menu."),
                ("Closing a window keeps Tuckbox running",
                 "On, the close button hides the window and the shortcut "
                 "keeps working. Off, closing quits the app outright and "
                 "the shortcut stops until you start it again."),
                ("Show created dates in lists",
                 "Adds the date each entry was added."),
                ("Paste automatically after choosing",
                 "Press Ctrl+V for you after copying. Off by default, "
                 "because copying always works and pasting depends on a "
                 "helper tool being set up."),
                ("Send Ctrl+Shift+V instead of Ctrl+V",
                 "Terminals use the shifted form for paste. Turn this on "
                 "if you mostly paste into a terminal."),
                ("Move through a multi-part entry",
                 "For an entry set to hand its content over one line at "
                 "a time. As I paste: each time you paste, the next line "
                 "is put on the clipboard ready for you. When I press "
                 "the picker shortcut: the key hands over the next line "
                 "instead, without opening anything. Pick the shortcut "
                 "if a clipboard history tool makes the parts skip "
                 "ahead on their own."),
                ("Close the picker after choosing",
                 "On, it gets out of your way. Off, it stays open so you "
                 "can copy several things in a row."),
                ("Results shown in the picker",
                 "How many rows at most. Between 5 and 200."),
                ("Paste delay (ms)",
                 "How long to wait for focus to return to your previous "
                 "window before sending the keystroke. Raise it if an "
                 "automatic paste sometimes misses."),
                ("Run the command straight away",
                 "For terminal lookups. Off, the command waits on your "
                 "prompt to be read. On, it runs immediately."),
                ("Keep my library",
                 "A tick box next to Uninstall. Ticked, your library is "
                 "left where it is so a reinstall finds it. Unticked, a "
                 "backup is written first, and if that fails nothing is "
                 "uninstalled."),
                ("Uninstall Tuckbox",
                 "Removes the app, its launcher, its icon and its "
                 "startup entry. A window with a progress bar lists "
                 "what is removed, and what could not be."),
            ]),
        ],
    ),
    (
        "Where your things are kept",
        [
            ("p",
             "Everything is on your own machine, in a single file. "
             "Nothing is sent anywhere, and Tuckbox has no account and "
             "no sync. It only goes online to look for a new version."),
            ("rows", [
                ("Your library",
                 "~/.local/share/tuckbox/snips.db"),
                ("Your settings",
                 "~/.config/tuckbox/settings.json"),
            ]),
            ("p",
             "To back it up, copy that first file somewhere safe. To "
             "move to another machine, copy it across."),
        ],
    ),
    (
        "When something is not working",
        [
            ("p",
             "Run  tuckbox doctor  in a terminal. It prints what is set "
             "up and what is not, in plain words, and tells you the one "
             "command to fix each thing it finds. It is the first thing "
             "to try and usually the last."),
            ("rows", [
                ("The shortcut does nothing",
                 "Something else owns that combination. Choose a "
                 "different one in Preferences."),
                ("The picker opens behind other windows",
                 "Check the picker focus line in doctor. If it says "
                 "strict, your desktop is set to never let a window come "
                 "forward, and doctor prints the command to change it."),
                ("Automatic pasting does nothing",
                 "Check the paste backend line in doctor. On GNOME and "
                 "KDE this usually means a log out and back in is still "
                 "needed."),
                ("Nothing I change takes effect",
                 "An old copy may still be running. Run  tuckbox "
                 "restart."),
                ("tuckbox ?key does nothing",
                 "The line in your shell startup file is only read by "
                 "new shells. Open a new terminal."),
            ]),
        ],
    ),
]
