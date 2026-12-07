"""A notification, a short chime and the pane's window brought forward, on the
systems that have a way.

The scripts here are fixed. The text of a notification is never part of one: it
goes as its own argv item or in an environment variable. The terminal bell is
not used, because a visual bell flashes the screen.
"""

from __future__ import annotations

import ntpath
import os
import platform
import posixpath
import shutil
import subprocess
import unicodedata
from typing import Callable, Mapping

TITLE = "brain-fog-horn"
TEXT_MAX = 200
TIMEOUT_S = 10
CHIMES = 3  # at one time up

POWERSHELL = "powershell.exe"
POWERSHELL_OPTIONS = ["-NoProfile", "-NonInteractive", "-Command"]
WSL_POWERSHELL = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
TOAST = r"""[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
$t = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$x = $t.GetElementsByTagName('text')
$x.Item(0).AppendChild($t.CreateTextNode('brain-fog-horn')) > $null
$x.Item(1).AppendChild($t.CreateTextNode($env:BFH_NOTE)) > $null
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe').Show([Windows.UI.Notifications.ToastNotification]::new($t))"""

MAC_SOUND = "/System/Library/Sounds/Glass.aiff"
WINDOWS_CHIME = r"(New-Object Media.SoundPlayer 'C:\Windows\Media\chimes.wav').PlaySync()"
LINUX_SOUND = "/usr/share/sounds/freedesktop/stereo/complete.oga"


def clean_text(text: str) -> str:
    """Control characters to spaces, collapsed, cut to TEXT_MAX."""
    # Cs: a lone surrogate cannot be passed to a program.
    plain = "".join(" " if unicodedata.category(c) in ("Cc", "Cs") else c for c in text)
    return " ".join(plain.split())[:TEXT_MAX]


def is_wsl() -> bool:
    return bool(os.environ.get("WSL_DISTRO_NAME")) or "microsoft" in platform.release().lower()


def _powershell(wsl: bool, has: Callable, exists: Callable,
                env: Mapping[str, str]) -> list | None:
    """The start of a PowerShell command, with PowerShell by its full path.

    Never by name alone: Windows looks in the current folder first, so a copy
    put in a project folder would run.
    """
    if wsl:
        path = has(POWERSHELL)
        if not path or not posixpath.isabs(path):
            path = WSL_POWERSHELL  # Windows programs may be off the PATH
            if not exists(path):
                return None
    else:
        root = env.get("SystemRoot", "")
        if not ntpath.isabs(root):
            return None
        path = ntpath.join(root, "System32", "WindowsPowerShell", "v1.0", POWERSHELL)
        if not exists(path):
            return None
    return [path, *POWERSHELL_OPTIONS]


def notify_argv(text: str, system: str, wsl: bool, has: Callable[[str], str | None],
                env: Mapping[str, str]) -> tuple[list[str], dict] | None:
    """(argv, extra environment), or None if there is no way to notify."""
    text = clean_text(text)
    if system == "Windows" or wsl:
        start = _powershell(wsl, has, os.path.exists, env)
        if not start:
            return None
        extra = {"BFH_NOTE": text}
        if wsl:  # WSL passes a variable to Windows only if WSLENV names it
            extra["WSLENV"] = ":".join(filter(None, (env.get("WSLENV"), "BFH_NOTE/u")))
        return [*start, TOAST], extra
    if system == "Darwin":
        if not has("osascript"):
            return None
        return ["osascript", "-e", "on run argv",
                "-e", "display notification (item 2 of argv) with title (item 1 of argv)",
                "-e", "end run", TITLE, text], {}
    if not env.get("DBUS_SESSION_BUS_ADDRESS"):
        return None
    if has("notify-send"):
        return ["notify-send", f"--app-name={TITLE}", "--", TITLE, text], {}
    if has("gdbus"):
        quoted = "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"
        return ["gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications",
                "--object-path", "/org/freedesktop/Notifications",
                "--method", "org.freedesktop.Notifications.Notify",
                TITLE, "0", "", TITLE, quoted, "[]", "{}", "10000"], {}
    return None


