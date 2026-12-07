"""The fog.py commands that open a break or a timer pane, and their two settings.

"Opened" is said only after the pane has claimed its file. The "then" text goes
into the pane file only, never into a command or a launcher.
"""

from __future__ import annotations

import contextlib
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import focus  # noqa: E402
import fogfile  # noqa: E402
import notify  # noqa: E402
import opener  # noqa: E402
import runs  # noqa: E402
import settings  # noqa: E402
import stoptime  # noqa: E402

MIN_MINUTES, MAX_MINUTES = 1, 240
NO_NOTIFICATION = "No notification can be sent here. Watch the pane."
GAME_LINES = {
    "dot": "A dot moves for 30 seconds. Press any key there to start.",
    "maze": "A small maze. It ends at the exit, or after 2 minutes.",
    "cards": "Three cards. Pick one there.",
}
NAMES = {"focus": "a focus run", "check": "a check timer"}
LAUNCHER_ENDS = {"Darwin": ".command", "Windows": ".cmd"}  # else ".sh"


class Refused(Exception):
    """Bad input. The message is shown as it is."""


class _Gone(Exception):
    """The pane file was removed before the pane could be opened."""


class _Busy(Exception):
    def __init__(self, running: runs.Pane):
        super().__init__(running.id)
        self.running = running


def _back_to() -> str:
    """The words of the project's newest next step, else ""."""
    fog = focus.load_fog()
    found = focus.newest_step(fog.default_project())
    return fog.plain(found.text[len(fog.NEXT_STEP):]) if found else ""


def start_pane(kind: str, **fields) -> tuple[runs.Pane, opener.Way, bool]:
    """(pane, way, ready). Raises _Busy for a timer while one is open, and _Gone
    when another command removed the new file."""
    back_to = _back_to()
    fogfile.LOCK_WAIT_S = 5.0  # after _back_to, which sets a hook's short wait
    if kind in runs.TIMED:
        pane, running = runs.start_timer(
            kind, fields["minutes"], fields.get("then", ""),
            fields.get("sound", False), fields.get("replace", False))
        if pane is None:
            raise _Busy(running)
    else:
        pane = runs.create(kind, still=fields.get("still", False))
    pane.back_to = back_to
    if not runs.update(pane):  # a "--replace" may have removed it by now
        raise _Gone
    way = opener.open_pane(pane.id, keep_focus=kind in runs.TIMED)
    # Nothing was started: no wait, but the file is still marked "abandoned".
    wait = 0 if way == opener.NONE else runs.READY_WAIT_S
    return pane, way, runs.wait_ready(pane.id, wait)


def _not_opened(pane: runs.Pane, first: str) -> tuple[dict, list]:
    """The file and its launcher stay for a while, so the command still works."""
    system = platform.system()
    folder = runs.pane_path(pane.id).parent.absolute()
    argv = opener.pane_argv(sys.executable, folder, pane.id)
    windows = system == "Windows"
    path = folder / f"pane-{pane.id}{LAUNCHER_ENDS.get(system, '.sh')}"
    link = None
    if path.is_file():
        with contextlib.suppress(OSError):  # no link to a file that would clear
            if system == "Darwin":
                opener.write_launcher(folder, pane.id, argv, system, tidy=False)
            link = opener.launcher_link(path)
    result = {"started": False, "mode": pane.kind, "reason": "not_opened",
              "command": opener.manual_command(argv, windows), "launcher": link}
    lines = [first, "To start it, run this in a terminal:",
             *("  " + line for line in opener.manual_lines(argv, windows))]
    return result, lines + ([f"Or open: {link}"] if link else [])


def _replaced(mode: str, line: str) -> tuple[dict, list]:
    return {"started": False, "mode": mode, "reason": "replaced"}, [line]


def _minutes(count: int) -> str:
    return f"{count} minute{'' if count == 1 else 's'}"


