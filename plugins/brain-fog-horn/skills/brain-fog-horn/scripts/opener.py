"""Open the pane program in a split pane or a new window, where there is a way.

The data folder's path is not trusted. It goes as its own argv item. Where a
program reads its arguments again (tmux, Windows Terminal, cmd) it is escaped
or that way is not used. No terminal setting is changed. Opening says nothing
about whether the pane is ready: see runs.wait_ready.
"""

from __future__ import annotations

import ntpath
import os
import platform
import posixpath
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import notify
import runs


@dataclass(frozen=True)
class Way:
    name: str
    shows: str  # "split pane", "new window", "new tab" or ""


NONE = Way("none", "")
OPEN_WAIT_S = 2
CREATE_NEW_CONSOLE = 0x10  # subprocess has the name only on Windows
# For Windows Terminal and cmd, started from WSL: they need a Windows path, and
# a bare name could be found in the current folder.
WSL_EXE = r"C:\Windows\System32\wsl.exe"
CMD_UNSAFE = frozenset('&|<>^()%!"')

# The AppleScript is fixed. The command arrives as an argument.
SPLIT = "split vertically with default profile command (item 1 of argv)"
ITERM = ("on run argv", 'tell application "iTerm"',
         "tell current session of current window", SPLIT, "end tell",
         "end tell", "end run")
ITERM_KEEP_FOCUS = ("on run argv", 'tell application "iTerm"',
                    "set earlier to current session of current window",
                    "tell earlier", SPLIT, "end tell", "tell earlier to select",
                    "end tell", "end run")


def pane_argv(python: str, data_dir: Path, pane_id: str) -> list[str]:
    return [python, "-I", str(SCRIPTS / "pane.py"), "--dir", str(data_dir),
            "--run", pane_id]


def manual_command(argv: list[str], windows: bool) -> str:
    """The pane command as one line to run by hand."""
    if not windows:
        return shlex.join(argv)
    return " ".join('"' + item.replace('"', '""') + '"' for item in argv)


def write_launcher(data_dir: Path, pane_id: str, argv: list[str], system: str) -> Path:
    """A small file that runs the pane command, and nothing else."""
    encoding = "utf-8"
    if system == "Windows":
        end = ".cmd"
        # A batch file reads %name% as a variable, also inside quotes.
        lines = ["@echo off", manual_command(argv, windows=True).replace("%", "%%")]
        newline = "\r\n"
        if sys.platform == "win32":
            encoding = "oem"  # what cmd reads
    else:
        end, newline = ".sh", "\n"
        # exec: the shell is replaced, so Terminal adds no "Saving session...".
        lines = ["#!/bin/sh", "exec " + manual_command(argv, windows=False)]
        if system == "Darwin":
            end = ".command"
            lines.insert(1, r"printf '\033[8;14;48t'")  # a small window
    data_dir.mkdir(parents=True, exist_ok=True)
    path = data_dir / f"pane-{pane_id}{end}"
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o700)
    with os.fdopen(handle, "w", encoding=encoding, errors="surrogateescape",
                   newline="") as file:
        file.write(newline.join(lines) + newline)
    if os.name == "posix":
        os.chmod(path, 0o700)
    return path


def launcher_link(path: Path) -> str:
    return path.as_uri()


