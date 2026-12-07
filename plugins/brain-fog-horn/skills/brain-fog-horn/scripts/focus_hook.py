"""Hook for the top 3, the pull back to number 1 and the check-in.

On SessionStart it shows the top 3 (or suggests one). On UserPromptSubmit it
answers a box that was just shown, says once per session if number 1 is
elsewhere, and asks for a check-in when one is due. The box goes to the user
only. The agent gets fixed words and a board number, never log or board text.

It never blocks or changes a message, keeps to a few seconds and always exits 0.
It writes only focus.json and numbers.json in the data folder, and
"missed_shown" in a pane file once it has said that a time up was missed. It
never writes settings.json. It writes nothing to stderr.
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import threading
from pathlib import Path

WAIT_S = 4.5  # the hook limit in hooks.json is 8 seconds
GRACE_S = 1.0  # a worker that is cut off may finish a write that began


# "python3 -I" leaves the script folder off the import path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings  # noqa: E402


def within(seconds: float, work, grace: float = GRACE_S):
    """work()'s result, or None if it fails or takes longer than `seconds`.
    A worker that is cut off is told to stop. It writes nothing more, and a
    write that has begun gets `grace` seconds to end, so no lock or temporary
    file is left behind."""
    done: dict = {}

    def go():
        try:
            done["value"] = work()
        except BaseException:
            pass

    worker = threading.Thread(target=go, daemon=True)
    worker.start()
    worker.join(seconds)
    if worker.is_alive():
        settings.CANCEL.set()
        worker.join(grace)
    return done.get("value")


def run(raw: bytes) -> None:
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        return
    import focus

    event = data.get("hook_event_name")
    work = {"SessionStart": focus.on_start,
            "UserPromptSubmit": focus.on_prompt}.get(event)
    out = within(WAIT_S, lambda: work(data)) if work else None
    if out:
        # json.dumps gives plain ASCII, which any Windows pipe can carry.
        print(json.dumps(out))


if __name__ == "__main__":
    try:
        with contextlib.redirect_stderr(io.StringIO()):  # the user sees boxes only
            run(sys.stdin.buffer.read())
    except BaseException:  # a hook error must never reach the user
        pass
    sys.exit(0)
