"""Tiny steps: what is good enough, and one step toward it.

They have their own file, so no focus run or pane can remove them.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# "python3 -I" leaves the script folder off the import path.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fogfile  # noqa: E402

TINY = "tiny.json"
KEYS = ("good_enough", "step")
NONE_OPEN = "No tiny steps are open."


def _path() -> Path:
    return fogfile.data_dir(create=False) / TINY


def read() -> dict | None:
    """The open tiny steps, or None for a missing or bad file. Never raises."""
    try:
        found = json.loads(_path().read_text(encoding="utf-8-sig"))
        if set(found) == set(KEYS) and all(
                isinstance(found[key], str) and found[key] for key in KEYS):
            return {key: found[key] for key in KEYS}
    except Exception:  # a bad file must not stop a command or a hook
        pass
    return None


def exists() -> bool:
    return read() is not None


def _lines(steps: dict) -> list:
    return [f"Good enough: {steps['good_enough']}", f"Step: {steps['step']}"]


def _change(args, good_enough: str | None, step: str | None):
    """Start, next or end, under the lock."""
    fogfile.data_dir()
    path = _path()
    with fogfile._locked(path) as owns:
        before = fogfile._read(path)
        fogfile.keep_foreign(path, before, lambda found: set(found) <= set(KEYS))
        found = read()
        if args.end:
            path.unlink(missing_ok=True)
            return {"open": False}, ["Tiny steps ended."]
        if args.next:
            if not found:
                raise fogfile.SaveError(
                    f"Not saved: no tiny steps are open: {step}")
            good_enough = found["good_enough"]
        elif found and not args.replace:
            return ({"open": True, "started": False, **found},
                    [f"Tiny steps are open for: {found['good_enough']}. "
                     "Replace them, or keep them?"])
        new = {"good_enough": good_enough, "step": step}
        fogfile._write(path, json.dumps(new).encode("utf-8"), before, owns)
        return {"open": True, **new}, _lines(new)


def command_tiny(args) -> tuple[dict, list[str]]:
    """(JSON, lines) for `fog.py tiny`."""
    import fog

    starts = args.good_enough is not None
    if args.replace and not starts:
        args.usage_error("--replace needs --good-enough")
    if args.step is not None and not (starts or args.next):
        args.usage_error("a step needs --good-enough or --next")
    if not (starts or args.next or args.end):
        found = read()
        return ({"open": True, **found}, _lines(found)) if found else (
            {"open": False}, [NONE_OPEN])
    good_enough = fog.clean(args.good_enough, "good enough line") if starts else None
    step = None if args.end else fog.clean(args.step or "", "step")
    if args.end and not _path().exists():
        return {"open": False}, [NONE_OPEN]
    fogfile.LOCK_WAIT_S = 5.0
    try:
        return _change(args, good_enough, step)
    except (OSError, fogfile.SaveError) as error:
        if str(error).startswith("Not saved: "):
            raise
        typed = " / ".join(filter(None, (good_enough, step))) or "tiny steps"
        raise fogfile.SaveError(f"Not saved ({error}): {typed}") from error
