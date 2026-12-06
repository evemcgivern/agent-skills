"""Hook that shows the user the box of a board command that Claude ran.

Claude Code folds command output away, so the box would otherwise reach the
user only if Claude repeats it. This hook acts only after a Bash call that is
exactly this skill's own fog.py board command, without --json. It then shows
the command's own output to the user. Claude gets only a fixed note that the
box is on screen, never the board's text.

It reads nothing from disk except to compare the script path, and runs
nothing. It never blocks or changes a tool result, and always exits 0.
"""

from __future__ import annotations

import json
import re
import shlex
import sys
from pathlib import Path

SHOWN_LIMIT = 9000  # Claude Code moves a message over 10,000 characters to a file
# A command with any of these may run more than the board, so it is not shown.
SHELL = re.compile(r"[;&|`$<>()\\\n\r]")
CONTROL = re.compile(r"[\x00-\x09\x0b-\x1f\x7f-\x9f]")  # all but "\n"
PYTHONS = (["python3", "-I"], ["python", "-I"], ["py", "-3", "-I"])
FLAGS = ("--all", "--older", "--ideas")
NOTE = ("brain-fog-horn hook: the box from this board command is already on the "
        "user's screen. Do not repeat, redraw or summarize it. The box is the whole "
        "reply. Add nothing. The one exception is your question.")


def is_board(command: str) -> bool:
    """True only for: PYTHON "<this folder>/fog.py" board [--all] [--older]
    [--ideas] [--about NAME]. Each option at most once. No --json."""
    if SHELL.search(command):
        return False
    try:
        words = shlex.split(command)
    except ValueError:
        return False
    python = next((p for p in PYTHONS if words[:len(p)] == p), None)
    if python is None or len(words) < len(python) + 2:
        return False
    script, sub, *options = words[len(python):]
    own = Path(__file__).resolve().parent / "fog.py"
    try:
        if not Path(script).is_absolute() or Path(script).resolve() != own:
            return False
    except (OSError, ValueError):
        return False
    if sub != "board":
        return False
    seen = set()
    while options:
        option = options.pop(0)
        if option.startswith("--about="):
            name = "--about"
        elif option == "--about" and options:
            name = option
            options.pop(0)
        elif option in FLAGS:
            name = option
        else:
            return False
        if name in seen:
            return False
        seen.add(name)
    return True


def run(raw: bytes) -> None:
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        return
    if data.get("hook_event_name") != "PostToolUse" or data.get("tool_name") != "Bash":
        return
    asked, result = data.get("tool_input"), data.get("tool_response")
    if not isinstance(asked, dict) or not isinstance(result, dict):
        return
    command, box = asked.get("command"), result.get("stdout")
    if not isinstance(command, str) or not isinstance(box, str):
        return
    if result.get("interrupted") or not is_board(command):
        return
    box = CONTROL.sub("", box).strip("\n")
    if not box.strip() or len(box) > SHOWN_LIMIT:
        return  # nothing to show, or Claude Code would move it to a file
    # json.dumps gives plain ASCII, which any Windows pipe can carry.
    print(json.dumps({"systemMessage": "brain-fog-horn board:\n" + box,
                      "hookSpecificOutput": {"hookEventName": "PostToolUse",
                                             "additionalContext": NOTE}}))


if __name__ == "__main__":
    try:
        run(sys.stdin.buffer.read())
    except BaseException:  # a hook error must never reach the user
        pass
    sys.exit(0)
