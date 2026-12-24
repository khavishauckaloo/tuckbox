"""Run a Command entry where its output can be seen."""

from __future__ import annotations

import shutil
import subprocess

#: Terminal emulators, and the arguments that go before the program to run.
TERMINALS = (
    ("x-terminal-emulator", ["-e"]), ("ptyxis", ["--"]),
    ("gnome-terminal", ["--"]), ("kgx", ["--"]), ("konsole", ["-e"]),
    ("xfce4-terminal", ["-x"]), ("kitty", []), ("foot", []),
    ("alacritty", ["-e"]), ("xterm", ["-e"]),
)

#: $1 is the entry's text, passed as an argument so nothing needs quoting.
HOLD = 'sh -c "$1"; printf "\\n[exit %s] Press Enter to close " "$?"; read -r _'


def terminal_argv(command: str, which=shutil.which) -> list[str] | None:
    """How to open a terminal running `command`, or None if there is none."""
    for name, flags in TERMINALS:
        path = which(name)
        if path:
            return [path, *flags, "sh", "-c", HOLD, "tuckbox", command]
    return None


def run(command: str) -> bool:
    """Start the command. True if it is in a terminal the user can see."""
    argv = terminal_argv(command)
    if argv:
        subprocess.Popen(argv, start_new_session=True)
        return True
    subprocess.Popen(command, shell=True, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)
    return False
