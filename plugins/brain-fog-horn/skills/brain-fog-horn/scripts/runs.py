"""One small file for each break or timer pane, in the data folder.

fog.py writes the file and waits. The pane claims it when it has started. Both
change the state under one lock, so a pane that is late never starts a timer
that the user was told is not running. A file is removed with its run.
"""

from __future__ import annotations

import ctypes
import dataclasses
import json
import math
import os
import re
import secrets
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import fogfile

KINDS = ("dot", "maze", "cards", "focus", "check")
TIMED = ("focus", "check")
STATES = ("waiting", "abandoned", "running", "timeup")
READY_WAIT_S = 6.0
PENDING_KEEP_S = 600
POLL_S = 0.05
LAUNCHERS = (".command", ".cmd", ".sh")
TURN = "wakeup.json"

_ID = re.compile(r"[0-9a-z]{1,32}")


@dataclass
class Pane:
    id: str
    kind: str
    still: bool = False
    minutes: int = 0
    then: str = ""
    sound: bool = False
    state: str = "waiting"
    created: float = 0.0
    pid: int = 0
    ready_at: float = 0.0
    ends_at: float = 0.0
    more_used: int = 0
    back_to: str = ""  # the project's newest next step when the run started
    timeup_at: float = 0.0
    missed_shown: bool = False


_TYPES = {f.name: type(f.default) for f in dataclasses.fields(Pane)
          if f.default is not dataclasses.MISSING}


def _folder() -> Path:
    return fogfile.data_dir(create=False)


def pane_path(pane_id: str) -> Path:
    return _folder() / f"pane-{pane_id}.json"


@contextmanager
def _lock():
    try:
        with fogfile._locked(fogfile.data_dir() / "panes") as owns:
            yield owns
    except OSError as error:
        raise fogfile.SaveError(f"Not saved ({error}): pane file") from error


def _write(path: Path, data: dict, owns) -> None:
    """A temp file, then os.replace."""
    fogfile._write(path, json.dumps(data).encode("utf-8"), fogfile._read(path), owns)


def _put(pane: Pane, owns) -> None:
    _write(pane_path(pane.id), dataclasses.asdict(pane), owns)


def _fits(value, kind: type) -> bool:
    if kind is float:
        return type(value) in (int, float) and math.isfinite(value)
    return type(value) is kind


def load(pane_id: str) -> Pane | None:
    """The pane in the file, or None for a missing or bad file. Never raises."""
    try:
        if not _ID.fullmatch(pane_id):
            return None
        data = json.loads(pane_path(pane_id).read_text(encoding="utf-8"))
        pane = Pane(**data)  # raises on a missing or unknown field
        if (pane.id != pane_id or pane.kind not in KINDS or pane.state not in STATES
                or not all(_fits(getattr(pane, k), t) for k, t in _TYPES.items())):
            return None
        return pane
    except Exception:  # a bad file must not stop a command or a pane
        return None


def save(pane: Pane) -> None:
    with _lock() as owns:
        _put(pane, owns)


def update(pane: Pane) -> bool:
    """Save over a file that is still there. A pane that was replaced must not
    bring its file back."""
    if load(pane.id) is None:
        return False
    with _lock() as owns:
        if load(pane.id) is None:
            return False
        _put(pane, owns)
        return True


def _ids() -> list:
    try:
        return sorted(path.name[len("pane-"):-len(".json")]
                      for path in _folder().glob("pane-*.json"))
    except OSError:
        return []


def _panes() -> list:
    return [pane for pane in map(load, _ids()) if pane]


def _unlink(pane_id: str) -> None:
    for end in (".json", *LAUNCHERS):
        try:
            (_folder() / f"pane-{pane_id}{end}").unlink()
        except FileNotFoundError:
            pass


def remove(pane_id: str) -> None:
    """Remove the pane file and any launcher file for it."""
    if _ID.fullmatch(pane_id) and _folder().is_dir():
        with _lock():
            _unlink(pane_id)


def _new(owns, kind: str, now: float | None, **fields) -> Pane:
    if kind not in KINDS:
        raise ValueError(f"unknown pane kind: {kind}")
    pane_id = secrets.token_hex(4)
    while pane_path(pane_id).exists():
        pane_id = secrets.token_hex(4)
    pane = Pane(id=pane_id, kind=kind,
                created=time.time() if now is None else now, **fields)
    _put(pane, owns)
    return pane


def create(kind: str, *, still: bool = False, minutes: int = 0, then: str = "",
           sound: bool = False, now: float | None = None) -> Pane:
    with _lock() as owns:
        return _new(owns, kind, now, still=still, minutes=minutes, then=then,
                    sound=sound)


def claim(pane_id: str, pid: int, now: float) -> str:
    """Pane side: "running" (it is yours), "abandoned" (fog.py gave up; start
    nothing) or "gone" (removed, or another process has it)."""
    if load(pane_id) is None:
        return "gone"
    with _lock() as owns:
        pane = load(pane_id)
        if pane and pane.state == "abandoned":
            return "abandoned"
        if not pane or pane.state != "waiting":
            return "gone"
        pane.state, pane.pid, pane.ready_at = "running", pid, now
        if pane.kind in TIMED:
            pane.ends_at = now + pane.minutes * 60
        _put(pane, owns)
        return "running"


