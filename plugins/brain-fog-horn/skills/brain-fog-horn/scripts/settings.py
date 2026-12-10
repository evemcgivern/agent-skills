"""The small settings file and the small state file in the data folder.

settings.json holds what the user chose: top 3 on or off, the check-in
minutes (0 is off), the focus sound, motion in the games and what is top of mind. focus.json holds
only what is needed to not repeat a box or to take its reply: the top 3 for
today, a box waiting for an answer, the time of the last check-in, the sessions
that were already looked at, a break offer, the session and time of the last
check-in box closed with a word such as "skip", a cat counter and the last tip.
It never holds the word of an energy answer. After "medium" it holds a yes or no
mark (offer_cards) that cards were offered, so the mark shows that answer.

Both are read safely: a missing, bad or odd file gives the defaults, never an
error. The functions that write raise fogfile.SaveError.
"""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Callable, TypeVar

import fogfile

SETTINGS = "settings.json"
STATE = "focus.json"
MIN_MINUTES, MAX_MINUTES = 5, 600
DEFAULTS = {"top3": True, "checkin_minutes": 0, "focus_sound": False,
            "motion": True}
MIND_KEYS = {"top_of_mind", "top_of_mind_day"}  # kept only when set
MIND_MAX, MIND_CHARS = 3, 40
STATE_KEYS = {"top3", "suggest", "checkin", "cats", "tips", "seen"}
FILE_LIMIT = 65536
KEYS_MAX = 3
SEEN_KEEP_S = 3 * 86400
SEEN_MAX = 40
SUGGEST_MAX = 10  # one slot for each session that was shown a suggestion
SLOT_MODES = ("saved", "change")  # a saved box was shown, or a change suggestion
SUGGEST_S = 3600  # an answer to a suggestion counts for this long
CATS_MAX = 10 ** 9
TIPS_MAX = 99  # a small whole number: the tip shown last

# A hook that ran out of time sets this. Its worker then writes nothing more.
CANCEL = threading.Event()

T = TypeVar("T")


def _folder() -> Path:
    return fogfile.data_dir(create=False)


def _object(path: Path) -> dict:
    """The JSON object in the file, else {}. Never raises."""
    try:
        with open(path, "rb") as handle:
            data = handle.read(FILE_LIMIT + 1)
        if len(data) > FILE_LIMIT:
            return {}
        found = json.loads(data.decode("utf-8-sig"))
    except Exception:  # a bad file must not stop a hook or a command
        return {}
    return found if isinstance(found, dict) else {}


def minutes_ok(value) -> bool:
    return type(value) is int and MIN_MINUTES <= value <= MAX_MINUTES


def clean_settings(found: dict) -> dict:
    result = dict(DEFAULTS)
    for key in ("top3", "focus_sound", "motion"):
        if isinstance(found.get(key), bool):
            result[key] = found[key]
    if minutes_ok(found.get("checkin_minutes")):
        result["checkin_minutes"] = found["checkin_minutes"]
    mind = found.get("top_of_mind")
    if isinstance(mind, list):
        things = [t for t in mind if _text(t) and len(t) <= MIND_CHARS][:MIND_MAX]
        if things:
            result["top_of_mind"] = things
            result["top_of_mind_day"] = _text(found.get("top_of_mind_day"))
    return result


def load() -> dict:
    try:
        return clean_settings(_object(_folder() / SETTINGS))
    except Exception:
        return dict(DEFAULTS)


def save(**changes) -> dict:
    """Write the settings, with the old ones that are still valid."""
    try:
        path = _folder() / SETTINGS
        fogfile.data_dir()
        with fogfile._locked(path) as owns:
            before = fogfile._read(path)
            fogfile.keep_foreign(path, before, lambda found: set(found) <= set(DEFAULTS) | MIND_KEYS)
            new = clean_settings(dict(clean_settings(_object(path)), **changes))
            fogfile._write(path, (json.dumps(new, indent=2) + "\n").encode("utf-8"),
                           before, owns)
    except OSError as error:
        raise fogfile.SaveError(f"Not saved ({error}): settings") from error
    return new


def _text(value) -> str:
    return value if isinstance(value, str) and 0 < len(value) <= 200 else ""


def _time(value) -> float:
    return float(value) if type(value) in (int, float) and value >= 0 else 0.0


def newest_slots(slots: dict) -> dict:
    ranked = sorted(slots.items(), key=lambda kv: kv[1]["at"], reverse=True)
    return dict(ranked[:SUGGEST_MAX])


def stopped() -> None:
    """Raise if the hook ran out of time: the worker must not write now."""
    if CANCEL.is_set():
        raise fogfile.SaveError("Not saved: the hook ran out of time.")


