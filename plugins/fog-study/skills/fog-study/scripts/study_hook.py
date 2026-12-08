"""Hook for the four phrases of a study sitting.

On UserPromptSubmit, and only while a sitting is open, a message that is one of
the phrases gets a note that points the agent to the skill. A "skip" that closed
a brain-fog-horn check-in box gets a note to leave the study piece alone.

It runs on every message. It writes no file, never blocks or changes a message,
puts no document text in a note, always exits 0 and writes nothing to stderr.
"""

from __future__ import annotations

import json
import os
import stat
import sys
import time
from pathlib import Path

# "python3 -I" leaves the script folder off the import path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True  # not even a __pycache__ folder
import outline  # noqa: E402
import store  # noqa: E402

PHRASES = {"finished": "finished", "skip": "skip", "where am i": "where",
           "stop studying": "stop"}
CLOSED_S = 10.0
ASKED_MIN_S = 2.0  # a newer box came up on this same message
ANSWER_S = 600.0  # brain-fog-horn takes no answer to an older one
MAX_BYTES = 1 << 20  # far above either file read here
ROUTE_NOTE = (
    "fog-study hook: a study sitting is open. If the user means the study piece, "
    "first load the fog-study:fog-study skill with the Skill tool, then run "
    "`{command}` as the skill says. Otherwise ignore this note.")
BOX_NOTE = (
    'fog-study hook: this "skip" closed a brain-fog-horn check-in box. Do not '
    "skip the study piece and do not run fog-study. Add nothing.")


def words(prompt: str) -> str:
    text = " ".join(prompt.lower().replace("’", "'").split())
    return text.rstrip(".?! ")


def _ago(when: object, now: float, least: float, most: float) -> bool:
    """True if `when` is a time from `least` to `most` seconds before now."""
    # Compared and not subtracted: a huge number cannot be subtracted from.
    return type(when) in (int, float) and now - most <= when <= now - least


def box_just_closed(state: dict, sid: str, now: float) -> bool:
    """True if this session's check-in box is waiting for this message, or
    brain-fog-horn has just closed it with this message."""
    check = state.get("checkin")
    if not sid or not isinstance(check, dict):
        return False
    if check.get("sid") == sid and _ago(check.get("at"), now, ASKED_MIN_S,
                                        ANSWER_S):
        return True
    return (check.get("closed") == sid
            and _ago(check.get("closed_at"), now, 0.0, CLOSED_S))


def _small_file(path: Path) -> bool:
    """True for a regular file of a sensible size. Looking does not wait, but
    opening a pipe would."""
    found = os.stat(path)
    return stat.S_ISREG(found.st_mode) and found.st_size <= MAX_BYTES


def _sitting_open(folder: Path, now: float) -> bool:
    try:
        path = folder / store.SITTING
        if not _small_file(path):
            return False
        when = store.read(path)["last_active"]
        return type(when) in (int, float) and 0 <= now - when <= outline.IDLE_S
    except Exception:
        return False


def _focus(folder: Path) -> dict:
    """brain-fog-horn's state, or {} if it is not there or not as expected."""
    try:
        path = folder / "focus.json"
        found = json.loads(path.read_bytes()) if _small_file(path) else None
    except Exception:
        return {}
    ok = isinstance(found, dict) and isinstance(found.get("checkin"), dict)
    return found if ok else {}


def route(prompt: str, sid: str, now: float) -> str | None:
    command = PHRASES.get(words(prompt))
    if command is None:
        return None
    folder = store.data_dir(create=False)
    if not _sitting_open(folder, now):
        return None
    if command == "skip":
        state = _focus(folder)
        # Timed after the read: brain-fog-horn may stamp the box meanwhile.
        if box_just_closed(state, sid, time.time()):
            return BOX_NOTE
    return ROUTE_NOTE.format(command=command)


def main() -> int:
    try:
        data = json.loads(sys.stdin.buffer.read())
        sid = data.get("session_id")
        note = route(data["prompt"], sid if isinstance(sid, str) else "",
                     time.time())
        if note:
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit",
                "additionalContext": note}}), flush=True)
    except BaseException:  # a hook error must never reach the user
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