def chime_argv(system: str, wsl: bool, has: Callable[[str], str | None],
               exists: Callable[[str], bool]) -> list[str] | None:
    if system == "Windows" or wsl:
        start = _powershell(wsl, has, exists, os.environ)
        return [*start, WINDOWS_CHIME] if start else None
    if system == "Darwin":
        return ["afplay", MAC_SOUND] if has("afplay") else None
    if has("canberra-gtk-play"):
        return ["canberra-gtk-play", "--id=complete"]
    if has("paplay") and exists(LINUX_SOUND):
        return ["paplay", LINUX_SOUND]
    return None


def _notification(text: str) -> tuple[list[str], dict] | None:
    return notify_argv(text, platform.system(), is_wsl(), shutil.which, os.environ)


def _chime() -> list[str] | None:
    return chime_argv(platform.system(), is_wsl(), shutil.which, os.path.exists)


def _run(argv: list[str], extra: dict) -> bool:
    return subprocess.run(argv, env=dict(os.environ, **extra), stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          timeout=TIMEOUT_S).returncode == 0


def can_notify() -> bool:
    return _notification("") is not None


def notify(text: str) -> bool:
    """True if the system took the notification. Never raises."""
    try:
        found = _notification(text)
        return bool(found) and _run(*found)
    except Exception:  # a missed notification must not stop a timer
        return False


def can_chime() -> bool:
    return _chime() is not None


def chime() -> bool:
    """Three short plays. Stops at the first that fails."""
    try:
        argv = _chime()
        return bool(argv) and all(_run(argv, {}) for _ in range(CHIMES))
    except Exception:
        return False


def front_way(env: Mapping[str, str], system: str,
              has: Callable[[str], str | None]) -> tuple[str, list] | None:
    """(what to write to the terminal, commands to run) to bring this pane's
    window forward, or None where it is left alone. None of these asks for a
    permission or changes a setting."""
    if system == "Windows":
        return None
    if env.get("TMUX"):  # inside tmux: only the pane within tmux can be picked
        pane = env.get("TMUX_PANE")
        if not pane or not has("tmux"):
            return None
        return "", [["tmux", verb, "-t", pane]
                    for verb in ("select-window", "select-pane")]
    if env.get("SSH_CONNECTION") or env.get("SSH_TTY"):
        return None
    kitty, window = env.get("KITTY_LISTEN_ON"), env.get("KITTY_WINDOW_ID")
    if kitty and window and has("kitty"):
        return "", [["kitty", "@", "--to", kitty, "focus-window",
                     "--match", f"id:{window}"]]
    if (wezterm := env.get("WEZTERM_PANE")) and has("wezterm"):
        return "", [["wezterm", "cli", "activate-pane", "--pane-id", wezterm]]
    if system == "Darwin":
        if env.get("TERM_PROGRAM") == "iTerm.app":
            return "\x1b]1337;StealFocus\x07", []
        if env.get("TERM_PROGRAM") == "Apple_Terminal" and has("open"):
            # The window first within Terminal, then Terminal before other apps.
            return "\x1b[1t\x1b[5t", [["open", "-a", "Terminal"]]
    return None


def front(write: Callable[[str], object]) -> bool:
    """True if it tried to bring the window forward, even if that then failed:
    the window may have moved. Never raises."""
    way = None
    try:
        way = front_way(os.environ, platform.system(), shutil.which)
        if way is None:
            return False
        sequence, commands = way
        if sequence:
            write(sequence)
        for argv in commands:
            _run(argv, {})
    except Exception:  # a window left behind must not stop a timer
        pass
    return way is not None


if __name__ == "__main__":  # to try it: the window should come forward
    import sys
    import time

    print("Switch to another app now. Trying in 5 seconds.", flush=True)
    time.sleep(5)
    print(front(lambda text: print(text, end="", flush=True))
          and "Asked for this window to come forward."
          or "No way to bring this window forward here.")
    sys.exit(0)