def clean_state(found: dict) -> dict:
    """Only the parts of the state file that are as written. No part is needed."""
    state: dict = {}

    def keys(value) -> list:
        return ([k for k in value if _text(k)][:KEYS_MAX]
                if isinstance(value, list) else [])

    top = found.get("top3")
    if isinstance(top, dict) and _text(top.get("day")):
        state["top3"] = {"day": top["day"], "keys": keys(top.get("keys"))}
    ask = found.get("suggest")
    if isinstance(ask, dict):
        slots = {sid: dict({"at": _time(slot.get("at")), "keys": keys(slot.get("keys"))},
                           **({"mode": slot["mode"]}
                              if slot.get("mode") in SLOT_MODES else {}))
                 for sid, slot in ask.items()
                 if _text(sid) and isinstance(slot, dict) and keys(slot.get("keys"))}
        if slots:
            state["suggest"] = newest_slots(slots)
    check = found.get("checkin")
    if isinstance(check, dict):
        state["checkin"] = {"last": _time(check.get("last")),
                            "sid": _text(check.get("sid")),
                            "at": _time(check.get("at"))}
        if _text(check.get("offer")):  # a break was offered to this session
            state["checkin"]["offer"] = check["offer"]
            state["checkin"]["offer_at"] = _time(check.get("offer_at"))
            if type(check.get("offer_cards")) is bool:
                state["checkin"]["offer_cards"] = check["offer_cards"]
        if _text(check.get("closed")):  # this session closed its box
            state["checkin"]["closed"] = check["closed"]
            state["checkin"]["closed_at"] = _time(check.get("closed_at"))
    cats = found.get("cats")
    if type(cats) is int and 0 <= cats <= CATS_MAX:
        state["cats"] = cats
    tips = found.get("tips")
    if type(tips) is int and 0 <= tips <= TIPS_MAX:
        state["tips"] = tips
    seen = found.get("seen")
    if isinstance(seen, dict):
        state["seen"] = {k: _time(v) for k, v in seen.items() if _text(k)}
    return state


def read_state() -> dict:
    try:
        return clean_state(_object(_folder() / STATE))
    except Exception:
        return {}


def set_aside_damaged(path: Path, before: bytes | None) -> bytes | None:
    """Rename a state file that starts like ours but is not JSON (cut off),
    so that a new one can start. Nothing is deleted or written over. In the
    folder of Claude Code or Codex the file may be theirs, so it stays.
    Returns what is now in the file."""
    if before is None or not before.removeprefix(b"\xef\xbb\xbf").lstrip().startswith(b"{"):
        return before  # never an object: not a cut-off file of ours
    try:
        json.loads(before.decode("utf-8-sig"))
        return before
    except ValueError:
        pass
    except RecursionError:
        return before
    for name in (".claude", ".codex"):
        try:
            if os.path.samefile(path.parent, Path.home() / name):
                return before
        except OSError:
            pass  # no such folder
    aside, number = path.with_name(path.name + ".damaged"), 1
    while os.path.lexists(aside):
        number += 1
        aside = path.with_name(f"{path.name}.damaged.{number}")
    os.rename(path, aside)
    return None


def update_state(change: Callable[[dict], T], wait: float = 0.5) -> T:
    """Lock, read, apply `change` to the state, and write it if it changed.
    Raises fogfile.SaveError if the file cannot be locked or written."""
    stopped()
    saved = fogfile.LOCK_WAIT_S
    fogfile.LOCK_WAIT_S = wait
    try:
        path = fogfile.data_dir() / STATE
        with fogfile._locked(path) as owns:
            before = set_aside_damaged(path, fogfile._read(path))
            fogfile.keep_foreign(path, before, lambda found: set(found) <= STATE_KEYS)
            state = clean_state(_object(path))
            result = change(state)
            now = time.time()
            if "suggest" in state:
                state["suggest"] = newest_slots({
                    sid: slot for sid, slot in state["suggest"].items()
                    if now - slot["at"] <= SUGGEST_S})
                if not state["suggest"]:
                    del state["suggest"]
            if "seen" in state:
                newest = sorted(state["seen"].items(), key=lambda kv: kv[1],
                                reverse=True)[:SEEN_MAX]
                state["seen"] = {k: v for k, v in newest if now - v <= SEEN_KEEP_S}
            data = json.dumps(state, sort_keys=True).encode("utf-8")
            if data != before:
                stopped()
                fogfile._write(path, data, before, owns)
        return result
    except OSError as error:
        raise fogfile.SaveError(f"Not saved ({error}): {STATE}") from error
    finally:
        fogfile.LOCK_WAIT_S = saved