def revive(pane_id: str, pid: int, now: float) -> str:
    """Pane side, on "g" in an abandoned timer pane: "running", "busy" (another
    timer is open or being opened) or "gone"."""
    with _lock() as owns:
        pane = load(pane_id)
        if not pane or pane.state != "abandoned":
            return "gone"
        if running_timer(now) or any(
                p.kind in TIMED and p.state == "waiting"
                and now - p.created < READY_WAIT_S for p in _panes()):
            return "busy"
        pane.state, pane.pid, pane.ready_at = "running", pid, now
        pane.ends_at = now + pane.minutes * 60
        _put(pane, owns)
        return "running"


def wait_ready(pane_id: str, wait: float = READY_WAIT_S) -> bool:
    """fog.py side: wait for the pane to claim its file. On time-out the file
    is marked "abandoned", under the same lock as the claim."""
    deadline = time.monotonic() + wait
    while True:
        pane = load(pane_id)
        if pane and pane.state in ("running", "timeup"):
            return True
        if time.monotonic() >= deadline:
            break
        time.sleep(POLL_S)
    if load(pane_id) is None:
        return False
    with _lock() as owns:
        pane = load(pane_id)
        if pane and pane.state == "waiting":
            pane.state = "abandoned"
            _put(pane, owns)
        return bool(pane) and pane.state in ("running", "timeup")


def pid_alive(pid: int) -> bool:
    # 0 and below mean a process group to os.kill. A larger number than a pid
    # can be makes ctypes and os.kill raise.
    if not 0 < pid < 2 ** 31:
        return False
    if sys.platform == "win32":  # os.kill would end the process there
        kernel = ctypes.windll.kernel32
        handle = kernel.OpenProcess(0x1000, False, pid)  # query limited information
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            found = kernel.GetExitCodeProcess(handle, ctypes.byref(code))
            return bool(found) and code.value == 259  # still active
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _live(pane: Pane) -> bool:
    return pane.state in ("running", "timeup") and pid_alive(pane.pid)


def running_timer(now: float | None = None) -> Pane | None:
    """The focus or check pane that is open and counting, or at time up."""
    return next((p for p in _panes() if p.kind in TIMED and _live(p)), None)


def minutes_left(pane: Pane, now: float) -> int:
    """Rounded up, at least 1. A timer that has not started has all its minutes."""
    if not pane.ends_at:
        return max(1, pane.minutes)
    return max(1, math.ceil((pane.ends_at - now) / 60))


def start_timer(kind: str, minutes: int, then: str, sound: bool, replace: bool,
                now: float | None = None) -> tuple[Pane | None, Pane | None]:
    """(new, None), or (None, running) when a timer is open or being opened and
    `replace` is false."""
    if kind not in TIMED:
        raise ValueError(f"not a timer: {kind}")
    now = time.time() if now is None else now
    with _lock() as owns:
        timers = [p for p in _panes() if p.kind in TIMED]
        busy = [p for p in timers if _live(p)] or [
            p for p in timers
            if p.state == "waiting" and now - p.created < READY_WAIT_S]
        if busy and not replace:
            return None, busy[0]
        if replace:
            for old in timers:
                _unlink(old.id)
        return _new(owns, kind, now, minutes=minutes, then=then, sound=sound), None


def _leftover(pane_id: str, now: float) -> bool:
    pane = load(pane_id)
    if pane:
        if pane.state in ("running", "timeup"):
            return not pid_alive(pane.pid)
        return now - pane.created > PENDING_KEEP_S
    # Not a pane. It may hold typed text, so it does not stay.
    path = _folder() / f"pane-{pane_id}.json"
    try:
        if now - path.stat().st_mtime <= PENDING_KEEP_S:
            return False
        with open(path, "rb"):  # a folder, or a file that is held, stays
            return True
    except OSError:
        return False


def sweep(now: float | None = None) -> int:
    """Remove the files of panes that died or never started. Returns how many."""
    now = time.time() if now is None else now
    if not any(_leftover(pane_id, now) for pane_id in _ids()):
        return 0  # no lock and no new folder when there is nothing to do
    with _lock():
        gone = [i for i in _ids() if _ID.fullmatch(i) and _leftover(i, now)]
        for pane_id in gone:
            _unlink(pane_id)
        return len(gone)


def take_missed_time_up(now: float | None = None) -> Pane | None:
    """A time up that was not answered in its pane, returned only once."""

    def missed() -> Pane | None:
        return next((p for p in _panes() if p.kind in TIMED and p.state == "timeup"
                     and not p.missed_shown and _live(p)), None)

    if not missed():
        return None
    with _lock() as owns:
        pane = missed()
        if pane:
            pane.missed_shown = True
            _put(pane, owns)
        return pane


def next_game() -> str:
    """"dot" or "maze", by turns."""
    with _lock() as owns:
        path = _folder() / TURN
        try:
            found = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError, RecursionError):
            found = {}
        if isinstance(found, dict) and set(found) - {"next"}:
            return "dot"  # another program's file: left as it is
        game = "maze" if isinstance(found, dict) and found.get("next") == "maze" else "dot"
        _write(path, {"next": "dot" if game == "maze" else "maze"}, owns)
        return game