def _game(kind: str, still: bool) -> tuple[dict, list]:
    still = still or not settings.load()["motion"]
    try:
        pane, way, ready = start_pane(kind, still=still)
    except _Gone:
        return _replaced(kind, "Nothing opened.")
    if not ready:
        return _not_opened(pane, "Nothing opened.")
    return ({"started": True, "mode": kind, "opened": way.shows},
            [f"Opened in a {way.shows}.", GAME_LINES[kind]])


def command_wakeup(args):
    """(JSON, lines) for `fog.py wakeup`."""
    fogfile.LOCK_WAIT_S = 5.0
    # A game that is named leaves the turn as it is.
    return _game(args.game or runs.next_game(), args.still)


def command_cards(args):
    """(JSON, lines) for `fog.py cards`."""
    return _game("cards", args.still)


def command_focus(args):
    """(JSON, lines) for `fog.py focus`."""
    fog = focus.load_fog()
    if args.check:
        if args.minutes is not None or args.replace or args.then is not None:
            args.usage_error("--check takes no other option")
        mode, minutes, then, sound = "check", stoptime.CHECK_MINUTES, "", False
    else:
        mode, minutes, then = "focus", args.minutes, fog.plain(args.then or "")
        if minutes is None or not MIN_MINUTES <= minutes <= MAX_MINUTES:
            raise Refused(f"Not started: pick from {MIN_MINUTES} to "
                          f"{MAX_MINUTES} minutes.")
        if not then:
            raise Refused("Not started: say what to open next.")
        sound = settings.load()["focus_sound"]
    try:
        pane, way, ready = start_pane(mode, minutes=minutes, then=then, sound=sound,
                                      replace=args.replace)
    except _Busy as busy:
        kind = busy.running.kind
        left = runs.minutes_left(busy.running, time.time())
        line = (f"No check timer started: {NAMES[kind]} is running, "
                f"{_minutes(left)} left." if mode == "check" else
                f"{NAMES[kind].capitalize()} is running: {_minutes(left)} left. "
                "Replace it, or keep it?")
        return ({"started": False, "mode": mode, "reason": "running",
                 "running": kind, "minutes_left": left}, [line])
    except _Gone:
        return _replaced(mode, "Not started: another command replaced this timer.")
    if not ready:
        return _not_opened(pane, "Nothing opened. No timer is running.")
    found = runs.load(pane.id)  # the pane set the end time when it claimed it
    ends_at = found.ends_at if found else time.time() + minutes * 60
    can_notify = notify.can_notify()
    result = {"started": True, "mode": mode, "minutes": minutes,
              "ends_at": datetime.fromtimestamp(ends_at, timezone.utc).isoformat(
                  timespec="seconds"),
              "opened": way.shows, "notify": can_notify}
    if mode == "check":
        lines = [f"Check timer: {_minutes(minutes)}. Opened in a {way.shows}."]
    else:
        stop = "" if then.endswith(".") else "."
        lines = [f"Opened in a {way.shows}.",
                 f"Focus run: {_minutes(minutes)}. Then: {then}{stop}"]
    return result, lines + ([] if can_notify else [NO_NOTIFICATION])


def command_focus_sound(args):
    """(JSON, lines) for `fog.py focus-sound`."""
    fogfile.LOCK_WAIT_S = 5.0
    settings.save(focus_sound=args.on)
    if not args.on:
        return {"focus_sound": False}, ["Focus sound is off."]
    can_chime = notify.can_chime()
    lines = ["Focus sound is on: three chimes at time up."]
    return ({"focus_sound": True, "chime": can_chime},
            lines + ([] if can_chime else ["No chime can play here."]))


def command_motion(args):
    """(JSON, lines) for `fog.py motion`."""
    fogfile.LOCK_WAIT_S = 5.0
    settings.save(motion=args.on)
    return {"motion": args.on}, [
        "Motion is on." if args.on else
        "Motion is off: games jump slowly and cards do not flip."]
