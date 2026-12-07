"""What the cleanup walk goes through: the open board lines, the open ideas and
next steps, and what is switched on. This only lists. It never writes."""

from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import fog  # noqa: E402
import sessions  # noqa: E402
import settings  # noqa: E402

FILE_LIMIT = 1024 * 1024  # a bigger config file is not read
Refused = fog.Refused  # fog.py runs as __main__, so its own class is another one
HOOKS = SCRIPTS.parent.parent.parent / "hooks" / "hooks.json"  # in the plugin only
EVERY_SESSION = 'see "Optional: have it in every session"'
CODEX_SECTIONS = ('see "Optional: permission prompts in Codex" and '
                  '"Optional: top 3 and check-ins in Codex"')


def board() -> list[dict]:
    """Open board lines, oldest first. A line with no date comes last."""
    found = [(fog.started(item), item) for item in fog.read("board").items()
             if item.section in (fog.YOU, fog.OTHERS) and not item.ticked]
    found.sort(key=lambda pair: (pair[0] is None, pair[0] or 0))
    return [{"id": item.id, "topic": fog.about(item), "text": item.text,
             "waiting": "" if since is None else fog.wait_text(since)}
            for since, item in found]


def ideas() -> list:
    """Open ideas and next steps, oldest first, however old. No date comes last."""
    found = [item for item in fog.read("idea").items() if fog.is_open(item)]
    found.sort(key=lambda item: (not item.fields.get("added"),
                                 item.fields.get("added", "")))
    return found


def content(path: Path) -> bytes | None:
    """The bytes of a regular file of at most FILE_LIMIT, else None. Raises
    OSError if it cannot be opened or read."""
    # O_NONBLOCK: opening a named pipe must not wait for a writer.
    handle = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0)
                     | getattr(os, "O_BINARY", 0))
    try:
        if not stat.S_ISREG(os.fstat(handle).st_mode):
            return None
        with open(handle, "rb", closefd=False) as file:
            data = file.read(FILE_LIMIT + 1)
    finally:
        os.close(handle)
    return None if len(data) > FILE_LIMIT else data


def holds(paths, *marks: str) -> str:
    """"on" if one of the files holds one of the marks, "unknown" if one that may
    hold it cannot be read (see `content`), else "off". A missing file holds nothing."""
    result = "off"
    for path in paths:
        try:
            data = content(path)
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError:
            result = "unknown"
            continue
        if data is None:
            result = "unknown"
        elif any(mark.encode() in data for mark in marks):
            return "on"
    return result


def plugin_hooks() -> str:
    try:
        HOOKS.stat()
    except (FileNotFoundError, NotADirectoryError):
        return "off"
    except OSError:
        return "unknown"
    return "on"


def switched_on() -> list[dict]:
    chosen = settings.load()
    minutes = chosen["checkin_minutes"]
    homes = sessions.log_roots()  # the log folders sit in each tool's home
    claude, codex = homes["claude"].parent, homes["codex"].parent

    def on(key: str) -> str:
        return "on" if chosen[key] else "off"

    rows = (
        ("top3", on("top3"), 'say "stop showing my top 3"' if chosen["top3"]
         else 'say "turn on my top 3"'),
        ("checkin_minutes", f"every {minutes} minutes" if minutes else "off",
         'say "stop check-ins"' if minutes else 'say "check in every 45 minutes"'),
        ("focus_sound", on("focus_sound"), 'say "focus sound off"'
         if chosen["focus_sound"] else 'say "focus sound on"'),
        ("motion", on("motion"), 'say "motion off"' if chosen["motion"]
         else 'say "motion on"'),
        ("plugin_hooks", plugin_hooks(), 'see "Quick install"'),
        ("codex_hooks", holds([codex / "hooks.json"], "focus_hook.py",
                              "permission_hook.py"), CODEX_SECTIONS),
        ("setup_a_claude", holds([claude / "settings.json"],
                                 "brain-fog-horn is installed"), EVERY_SESSION),
        # The README puts this hook in hooks.json for those who already use it.
        ("setup_a_codex", holds([codex / "config.toml", codex / "hooks.json"],
                                "brain-fog-horn is installed"), EVERY_SESSION),
        ("setup_b", holds([claude / "CLAUDE.md", codex / "AGENTS.md",
                           codex / "AGENTS.override.md"], "## brain-fog-horn"),
         EVERY_SESSION),
    )
    return [{"name": name, "value": value, "change": change}
            for name, value, change in rows]


def command_cleanup(args) -> tuple[dict, list[str]]:
    waiting, steps, setup = board(), ideas(), switched_on()
    result = {
        "board": waiting,
        "ideas": [{"id": item.id, "project": fog.about(item), "text": item.text,
                   "next_step": item.text.startswith(fog.NEXT_STEP),
                   "added": item.fields.get("added", "")} for item in steps],
        "switched_on": setup,
    }
    board_rows = [f"{row['topic'] or 'no topic'}: {row['text']}"
                  + (f" ({row['waiting']})" if row["waiting"] else "")
                  for row in waiting]
    idea_rows = [fog.line(item, fog.noted(item, "added")) for item in steps]
    setup_rows = [f"- {row['name']}: {row['value']} ({row['change']})"
                  for row in setup]
    left = len(setup_rows) - fog.LIST_SHOWN
    lines = ["1. Board",
             *(fog.bullets(board_rows, False, "show the whole board")
               or ["Nothing open."]),
             "2. Ideas and next steps",
             *(fog.bullets(idea_rows, False, "show every idea") or ["Nothing open."]),
             "3. What is switched on",
             *setup_rows[:fog.LIST_SHOWN],
             *([f"{left} more left"] if left > 0 else [])]
    return result, lines