def choose(env: Mapping[str, str], system: str, wsl: bool,
           has: Callable[[str], str | None], keep_focus: bool, argv: list[str],
           launcher: Path) -> tuple[Way, list[str] | None]:
    """(way, command to start). Starts nothing.

    The command is None for "none", and for "console", where `argv` itself is
    started in a new console.
    """

    def program(name: str) -> str | None:
        """The name to start the program by, or None if it is not there."""
        path = has(name)
        if not path:
            return None
        # Windows looks in the current folder first, so a copy put in a project
        # folder would run. Only a full path is taken.
        if system == "Windows":
            return path if ntpath.isabs(path) else None
        if wsl and name.endswith(".exe"):
            return path if posixpath.isabs(path) else None
        return name

    def in_wsl() -> list[str]:
        distro = env.get("WSL_DISTRO_NAME")
        # --exec, not --: "--" hands the line to a Linux shell, which would run
        # a $(...) in a folder name.
        return [WSL_EXE, *(["-d", distro] if distro else []), "--exec", *argv]

    if env.get("TMUX") and (tmux := program("tmux")):
        # tmux reads a final ";" as the end of its command.
        items = [i[:-1] + "\\;" if i.endswith(";") else i for i in argv]
        return Way("tmux", "split pane"), [
            tmux, "split-window", "-h", "-l", "48",
            *(["-d"] if keep_focus else []), "--", *items]

    if env.get("SSH_CONNECTION") or env.get("SSH_TTY"):
        return NONE, None  # a window would open on the far computer

    if system == "Darwin":
        if env.get("TERM_PROGRAM") == "iTerm.app" and program("osascript"):
            script = ITERM_KEEP_FOCUS if keep_focus else ITERM
            return Way("iterm", "split pane"), [
                "osascript", *(part for line in script for part in ("-e", line)),
                manual_command(argv, windows=False)]
        if program("open"):
            return Way("terminal", "new window"), [
                "open", *(["-g"] if keep_focus else []), "-a", "Terminal",
                str(launcher)]

    if env.get("WT_SESSION") and (system == "Windows" or wsl) and (wt := program("wt.exe")):
        # Windows Terminal reads ";" as the end of its command, also in quotes.
        items = [i.replace(";", "\\;") for i in (in_wsl() if wsl else argv)]
        return Way("wt", "split pane"), [
            wt, "-w", "0", "split-pane", "-V", "-s", "0.35", *items,
            *([";", "move-focus", "previous"] if keep_focus else [])]

    if system == "Windows":
        return Way("console", "new window"), None
    if wsl and (cmd := program("cmd.exe")):
        inner = in_wsl()
        # cmd reads its whole line again, so a path it could run is not given to it.
        if not any(c in CMD_UNSAFE or c < " " for item in inner for c in item):
            return Way("console", "new window"), [cmd, "/c", "start", "", *inner]

    if env.get("WEZTERM_PANE") and (wezterm := program("wezterm")):
        return Way("wezterm", "split pane"), [
            wezterm, "cli", "split-pane", "--right", "--percent", "35", "--", *argv]
    if env.get("KITTY_LISTEN_ON") and (kitty := program("kitty")):
        return Way("kitty", "split pane"), [
            kitty, "@", "--to", env["KITTY_LISTEN_ON"], "launch", "--location=vsplit",
            *(["--keep-focus"] if keep_focus else []), *argv]

    if not (env.get("DISPLAY") or env.get("WAYLAND_DISPLAY")):
        return NONE, None
    desktop = env.get("XDG_CURRENT_DESKTOP", "").upper().split(":")
    if "GNOME" in desktop and program("gnome-terminal"):
        return Way("gnome", "new window"), [
            "gnome-terminal", "--window", "--geometry=48x14", "--", *argv]
    if "KDE" in desktop and program("konsole"):
        return Way("konsole", "new tab"), ["konsole", "--new-tab", "-e", *argv]
    if program("x-terminal-emulator"):
        return Way("xterm", "new window"), ["x-terminal-emulator", "-e", *argv]
    if program("xterm"):
        return Way("xterm", "new window"), ["xterm", "-geometry", "48x14", "-e", *argv]
    return NONE, None


def open_pane(pane_id: str, keep_focus: bool) -> Way:
    """Write the launcher and start a pane. Way("none", "") if nothing started."""
    system = platform.system()
    # A new terminal starts in another folder, so the path must be a full one.
    data_dir = runs.pane_path(pane_id).parent.absolute()
    argv = pane_argv(sys.executable, data_dir, pane_id)
    try:
        launcher = write_launcher(data_dir, pane_id, argv, system)
        way, command = choose(os.environ, system, notify.is_wsl(), shutil.which,
                              keep_focus, argv, launcher)
        if way == NONE:
            return NONE
        if command is None:
            # No redirected streams: the pane draws and reads in the new console.
            command, options = argv, {"creationflags": CREATE_NEW_CONSOLE}
        else:
            options = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
                       "stderr": subprocess.DEVNULL,
                       "start_new_session": system != "Windows"}
        process = subprocess.Popen(command, **options)
    except (OSError, ValueError):
        return NONE
    try:
        failed = process.wait(timeout=OPEN_WAIT_S) != 0
    except subprocess.TimeoutExpired:
        failed = False  # still running: it is left alone
    return NONE if failed else way
