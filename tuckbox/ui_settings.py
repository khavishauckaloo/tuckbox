"""Preferences, the manual, updates, shortcuts and uninstalling.

Part of ManagerWindow, kept here so no one file holds the whole window.
"""

from __future__ import annotations


import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import (  # noqa: E402
    Gdk, GLib, Gtk,
)

from . import (  # noqa: E402
    clipboard, config, integration, shortcuts, ui_uninstall,
)
from . import __version__  # noqa: E402

CONTENT_HINTS = {
    "text": "The text that gets copied.",
    "emoji": "The emoji or kaomoji itself, e.g.  😂  or  ¯\\_(ツ)_/¯",
    "image": "Pick an image file. The bytes are stored in the library.",
    "command": "The command line. Copied by default; run only if you allow it.",
    "template": "Use {{name}} for fields you fill in after pasting.",
}
MAX_FILE_BYTES = 20 * 1024 * 1024

DEFAULT_HINT = ("What gets copied when you pick this entry. You can drag "
                "text or a file straight in from another window.")


class SettingsMixin:
    def _test_paste(self) -> None:
        """Run the paste tool and say what happened, in words.

        Everything else about pasting is inference — a tool is
        installed, a device is writable — and all of it can look fine
        while nothing pastes. This runs the thing.
        """
        import threading

        self.paste_test_btn.set_sensitive(False)
        self.env_note.set_text("Testing…")
        self.env_note.set_visible(True)

        def work() -> None:
            works, said = clipboard.paste_probe()
            GLib.idle_add(self._paste_tested, works, said)

        threading.Thread(target=work, daemon=True).start()

    def _paste_tested(self, works, said) -> bool:
        self.paste_test_btn.set_sensitive(True)
        wanted = bool(self.settings.get("auto_paste"))
        if works and wanted:
            self.env_note.remove_css_class("status-warn")
            self.env_note.set_text(f"✓  {said}, and the switch above is on.")
            self._note("Pasting works.")
        elif works:
            self.env_note.remove_css_class("status-warn")
            self.env_note.set_text(
                f"✓  {said}, but 'Paste automatically after choosing' is "
                f"off, so nothing will paste by itself."
            )
            self._note("Pasting works, but the switch above is off.")
        else:
            self.env_note.add_css_class("status-warn")
            self.env_note.set_text(f"⚠  {said}")
            self._note("⚠  Pasting does not work — see above.")
        return False

    def _check_updates(self, quiet: bool = False) -> None:
        """Ask GitHub what the newest version is.

        On a thread: a slow or unreachable network would otherwise freeze
        the window for the whole timeout. quiet is the check at start-up,
        which says nothing unless there is something to say.
        """
        import threading

        from . import updates

        if not quiet:
            self.update_btn.set_sensitive(False)
            self.update_label.set_text("Checking…")

        def work() -> None:
            found, problem = updates.check(__version__)
            GLib.idle_add(self._updates_checked, found, problem, quiet)

        threading.Thread(target=work, daemon=True).start()

    def _updates_checked(self, found, problem, quiet) -> bool:
        from . import updates

        self._update_found = found
        if hasattr(self, "update_btn"):
            self.update_btn.set_sensitive(True)

        if problem:
            if not quiet:
                self.update_label.set_text(f"Could not check — {problem}.")
                self._note(f"⚠  Could not check for updates — {problem}")
            return False

        if not found:
            if not quiet:
                self.update_label.set_text(
                    f"Tuckbox {__version__} is the newest version."
                )
                self._note("You are up to date.")
            return False

        newest = found[0]
        changes = "\n".join(release.text() for release in found)
        self.update_label.set_text(
            f"Tuckbox {newest.version} is available. You have "
            f"{__version__}.\n\n{changes}"
        )
        advice = updates.package_advice(newest.version)
        if advice:
            # apt or dnf owns these files; pip must not write over them.
            self.update_label.set_text(
                f"Tuckbox {newest.version} is available.\n\n{changes}"
                f"\n\n{advice}"
            )
            self.install_btn.set_visible(False)
        else:
            self.install_btn.set_visible(True)
        self._note(f"Tuckbox {newest.version} is available.")
        return False

    def _install_update(self) -> None:
        """Install the newest version over this one."""
        import subprocess
        import sys
        import threading

        from . import updates

        found = getattr(self, "_update_found", [])
        if not found:
            return
        version = found[0].version
        command = updates.upgrade_command(sys.executable, version)

        self.install_btn.set_sensitive(False)
        self.update_btn.set_sensitive(False)
        self.update_label.set_text(f"Installing Tuckbox {version}…")

        def work() -> None:
            try:
                done = subprocess.run(command, capture_output=True,
                                      text=True, timeout=600)
                ok = done.returncode == 0
                detail = (done.stderr or done.stdout or "").strip()
            except (OSError, subprocess.SubprocessError) as exc:
                ok, detail = False, str(exc)
            GLib.idle_add(self._update_installed, ok, version, detail, command)

        threading.Thread(target=work, daemon=True).start()

    def _update_installed(self, ok, version, detail, command) -> bool:
        self.update_btn.set_sensitive(True)
        if not ok:
            tail = detail.splitlines()[-1] if detail else "no reason given"
            self.install_btn.set_sensitive(True)
            self.update_label.set_text(
                f"The update did not install — {tail}\n\n"
                f"You can do it by hand with:\n    " + " ".join(command)
            )
            self._note("⚠  The update did not install.")
            return False

        self.install_btn.set_visible(False)
        self.update_label.set_text(
            f"Tuckbox {version} is installed. This window is still running "
            f"the old version, so close it and open Tuckbox again."
        )
        self._note(f"Tuckbox {version} installed — restart to use it.")
        from . import notify

        notify.send("Tuckbox updated",
                    f"Version {version} is installed. "
                    f"Close and reopen Tuckbox to use it.")
        return False

    def _build_manual_page(self) -> Gtk.Widget:
        """The manual, rendered from manual.SECTIONS.

        Plain widgets rather than a web view: it has to match the rest of
        the window and work without a browser engine. Everything that
        reaches Pango is escaped, because the text is prose and prose
        contains ampersands.
        """
        import pathlib
        from html import escape

        from . import manual

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        page.add_css_class("editor")
        page.add_css_class("manual")
        scroller.set_child(page)

        title = Gtk.Label(label="Manual", xalign=0.0)
        title.add_css_class("page-title")
        page.append(title)

        intro = Gtk.Label(xalign=0.0)
        intro.set_wrap(True)
        intro.set_selectable(True)
        intro.add_css_class("field-hint")
        intro.set_max_width_chars(100)
        intro.set_halign(Gtk.Align.START)
        intro.set_text(
            "Everything Tuckbox does and what each control is for. "
            "Nothing here changes any setting — it is only reading."
        )
        page.append(intro)

        MEASURE = 100

        def body(text: str) -> Gtk.Label:
            label = Gtk.Label(xalign=0.0)
            label.set_wrap(True)
            label.set_selectable(True)
            label.set_max_width_chars(MEASURE)
            label.set_halign(Gtk.Align.START)
            label.add_css_class("manual-body")
            label.set_text(text)
            return label

        for heading, blocks in manual.SECTIONS:
            page.append(self._section(heading))
            for kind, content in blocks:
                if kind == "p":
                    page.append(body(str(content)))
                elif kind == "h":
                    # A step heading inside a section, for the
                    # walkthrough: smaller than a section title, but
                    # clearly a new thing starting.
                    step = body(str(content))
                    step.remove_css_class("manual-body")
                    step.add_css_class("manual-step")
                    page.append(step)
                elif kind == "tip":
                    note = body(str(content))
                    note.remove_css_class("manual-body")
                    note.add_css_class("manual-tip")
                    page.append(note)
                elif kind == "list":
                    for item in content:  # type: ignore[union-attr]
                        page.append(body(f"•  {item}"))
                elif kind == "image":
                    name, caption = content  # type: ignore[misc]
                    shot = (pathlib.Path(manual.__file__).parent
                            / "assets" / "manual" / name)
                    if not shot.exists():
                        continue
                    frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                                    spacing=6)
                    frame.add_css_class("manual-shot")
                    frame.set_halign(Gtk.Align.START)
                    picture = Gtk.Picture.new_for_filename(str(shot))
                    picture.set_can_shrink(True)
                    picture.set_content_fit(Gtk.ContentFit.CONTAIN)
                    # Its own height, not the scroller's: without this a
                    # Picture in a vertical box collapses to nothing.
                    picture.set_size_request(-1, 430)
                    picture.add_css_class("manual-picture")
                    frame.append(picture)
                    if caption:
                        text = body(caption)
                        text.remove_css_class("manual-body")
                        text.add_css_class("manual-caption")
                        frame.append(text)
                    page.append(frame)
                elif kind == "rows":
                    grid = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                                   spacing=8)
                    grid.add_css_class("manual-rows")
                    for term, meaning in content:  # type: ignore[union-attr]
                        row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                                      spacing=2)
                        row.add_css_class("manual-row")
                        name = Gtk.Label(xalign=0.0)
                        name.set_wrap(True)
                        name.set_selectable(True)
                        name.set_max_width_chars(MEASURE)
                        name.set_halign(Gtk.Align.START)
                        name.add_css_class("manual-term")
                        name.set_markup(f"<b>{escape(term)}</b>")
                        row.append(name)
                        row.append(body(meaning))
                        grid.append(row)
                    page.append(grid)

        tail = Gtk.Label(xalign=0.0)
        tail.set_wrap(True)
        tail.set_selectable(True)
        tail.add_css_class("field-hint")
        tail.set_max_width_chars(100)
        tail.set_halign(Gtk.Align.START)
        tail.set_text(
            "Still stuck? Run  tuckbox doctor  in a terminal. It checks "
            "every part of the setup and prints the one command that "
            "fixes whatever it finds."
        )
        page.append(tail)
        return scroller

    def _build_settings_page(self) -> Gtk.Widget:
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        page.add_css_class("editor")
        scroller.set_child(page)

        title = Gtk.Label(label="Preferences", xalign=0.0)
        title.add_css_class("page-title")
        page.append(title)

        # ---- shortcuts ---------------------------------------------------
        page.append(self._section("Global shortcuts"))

        self._shortcut_rows = {}
        self._build_shortcut_row(
            page, "pick", "Key that opens the picker",
            "Unbind the key. The picker still opens from the tray, the "
            "menu entry, or by running tuckbox pick.",
        )
        self._build_shortcut_row(
            page, "manage", "Key that opens the library",
            "Unbind the key. The library still opens from the menu, the "
            "tray, or by running tuckbox.",
        )

        self.shortcut_note = Gtk.Label(xalign=0.0)
        self.shortcut_note.add_css_class("field-hint")
        self.shortcut_note.set_wrap(True)
        self.shortcut_note.set_selectable(True)
        self.shortcut_note.set_visible(False)
        page.append(self.shortcut_note)

        # ---- startup -----------------------------------------------------
        page.append(self._section("Startup"))

        self.s_autostart = Gtk.Switch()
        self.s_autostart.set_valign(Gtk.Align.CENTER)
        self.s_autostart.connect("notify::active", self._on_autostart_toggled)
        page.append(self._switch_row(
            self.s_autostart, "Start Tuckbox when I log in"))

        self.autostart_note = Gtk.Label(xalign=0.0)
        self.autostart_note.add_css_class("field-hint")
        self.autostart_note.set_wrap(True)
        self.autostart_note.set_selectable(True)
        page.append(self.autostart_note)

        # ---- window behaviour --------------------------------------------
        page.append(self._section("Window and tray"))

        self.s_tray = Gtk.Switch()
        self.s_tray.set_valign(Gtk.Align.CENTER)
        self.s_tray.connect("notify::active", self._on_tray_toggled)
        page.append(self._switch_row(
            self.s_tray, "Show a tray icon while running"))

        self.tray_note = Gtk.Label(xalign=0.0)
        self.tray_note.add_css_class("field-hint")
        self.tray_note.set_wrap(True)
        page.append(self.tray_note)

        self.s_close_tray = Gtk.Switch()
        self.s_close_tray.set_valign(Gtk.Align.CENTER)
        self.s_close_tray.connect("notify::active", self._on_setting_changed)
        page.append(self._switch_row(
            self.s_close_tray, "Closing a window keeps Tuckbox running"))

        self.s_dates = Gtk.Switch()
        self.s_dates.set_valign(Gtk.Align.CENTER)
        self.s_dates.connect("notify::active", self._on_dates_toggled)
        page.append(self._switch_row(
            self.s_dates, "Show created dates in lists"))

        # ---- pasting -----------------------------------------------------
        page.append(self._section("Pasting"))

        self.s_auto_paste = Gtk.Switch()
        self.s_auto_paste.set_valign(Gtk.Align.CENTER)
        self.s_auto_paste.connect("notify::active", self._on_setting_changed)
        page.append(self._switch_row(
            self.s_auto_paste, "Paste automatically after choosing"))

        self.s_term_paste = Gtk.Switch()
        self.s_term_paste.set_valign(Gtk.Align.CENTER)
        self.s_term_paste.connect("notify::active", self._on_setting_changed)
        page.append(self._switch_row(
            self.s_term_paste, "Send Ctrl+Shift+V instead of Ctrl+V"))

        self.s_queue_advance = self._no_scroll_steal(Gtk.DropDown.new_from_strings([
            "As I paste each part",
            "When I press the picker shortcut",
        ]))
        self.s_queue_advance.connect("notify::selected",
                                     self._on_setting_changed)
        self.queue_advance_note = Gtk.Label(xalign=0.0)
        self.queue_advance_note.set_wrap(True)
        self.queue_advance_note.add_css_class("field-hint")
        self.queue_advance_note.add_css_class("status-warn")
        self.queue_advance_note.set_margin_start(12)

        page.append(self._field(
            "Move through a multi-part entry", self.s_queue_advance))
        page.append(self.queue_advance_note)

        self.s_close = Gtk.Switch()
        self.s_close.set_valign(Gtk.Align.CENTER)
        self.s_close.connect("notify::active", self._on_setting_changed)
        page.append(self._switch_row(
            self.s_close, "Close the picker after choosing"))

        self.s_max = self._no_scroll_steal(Gtk.SpinButton.new_with_range(5, 200, 5))
        self.s_max.connect("value-changed", self._on_setting_changed)
        page.append(self._field("Results shown in the picker", self.s_max))

        self.s_delay = self._no_scroll_steal(
            Gtk.SpinButton.new_with_range(0, 500, 10)
        )
        self.s_delay.connect("value-changed", self._on_setting_changed)
        page.append(self._field("Paste delay (ms)", self.s_delay))

        test_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        test_row.set_margin_start(12)
        test_row.set_margin_top(4)
        self.paste_test_btn = Gtk.Button(label="Test pasting")
        self.paste_test_btn.set_tooltip_text(
            "Runs the paste tool to see whether it actually works. "
            "Nothing is typed anywhere."
        )
        self.paste_test_btn.connect("clicked", lambda *_: self._test_paste())
        test_row.append(self.paste_test_btn)
        page.append(test_row)

        self.env_note = Gtk.Label(xalign=0.0)
        self.env_note.add_css_class("field-hint")
        self.env_note.set_wrap(True)
        self.env_note.set_visible(False)
        page.append(self.env_note)

        # ---- removal -----------------------------------------------------
        # ---- terminal ----------------------------------------------------
        page.append(self._section("In a terminal"))

        self.s_term = Gtk.Switch()
        self.s_term.set_halign(Gtk.Align.END)
        self.s_term.connect("state-set", lambda *_: self._on_terminal_mode())
        page.append(self._switch_row(
            self.s_term, "Run the command straight away"))

        page.append(self._section("Updates"))

        self.update_label = Gtk.Label(xalign=0.0)
        self.update_label.set_wrap(True)
        self.update_label.set_selectable(True)
        self.update_label.add_css_class("field-hint")
        self.update_label.set_margin_start(12)
        self.update_label.set_text(f"You have Tuckbox {__version__}.")
        page.append(self.update_label)

        update_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        update_row.set_margin_start(12)
        update_row.set_margin_top(6)
        update_row.set_margin_bottom(8)

        self.update_btn = Gtk.Button(label="Check for updates")
        self.update_btn.connect("clicked", lambda *_: self._check_updates())
        update_row.append(self.update_btn)

        self.install_btn = Gtk.Button(label="Install it")
        self.install_btn.add_css_class("suggested-action")
        self.install_btn.set_visible(False)
        self.install_btn.connect("clicked", lambda *_: self._install_update())
        update_row.append(self.install_btn)
        page.append(update_row)

        page.append(self._section("Remove Tuckbox"))

        danger = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        danger.add_css_class("danger-zone")

        self.s_keep_library = Gtk.CheckButton(label="Keep my library")
        danger.append(self.s_keep_library)

        self.backup_note = Gtk.Label(xalign=0.0)
        self.backup_note.add_css_class("field-hint")
        self.backup_note.set_wrap(True)
        self.backup_note.set_selectable(True)
        danger.append(self.backup_note)

        remove_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.uninstall_btn = Gtk.Button(label="Uninstall Tuckbox")
        self.uninstall_btn.add_css_class("destructive-action")
        self.uninstall_btn.connect("clicked", lambda *_: self._on_uninstall())
        remove_row.append(self.uninstall_btn)

        self.uninstall_note = Gtk.Label(xalign=0.0)
        self.uninstall_note.add_css_class("field-hint")
        self.uninstall_note.set_wrap(True)
        self.uninstall_note.set_hexpand(True)
        self.uninstall_note.set_selectable(True)   # so the command can be copied
        remove_row.append(self.uninstall_note)
        danger.append(remove_row)
        page.append(danger)
        return scroller

    @staticmethod
    def _no_scroll_steal(widget: Gtk.Widget) -> Gtk.Widget:
        """Stop a spin button eating wheel events meant for the page."""

        def forward(controller, _dx, dy):
            node = controller.get_widget()
            while node is not None and not isinstance(node, Gtk.ScrolledWindow):
                node = node.get_parent()
            if node is None:
                return True
            adjustment = node.get_vadjustment()
            step = adjustment.get_step_increment() or 50
            target = adjustment.get_value() + dy * step * 3
            upper = adjustment.get_upper() - adjustment.get_page_size()
            adjustment.set_value(max(adjustment.get_lower(), min(target, upper)))
            return True

        controller = Gtk.EventControllerScroll.new(
            Gtk.EventControllerScrollFlags.VERTICAL
        )
        controller.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        controller.connect("scroll", forward)
        widget.add_controller(controller)
        return widget

    @staticmethod
    def _section(title: str) -> Gtk.Widget:
        label = Gtk.Label(label=title, xalign=0.0)
        label.add_css_class("section-head")
        return label

    def _switch_row(self, switch: Gtk.Switch, title: str) -> Gtk.Widget:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        row.set_margin_top(2)
        text = Gtk.Label(label=title, xalign=0.0)
        text.add_css_class("field-label")
        text.set_hexpand(True)
        text.set_wrap(True)
        row.append(text)
        row.append(switch)
        return row

    def _refresh_settings(self) -> None:
        self._loading = True

        self.s_auto_paste.set_active(bool(self.settings.get("auto_paste")))
        self.s_term_paste.set_active(bool(self.settings.get("paste_terminal_style")))
        self.s_close.set_active(bool(self.settings.get("close_on_select", True)))
        chose_shortcut = (
            self.settings.get("queue_advance", "paste") == "shortcut")
        self.s_queue_advance.set_selected(1 if chose_shortcut else 0)
        # Saying which one is actually in force. On Wayland nothing can
        # notice a paste, so "as I paste" quietly becomes the shortcut —
        # and a setting that does not do what it says is worse than one
        # that admits it.
        forced = (not chose_shortcut
                  and clipboard.session_type() == "wayland")
        self.queue_advance_note.set_text(
            "On Wayland, press the picker shortcut for each part."
            if forced else ""
        )
        self.queue_advance_note.set_visible(bool(forced))
        self.s_term.set_active(
            str(self.settings.get("terminal_action", "insert")) == "run"
        )
        self.s_tray.set_active(bool(self.settings.get("show_tray", True)))
        self.s_close_tray.set_active(bool(self.settings.get("close_to_tray", True)))
        self.s_dates.set_active(bool(self.settings.get("show_dates", True)))
        self.s_max.set_value(int(self.settings.get("max_results", 40)))
        self.s_delay.set_value(int(self.settings.get("paste_delay_ms", 80)))

        for name, row in self._shortcut_rows.items():
            saved = (self.settings.get(
                shortcuts.action_setting(name)) or "").strip()
            # Whatever the desktop actually has wins the display, so a
            # key that works is never shown as "not set".
            live = shortcuts.current_binding(name)
            row["pending"] = saved or live
            row["display"].set_label(shortcuts.pretty(row["pending"]))
        self.shortcut_note.set_visible(False)
        self._show_live_shortcut()

        state = integration.autostart_state()
        self.s_autostart.set_active(state.enabled)
        self.autostart_note.set_text(
            "Your compositor ignores desktop autostart. Add:\n    "
            f"{state.hint}" if state.hint else "")
        self.autostart_note.set_visible(bool(state.hint))

        app = self.get_application()
        status = app.tray_status() if hasattr(app, "tray_status") else ""
        self.tray_note.set_text(status)
        self.tray_note.set_visible(status.startswith("Tray icon not shown"))

        # paste_available() only says a tool is installed. Whether it can
        # actually type — /dev/uinput reachable, ydotoold running — is a
        # different question, and answering the easy one made a broken
        # setup look healthy while every paste failed in silence.
        backend = clipboard.paste_available()
        trouble = clipboard.paste_problem()
        wanted = bool(self.settings.get("auto_paste"))

        line = f"Session: {clipboard.session_type()}.  "
        if trouble:
            line += f"Pasting will not work: {trouble}"
            if wanted:
                line = ("⚠  " + line
                        + "\n    Until that is fixed, entries are copied "
                          "and you press Ctrl+V yourself.")
        elif backend:
            line += f"Pasting works, using {backend}."
        else:
            line += "No paste tool installed — copy only."

        self.env_note.set_text(line)
        self.env_note.set_visible(bool(trouble and wanted))
        if trouble and wanted:
            self.env_note.add_css_class("status-warn")
        else:
            self.env_note.remove_css_class("status-warn")

        total = sum(self.db.kind_counts().values())
        self.s_keep_library.set_label(
            f"Keep my library ({total} "
            f"{'entry' if total == 1 else 'entries'})"
        )
        self.backup_note.set_text(
            "A backup of your library is saved to "
            f"{integration.backup_destination()} first."
        )
        self._loading = False

    def _on_terminal_mode(self) -> None:
        if self._loading:
            return
        mode = "run" if self.s_term.get_active() else "insert"
        self.settings["terminal_action"] = mode
        self._save_settings()
        self._note(
            "Terminal commands run as soon as you press Enter on "
            "tuckbox ?key." if mode == "run" else
            "Terminal commands are put on your next prompt, and wait."
        )

    def _save_settings(self) -> bool:
        """Write the settings file, and say so if it will not write.

        Every caller used to assume this worked. A full disk or a
        read-only config directory lost the change in silence while the
        status bar underneath said changes save as you make them.
        """
        try:
            config.save_settings(self.settings)
        except OSError as exc:
            self._note(f"⚠  Could not save your settings — {exc}")
            return False
        return True

    def _on_setting_changed(self, *_args) -> None:
        if self._loading:
            return
        self.settings["auto_paste"] = self.s_auto_paste.get_active()
        self.settings["paste_terminal_style"] = self.s_term_paste.get_active()
        self.settings["close_on_select"] = self.s_close.get_active()
        self.settings["queue_advance"] = (
            "shortcut" if self.s_queue_advance.get_selected() == 1
            else "paste")
        self.settings["close_to_tray"] = self.s_close_tray.get_active()
        self.settings["max_results"] = int(self.s_max.get_value())
        self.settings["paste_delay_ms"] = int(self.s_delay.get_value())
        self._save_settings()
        self._note("Preferences saved.")

    def _on_dates_toggled(self, *_args) -> None:
        if self._loading:
            return
        self.settings["show_dates"] = self.s_dates.get_active()
        self._save_settings()
        self._note("Preferences saved.")

    def _on_autostart_toggled(self, *_args) -> None:
        if self._loading:
            return
        wanted = self.s_autostart.get_active()
        notes = (integration.enable_autostart() if wanted
                 else integration.disable_autostart())
        self._refresh_settings()
        self._note(("Autostart on. " if wanted else "Autostart off. ") + notes[0])

    def _on_tray_toggled(self, *_args) -> None:
        if self._loading:
            return
        self.settings["show_tray"] = self.s_tray.get_active()
        self._save_settings()
        app = self.get_application()
        if hasattr(app, "apply_tray_setting"):
            app.apply_tray_setting()
        self._refresh_settings()
        self._note("Tray setting saved.")

    def _build_shortcut_row(self, page, action, title, remove_tip) -> None:
        """One key field, Apply and Remove, for one action.

        Both rows are the same thing pointed at a different command, so
        they share this rather than existing twice with a letter
        changed, which is how the two drift apart.
        """
        saved = (self.settings.get(
            shortcuts.action_setting(action)) or "").strip()

        display = Gtk.Button(label=shortcuts.pretty(saved))
        display.add_css_class("shortcut-display")
        display.connect("clicked",
                        lambda *_: self._capture_shortcut(action))

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.append(display)

        apply_btn = Gtk.Button(label="Apply")
        apply_btn.add_css_class("suggested-action")
        apply_btn.connect("clicked", lambda *_: self._apply_shortcut(action))
        row.append(apply_btn)

        clear_btn = Gtk.Button(label="Remove")
        clear_btn.add_css_class("destructive-action")
        clear_btn.set_tooltip_text(remove_tip)
        clear_btn.connect("clicked", lambda *_: self._clear_shortcut(action))
        row.append(clear_btn)

        page.append(self._field(title, row))

        live = Gtk.Label(xalign=0.0)
        live.add_css_class("field-hint")
        live.set_wrap(True)
        live.set_selectable(True)
        live.set_margin_start(12)
        live.set_margin_bottom(6)
        page.append(live)

        self._shortcut_rows[action] = {
            "display": display, "live": live, "pending": saved,
        }

    def _capture_shortcut(self, action: str = "pick") -> None:
        """Grab the next key combination the user presses."""
        if self._capturing_shortcut:
            return
        row = self._shortcut_rows[action]
        display = row["display"]
        self._capturing_shortcut = True
        display.set_label("Press a combination…")
        display.add_css_class("capturing")

        controller = Gtk.EventControllerKey()
        controller.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)

        def finish(_ctrl, keyval, _code, state):
            modifier_only = keyval in (
                Gdk.KEY_Control_L, Gdk.KEY_Control_R, Gdk.KEY_Alt_L,
                Gdk.KEY_Alt_R, Gdk.KEY_Shift_L, Gdk.KEY_Shift_R,
                Gdk.KEY_Super_L, Gdk.KEY_Super_R, Gdk.KEY_Meta_L,
                Gdk.KEY_Meta_R, Gdk.KEY_ISO_Level3_Shift,
            )
            if modifier_only:
                return True

            self._capturing_shortcut = False
            display.remove_css_class("capturing")
            self.remove_controller(controller)

            if keyval == Gdk.KEY_Escape:
                display.set_label(shortcuts.pretty(row["pending"]))
                self._note("Shortcut unchanged.")
                return True

            mask = state & Gtk.accelerator_get_default_mod_mask()
            accel = Gtk.accelerator_name(keyval, mask)
            if not accel or shortcuts.parse_accel(accel) is None:
                self._note("⚠  That key can't be used on its own — hold "
                           "Ctrl, Alt or Super with it.")
                display.set_label(shortcuts.pretty(row["pending"]))
                return True

            other = "manage" if action == "pick" else "pick"
            taken = (self.settings.get(
                shortcuts.action_setting(other)) or "").strip()
            if taken and taken == accel:
                self._note(f"⚠  {shortcuts.pretty(accel)} is already used "
                           f"for the other Tuckbox window — pick another.")
                display.set_label(shortcuts.pretty(row["pending"]))
                return True

            row["pending"] = accel
            display.set_label(shortcuts.pretty(accel))
            self._note(f"{shortcuts.pretty(accel)} chosen — press Apply "
                       f"to bind it.")
            return True

        controller.connect("key-pressed", finish)
        self.add_controller(controller)

    def _apply_shortcut(self, action: str = "pick") -> None:
        row = self._shortcut_rows[action]
        accel = row["pending"]
        what = shortcuts.ACTIONS[action]["label"]
        if not accel:
            self._note("⚠  Click the key field and press the combination "
                       "you want first.")
            return

        other = "manage" if action == "pick" else "pick"
        if (self.settings.get(shortcuts.action_setting(other)) or "") == accel:
            self._note(f"⚠  {shortcuts.pretty(accel)} is already used for "
                       f"the other Tuckbox window — pick another.")
            return

        self.settings[shortcuts.action_setting(action)] = accel
        if not self._save_settings():
            return

        ok, message = shortcuts.apply(accel, action=action)
        app = self.get_application()
        if hasattr(app, "rebind_shortcut"):
            app.rebind_shortcut()

        self.shortcut_note.set_text(message)
        self.shortcut_note.set_visible(bool(message))
        self._show_live_shortcut(action)
        self._note(
            f"✓  {shortcuts.pretty(accel)} now opens the {what}." if ok
            else "⚠  Saved, but binding it needs a manual step — see the "
                 "note under the shortcuts."
        )

    def _clear_shortcut(self, action: str = "pick") -> None:
        """Unbind one of the keys entirely."""
        row = self._shortcut_rows[action]
        what = shortcuts.ACTIONS[action]["label"]
        had = (shortcuts.current_binding(action)
               or self.settings.get(shortcuts.action_setting(action), ""))

        shortcuts.unbind(action)
        self.settings[shortcuts.action_setting(action)] = ""
        if not self._save_settings():
            return
        row["pending"] = ""
        row["display"].set_label(shortcuts.pretty(""))

        app = self.get_application()
        if hasattr(app, "rebind_shortcut"):
            app.rebind_shortcut()

        self._show_live_shortcut(action)
        if had:
            self._note(f"✓  Removed {shortcuts.pretty(had)}. The {what} "
                       f"still opens from the tray or the menu.")
        else:
            self._note(f"There was no {what} shortcut to remove.")

    def _show_live_shortcut(self, action: str | None = None) -> None:
        """Say what is bound right now, asking the desktop rather than us.

        The settings file and the desktop's keybinding can disagree — an
        uninstall clears one and leaves the other, and a shortcut added
        by hand in GNOME's settings was never in ours — and then the key
        opens the window while Preferences claims nothing is set.
        """
        actions = [action] if action else list(self._shortcut_rows)
        for name in actions:
            row = self._shortcut_rows.get(name)
            if row is None:
                continue
            what = shortcuts.ACTIONS[name]["label"]
            live = shortcuts.current_binding(name)
            saved = (self.settings.get(
                shortcuts.action_setting(name)) or "").strip()
            label = row["live"]
            # The button already shows the key, so speak only when the
            # desktop and the saved setting disagree.
            label.set_visible(bool(saved) and live != saved)

            if live and saved and live != saved:
                label.set_text(
                    f"⚠  Your desktop has {shortcuts.pretty(live)} bound "
                    f"for the {what}, but Tuckbox has "
                    f"{shortcuts.pretty(saved)} saved. Press Apply to make "
                    f"them agree, or Remove to clear it."
                )
                label.add_css_class("status-warn")
            elif live:
                label.set_text(f"In use right now: {shortcuts.pretty(live)}")
                label.remove_css_class("status-warn")
            elif saved:
                label.set_text(f"{shortcuts.pretty(saved)} is saved, but your "
                               "desktop has not bound it.")
                label.remove_css_class("status-warn")
            else:
                label.set_text(f"No key opens the {what} at the moment.")
                label.remove_css_class("status-warn")

    def _on_uninstall(self) -> None:
        keep = self.s_keep_library.get_active()
        if not self._uninstall_armed:
            self._uninstall_armed = True
            self.uninstall_btn.set_label("Click again to confirm")
            targets = integration.removable_paths(keep_library=keep)
            self.uninstall_note.set_text(
                f"Will remove {len(targets)} item(s)"
                + (". Your library will be kept." if keep
                   else ", your library included — backed up first.")
            )
            return

        self._uninstall_armed = False
        self.uninstall_btn.set_sensitive(False)
        self.uninstall_btn.set_label("Removing…")
        self.uninstall_note.set_text("Removing Tuckbox. Progress is shown in "
                                     "the uninstall window.")
        self._note("Removing Tuckbox…", "info")

        def failed(exc) -> None:
            self.uninstall_btn.set_sensitive(True)
            self.uninstall_btn.set_label("Uninstall")
            self.uninstall_note.set_text(f"Could not finish: {exc}")
            self._note(f"⚠  Uninstall failed: {exc}")

        def closed(window) -> None:
            if window.error is not None:
                failed(window.error)
                self.present()
                return
            app = self.get_application()
            if hasattr(app, "quit_everything"):
                app.quit_everything()
            else:
                app.quit()

        def job(progress):
            return integration.uninstall(keep_library=keep,
                                         remove_package=True,
                                         self_running=True,
                                         progress=progress)

        app = self.get_application()
        self._uninstall_window = ui_uninstall.UninstallWindow(
            job, closed, application=app)
        self.set_visible(False)
        self._uninstall_window.start()
