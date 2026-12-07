"""Hook that shows a permission prompt on the board, and clears it again.

It only observes. It prints no decision and exits 0, so it never allows, denies
or blocks anything. From the request it stores only the session id, tool name and
agent id, never the tool's input. The topic is Claude Code's generated session
title, else the project folder's name. It is never message text.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

# With a "tool" field, this text is how the hook knows its own lines.
TEXT = ("needs your OK. Only noted, nothing approved or blocked. "
        "Answer in that session.")
ASKS = "PermissionRequest"
TOOL_DONE = ("PostToolUse", "PostToolUseFailure")  # clear that tool's line only
MOVED_ON = ("UserPromptSubmit", "Stop", "Interrupt", "SessionEnd")  # clear all
LOCK_WAIT_S = 1.0  # the tool is waiting for this hook
# These ask the user a real question. The board shows it from the session log.
OWN_QUESTION = ("AskUserQuestion", "ExitPlanMode")


def digest(line: str) -> str:
    return hashlib.sha256(line.encode("utf-8", "surrogatepass")).hexdigest()[:12]


def untouched(doc, at: int) -> bool:
    """True if the line is exactly what the hook wrote, with no note under it."""
    item = doc.lines[at]
    check = item.fields.get("check")
    if not check or item.raw is None:
        return False
    line = item.raw.removesuffix("\r")
    if digest(line.replace(f" · check: {check}", "", 1)) != check:
        return False
    for under in doc.lines[at + 1:]:
        if not isinstance(under, str):
            return True  # the next item
        if under.strip():
            return under.startswith("## ")
    return True


def topic_of(data: dict) -> str:
    """Claude Code's generated session title, else the project folder's name."""
    import fog
    import sessions

    log = data.get("transcript_path")
    if isinstance(log, str) and log:
        # Only the Claude reader: a Codex topic is the user's first message.
        info = sessions.read_claude(Path(log))
        # Without a title, the reader gives the folder's name.
        if info and info.readable and info.topic != sessions.folder_label(info.cwd):
            # "**" would end the topic early in the board file.
            topic = " ".join(info.topic.replace("*", " ").split())
            if topic:
                return topic[:sessions.TOPIC_CHARS]
    cwd = data.get("cwd")
    topic = fog.default_project(Path(cwd)) if isinstance(cwd, str) and cwd else ""
    return topic or "a session"


def run(raw: bytes) -> None:
    data = json.loads(raw.decode("utf-8"))
    event, session = data["hook_event_name"], data["session_id"]
    if event != ASKS and event not in TOOL_DONE + MOVED_ON:
        return
    if not isinstance(session, str):
        return
    if event == ASKS and data.get("tool_name") in OWN_QUESTION:
        return
    # "python3 -I" leaves the script folder off the import path.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import fogfile

    def field(value) -> str:
        return fogfile._one_line(value) if isinstance(value, str) else ""

    session = field(session)
    if not session:
        return
    tool = field(data.get("tool_name")) or "unknown"
    agent = field(data.get("agent_id"))
    fogfile.LOCK_WAIT_S = LOCK_WAIT_S
    # Only a request may create the data folder.
    board = fogfile.data_dir(create=event == ASKS) / "board.md"

    def mine(doc):
        """This session's lines that the user has not touched."""
        found = []
        for at, item in enumerate(doc.lines):
            if (isinstance(item, fogfile.Item) and item.section == "Waiting on you"
                    and item.text == TEXT and "tool" in item.fields
                    and item.fields.get("session") == session and untouched(doc, at)):
                found.append(item)
        return found

    def same_call(item) -> bool:
        return (item.fields["tool"], item.fields.get("agent", "")) == (tool, agent)

    if event == ASKS:
        fields = {"topic": topic_of(data),
                  "since": datetime.now().strftime("%Y-%m-%d %H:%M"),
                  "session": session, "tool": tool}
        if agent:
            fields["agent"] = agent
        new = fogfile.Item("board", TEXT, "Waiting on you", fields, "", None)

        def add(doc):
            if not any(map(same_call, mine(doc))):
                doc.add(new)  # gives the line its id
                new.fields["check"] = digest(fogfile._render_item(new))

        fogfile.locked_update(board, add, "board")
        return

    def over(doc):
        return [item for item in mine(doc) if event in MOVED_ON or same_call(item)]

    # Most events have nothing to clear. Do not lock or create a file then.
    try:
        found = over(fogfile.parse(board.read_bytes().decode("utf-8-sig"), "board"))
    except (FileNotFoundError, NotADirectoryError):
        return
    if not found:
        return

    def clear(doc):
        # Only untouched lines of the hook are deleted. Any other line stays.
        gone = over(doc)
        doc.lines = [line for line in doc.lines if not any(line is g for g in gone)]

    fogfile.locked_update(board, clear, "board")


if __name__ == "__main__":
    try:
        run(sys.stdin.buffer.read())
    except BaseException:  # a hook error must never reach the user's prompt
        pass
    sys.exit(0)
