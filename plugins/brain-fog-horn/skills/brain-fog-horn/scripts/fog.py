"""Command line for the ideas and board files.

Exit codes: 0 success, 1 not saved or bad input, 2 bad usage.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import sys
import threading
import time
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path

# "python3 -I" leaves the script folder off the import path.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fogfile  # noqa: E402
import live  # noqa: E402
import sessions  # noqa: E402

if __name__ == "__main__":  # focus.py imports "fog": give it this module, one Refused
    sys.modules["fog"] = sys.modules[__name__]

YOU = "Waiting on you"
OTHERS = "Waiting on someone else"
FILES = {"idea": "ideas.md", "board": "board.md"}
# Commands that write. A failure repeats what the user typed.
TOOLS = {"claude": "Claude Code", "codex": "Codex"}
RESUME = {"claude": "claude --resume", "codex": "codex resume"}
# A session id and a folder come from log files: anyone's text. The id starts
# with a letter or digit, so it never reads as an option.
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")
# fish and PowerShell do not read these as sh does inside shlex.quote's quotes.
OTHER_SHELL_MARKS = "'\\\u2018\u2019\u201a\u201b"
# Characters that show as nothing, and that their Unicode category does not give away.
_BLANKS = re.compile("[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164"
                     "\ufe00-\ufe0f\uffa0\U000e0100-\U000e01ef]")
ASKED_SHOWN = 5
ROW_LINES = 2  # a row in a board box is cut to this many lines
DAY_S = 86400
OLDER_S = 3 * DAY_S  # a question left this long is only counted
FORGET_S = 14 * DAY_S
HIDDEN = "hidden.json"  # session id -> last activity when the user closed it
SAVING = ("idea", "close", "wait-you", "wait-other", "clear-session", "board-done",
          "not-today", "top3", "top-of-mind", "checkin", "focus", "focus-sound", "motion", "wakeup",
          "cards", "tiny")
DOUBLE = ("NEEDS YOU", "TOP 3", "CHECK-IN")  # boxes with double-line rules
NUMBERS = "numbers.json"  # shown number -> a hash of what it stood for
NOT_TODAY = "not_today.json"  # hash of an item -> the day it was put off
NUMBER = re.compile(r"[0-9]{1,3}")  # an item id is four characters
NUMBER_MAX = 999  # the most that NUMBER accepts: no more numbers are given
CHOICES_MAX = 4  # the last one is always "Something else"
CHOICE_TOPIC_CHARS = 60
# Fixed words: a choice reaches the agent, so no text from a log or file is in it.
NEEDS_OK = "needs your OK"
ASKED = "asked you a question"
REQUEST = "needs you to do something"
# What the user can say in place of a command line. SKILL.md maps each one.
SAY_ALL = 'say "show the whole board"'
SAY_OLDER = 'say "show the older questions"'
SAY_OPEN = 'say "what\'s still open?"'
SAY_SESSIONS = 'say "list the last two weeks of sessions"'
SAY_IDEAS = 'say "show my ideas"'
IDEAS_SHOWN = 3
LIST_SHOWN = 5  # bullets in a plain list. The board is a box and is not cut.
LOGS_WAIT_S = 4.0  # a board without session lines beats a board that never shows
BOX_WIDTH = 52  # box text wraps at BOX_WIDTH - 4 columns
RULE_WIDTH = 20  # columns of a rule line; short, so a phone does not wrap it
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
ZWJ = "\u200d"
# Terminal colour and title codes, removed before the other control characters.
_ESCAPES = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?")


class Refused(Exception):
    """Bad input. The message is shown as it is."""


class Choose(Refused):
    """Not an error: the words fit more than one session, and the user picks. The
    message goes to stdout and the exit code is 0, so Claude Code shows no red
    failure."""


def clean(value: str, what: str) -> str:
    value = fogfile._one_line(value)
    if not value:
        raise Refused(f"Not saved: the {what} is empty.")
    return value


def default_project(folder: Path | None = None) -> str:
    """The main repository's folder name, also from inside a worktree. Else the
    folder's name, or "" if there is no folder. Default: the current folder."""
    try:
        here = folder or Path.cwd()
        top = next((p for p in (here, *here.parents) if (p / ".git").exists()), here)
    except OSError:
        return ""
    try:
        # In a worktree, ".git" is a file that points to a private git folder.
        # Its "commondir" file points to the main repository's ".git".
        pointer = (top / ".git").read_text(encoding="utf-8").strip()
        if pointer.startswith("gitdir: "):
            private = top / pointer[len("gitdir: "):]
            shared = (private / "commondir").read_text(encoding="utf-8").strip()
            common = (private / shared).resolve()
            if common.name == ".git":
                return sessions.safe_topic(common.parent.name)
    except (OSError, UnicodeError):
        pass
    return sessions.folder_label(str(top))


def update(kind: str, change, text: str = ""):
    try:
        folder = fogfile.data_dir()
    except OSError as error:
        raise fogfile.SaveError(f"Not saved ({error}): {text}") from error
    return fogfile.locked_update(folder / FILES[kind], change, kind)


def read(kind: str) -> fogfile.Doc:
    try:
        text = (fogfile.data_dir(create=False) / FILES[kind]).read_bytes().decode(
            "utf-8-sig")
    except FileNotFoundError:
        text = ""
    except (OSError, UnicodeError) as error:
        raise Refused(f"Could not read {FILES[kind]} ({error}).") from error
    return fogfile.parse(text, kind)


def as_json(item: fogfile.Item | None) -> dict | None:
    if item is None:
        return None
    about, when = ("project", "added") if item.kind == "idea" else ("topic", "since")
    found = {"id": item.id, "text": item.text,
             about: sessions.project_label(item.fields.get(about, ""))}
    if item.fields.get("who"):
        found["who"] = item.fields["who"]
    found[when] = item.fields.get(when, "")
    found["section"] = item.section
    if waiting(item):
        found["waiting"] = waiting(item)
    return found


def waiting(item: fogfile.Item) -> str:
    """How long a permission line has waited, worked out now. "" for other lines
    and when the time is unknown."""
    if "tool" not in item.fields:  # only the permission hook writes it
        return ""
    try:
        since = datetime.strptime(item.fields.get("since", ""), "%Y-%m-%d %H:%M")
    except ValueError:
        return ""
    return wait_text(since.timestamp())


def wait_text(since: float) -> str:
    """ "waiting 12 min", or "" for a time in the future."""
    minutes = int((time.time() - since) // 60)
    if minutes < 0:
        return ""
    if minutes < 60:
        return f"waiting {minutes} min"
    count, unit = ((minutes // 1440, "day") if minutes >= 1440
                   else (minutes // 60, "hour"))
    return f"waiting {count} {unit}{'' if count == 1 else 's'}"


def started(item: fogfile.Item) -> float | None:
    """When a board line began to wait. None if the file does not say."""
    value = item.fields.get("since", "")
    # A permission line shows minutes, so a date alone is not enough for it.
    forms = ("%Y-%m-%d %H:%M",) + (() if "tool" in item.fields else ("%Y-%m-%d",))
    for form in forms:
        try:
            return datetime.strptime(value, form).timestamp()
        except (ValueError, OverflowError, OSError):
            pass
    return None


def line(item: fogfile.Item, *notes: str) -> str:
    """One text line, topic or project first."""
    about = "project" if item.kind == "idea" else "topic"
    start = f"{sessions.project_label(item.fields.get(about, '')) or 'no ' + about}: {item.text}"
    notes = [note for note in notes if note]
    return f"{start} ({', '.join(notes)})" if notes else start


def short(item: fogfile.Item) -> str:
    about = sessions.project_label(
        item.fields.get("project" if item.kind == "idea" else "topic") or "")
    return f"{item.text} ({about})." if about else f"{item.text}."


def noted(item: fogfile.Item, key: str) -> str:
    return f"{key} {item.fields[key]}" if item.fields.get(key) else ""


def about(item: fogfile.Item) -> str:
    """The project or topic as shown: the home folder is "Home"."""
    return sessions.project_label(stored_about(item))


def stored_about(item: fogfile.Item) -> str:
    return item.fields.get("project" if item.kind == "idea" else "topic") or ""


def matching(doc: fogfile.Doc, wanted: str, sections) -> list[fogfile.Item]:
    """The item with this id. Else the lines typed by hand, which have no id,
    whose text (or "topic: text") is exactly `wanted`."""
    items = [item for item in doc.items() if item.section in sections]
    wanted = wanted.strip()
    if not wanted:
        return []
    return ([item for item in items if item.id == wanted][:1]
            or [item for item in items if not item.id and not item.ticked
                and wanted in (item.text, f"{about(item)}: {item.text}",
                               f"{stored_about(item)}: {item.text}")])


def find(doc: fogfile.Doc, wanted: str, sections) -> fogfile.Item:
    found = matching(doc, wanted, sections)
    if not found:
        raise Refused(f"No item with id {wanted!r} is open.")
    if len({(about(item), item.text) for item in found}) > 1:
        raise Refused(f"More than one line says {wanted!r}. Use 'TOPIC: TEXT'.")
    return found[0]


NEXT_STEP = "Next step:"  # an idea that starts so is a next step, not an idea


def is_open(item: fogfile.Item) -> bool:
    return item.section == "Open" and not item.ticked


def is_idea(item: fogfile.Item) -> bool:
    """An open idea that is not a next step. Next steps are saved in the same file,
    but they are not counted or listed as ideas."""
    return is_open(item) and not item.text.startswith(NEXT_STEP)


# Each command returns the JSON object and the text lines.

def cmd_idea(args):
    text = clean(args.text, "idea")
    project = fogfile._one_line(args.project or "") or default_project()
    new = fogfile.Item("idea", text, "Open", {
        "project": project, "added": date.today().isoformat()}, "", None)
    saved = update("idea", lambda doc: doc.add(new), text)
    result = {"saved": as_json(saved)}
    if saved is not new:
        result["already_saved"] = True
    word = "Saved" if saved is new else "Already saved"
    return result, [f"{word}: {short(saved)}"]


def bullets(lines: list, full: bool, say: str, newest_last: bool = False) -> list:
    """Short bullets, LIST_SHOWN at most, then how many are left."""
    left = 0 if full else max(len(lines) - LIST_SHOWN, 0)
    if left:
        lines = lines[left:] if newest_last else lines[:LIST_SHOWN]
    found = [f"- {plain(text)}" for text in lines]
    return found + ([f'{left} more left (say "{say}")'] if left else [])


def cmd_ideas(args):
    items = [item for item in read("idea").items()
             if (args.all or is_open(item))
             and args.project in (None, item.fields.get("project"))]
    for item in items:
        if item.ticked and item.section == "Open":
            item.section = "Done"  # shown as done, the file is not changed
    lines = [line(item,
                  "" if item.section == "Open" else item.section.lower(),
                  noted(item, "added"),
                  f"id {item.id}" if item.id else "")
             for item in items]
    return ({"items": [as_json(i) for i in items]},
            bullets(lines, args.full, "show every idea", newest_last=True)
            or ["No ideas."])


def cmd_close(args):
    section = "Done" if args.done else "Dropped"

    def change(doc):
        return doc.move(find(doc, args.id, ("Open",)), section,
                        **{section.lower(): date.today().isoformat()})

    closed = update("idea", change, f"close {args.id}")
    return {"closed": as_json(closed)}, [f"{section}: {short(closed)}"]


def cmd_old(args):
    best, age = None, 0
    for item in filter(is_open, read("idea").items()):
        try:
            added = date.fromisoformat(item.fields.get("added", "")[:10])
        except ValueError:
            continue
        days = (date.today() - added).days
        if days >= args.min_days and (best is None or days > age):
            best, age = item, days
    if best is None:
        text = "No idea is that old."
    else:
        text = line(best, f"{age} days old", f"id {best.id}" if best.id else "")
    return {"item": as_json(best), "age_days": age}, [text]


def clean_topic(value: str) -> str:
    # "**" would end the topic early in the board file.
    return clean(" ".join(re.sub(r"\*{2,}", " ", value).split()), "topic")


def cmd_wait_you(args):
    topic, text = clean_topic(args.topic), clean(args.text, "item")
    session = fogfile._one_line(args.session or "")
    fields = {"topic": topic, "since": datetime.now().strftime("%Y-%m-%d %H:%M")}
    if session:
        fields["session"] = session

    def change(doc):
        # The exact request again is not added twice. No line is ever rewritten.
        for item in doc.items(YOU):
            # A line with a "tool" field belongs to the permission hook.
            if ("tool" not in item.fields and not item.ticked
                    and (item.fields.get("session", ""), item.fields.get("topic"),
                         item.text) == (session, topic, text)):
                return item
        return doc.add(fogfile.Item("board", text, YOU, dict(fields), "", None))

    saved = update("board", change, text)
    return {"saved": as_json(saved)}, [f"Saved: {short(saved)}"]


def cmd_wait_other(args):
    topic, text = clean_topic(args.topic), clean(args.text, "item")
    new = fogfile.Item("board", text, OTHERS, {
        "topic": topic, "who": clean(args.who, "name"),
        "since": date.today().isoformat()}, "", None)
    saved = update("board", lambda doc: doc.add(new), text)
    return {"saved": as_json(saved)}, [f"Saved: {short(saved)}"]


def cmd_clear_session(args):
    session = fogfile._one_line(args.session)

    # A permission line is only a note. Its own hook removes it.
    def mine(item):
        return bool(session) and (item.fields.get("session") == session
                                  and "tool" not in item.fields)

    count = 0

    def change(doc):
        nonlocal count
        found = [item for item in doc.items(YOU) if mine(item)]
        for item in found:
            doc.move(item, "Done", done=date.today().isoformat())
        count = len(found)
        return found[0] if found else None

    # Do not create or lock a file when there is nothing to clear.
    waiting = any(map(mine, read("board").items(YOU)))
    closed = update("board", change, f"clear session {session}") if waiting else None
    more = f" and {count - 1} more" if count > 1 else ""
    text = f"Done: {short(closed)}{more}" if closed else "Nothing to clear."
    return {"closed": as_json(closed)}, [text]


def hidden() -> dict:
    try:
        found = json.loads((fogfile.data_dir(create=False) / HIDDEN).read_text(
            encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def hide(info: sessions.SessionInfo) -> None:
    """Keep the session off the board until its log shows newer activity."""
    try:
        path = fogfile.data_dir() / HIDDEN
        with fogfile._locked(path) as owns:
            before = fogfile._read(path)
            fogfile.keep_foreign(path, before, lambda found: all(
                type(at) in (int, float) for at in found.values()))
            data = json.dumps(dict(hidden(), **{info.session_id: info.acted_at}))
            fogfile._write(path, data.encode("utf-8"), before, owns)
    except OSError as error:
        raise fogfile.SaveError(f"Not saved ({error}): {info.session_id}") from error


def listed_sessions(doc: fogfile.Doc) -> set:
    """Sessions with their own line in the board file. A permission line is only
    a note, so it does not count."""
    return {item.fields.get("session") for item in doc.items(YOU)
            if not item.ticked and "tool" not in item.fields}


def waiting_sessions(scanned, listed: set, closed: dict) -> list:
    """The sessions that can show as their own row. The board and closing must
    pair copies over this same set."""
    return [info for info in scanned
            if info.state == "waiting-you" and info.session_id not in listed
            and not info.acted_at <= closed.get(info.session_id, float("-inf"))]


def hide_with_copies(info: sessions.SessionInfo, doc: fogfile.Doc) -> None:
    """A closed question must not come back as its copy from the other tool."""
    found = waiting_sessions(recent(FORGET_S / 3600), listed_sessions(doc), hidden())
    twin = pairs(found).get(info.session_id)
    hide(info)
    if twin:
        hide(twin)


def find_session(session_id: str):
    return next((i for i in recent(FORGET_S / 3600)
                 if session_id and i.session_id == session_id), None)


def digest(*parts) -> str:
    return hashlib.sha256(json.dumps(parts).encode("ascii")).hexdigest()[:16]


def line_key(item: fogfile.Item) -> str:
    """A changed line is a different thing: it gets a new number."""
    return "line:" + digest(item.section, item.id, about(item), item.text,
                            item.fields.get("since", ""))


def session_key(info: sessions.SessionInfo) -> str:
    """New activity in a session is a different thing: it gets a new number."""
    return "session:" + digest(info.tool, info.session_id, info.acted_at,
                               info.full or info.needs)


def load_numbers(data: bytes | None) -> dict:
    """{number: (key, last shown)}. ValueError if the file is not as written."""
    if data is None:
        return {}
    found = json.loads(data.decode("utf-8"))
    if not isinstance(found, dict):
        raise ValueError("not an object")
    table = {}
    for number, entry in found.items():
        if not (number.isdigit() and number.isascii()
                and isinstance(entry, list) and len(entry) == 2
                and isinstance(entry[0], str) and isinstance(entry[1], (int, float))):
            raise ValueError("not a number entry")
        if int(number) > NUMBER_MAX:
            continue  # a number from before the limit: dropped, so the file works
        if not NUMBER.fullmatch(number):
            raise ValueError("not a number entry")
        table[int(number)] = (entry[0], entry[1])
    return table


def assign_numbers(keys: list) -> dict | None:
    """{key: number}. A key keeps its number, and a number is not given to another
    key until its own was off every board for FORGET_S. None if that cannot be
    saved: a number that is not on file must not show."""
    if not keys:
        return {}
    try:
        path = fogfile.data_dir() / NUMBERS
        with fogfile._locked(path) as owns:
            before = fogfile._read(path)
            now = time.time()
            table = {number: entry for number, entry in load_numbers(before).items()
                     if now - entry[1] <= FORGET_S}
            found = {key: number for number, (key, _) in table.items()}
            free = 1
            for key in keys:
                if key not in found:
                    while free in table:
                        free += 1
                    if free > NUMBER_MAX:
                        continue  # all numbers are in use: this item shows without one
                    found[key] = free
                table[found[key]] = (key, int(now))
            data = json.dumps({str(n): list(entry) for n, entry in sorted(table.items())})
            fogfile._write(path, data.encode("utf-8"), before, owns)
    except (OSError, ValueError, fogfile.SaveError) as error:
        print(f"No numbers shown ({NUMBERS}: {error}).", file=sys.stderr)
        return None
    return found


def numbered_key(number: str) -> str | None:
    try:
        table = load_numbers(fogfile._read(fogfile.data_dir(create=False) / NUMBERS))
    except (OSError, ValueError):
        return None
    key, seen = table.get(int(number), (None, 0))
    return key if time.time() - seen <= FORGET_S else None


def resolve(wanted: str, doc: fogfile.Doc, nothing: str):
    """(board line, None) or (None, session) for a shown number, an item id, a
    hand-typed line or a session id. (None, None) if nothing has that name.
    A number stands only for exactly what was shown with it, else Refused."""
    if not NUMBER.fullmatch(wanted.strip()):
        found = matching(doc, wanted, (YOU, OTHERS))
        if found:
            return find(doc, wanted, (YOU, OTHERS)), None
        return None, find_session(wanted)
    key = numbered_key(wanted.strip()) or ""
    if key.startswith("line:"):
        for item in doc.items():
            if item.section in (YOU, OTHERS) and not item.ticked and line_key(item) == key:
                return item, None
    elif key.startswith("session:"):
        scanned = recent_within(FORGET_S / 3600)
        for info in waiting_sessions(scanned, listed_sessions(doc), hidden()):
            if session_key(info) == key:
                return None, info
    raise Refused(f"Number {wanted.strip()} is not on the board now, or it changed."
                  f' {nothing} Say "show the board" and pick again.')


def put_off_today() -> set:
    try:
        found = json.loads((fogfile.data_dir(create=False) / NOT_TODAY).read_text(
            encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    today = date.today().isoformat()
    return ({key for key, day in found.items() if day == today}
            if isinstance(found, dict) else set())


def cmd_not_today(args):
    """Hide one item until tomorrow. The board and ideas files do not change."""
    doc = read("board")
    item, info = resolve(args.id, doc, "Nothing was hidden.")
    if item:
        keys, name = [line_key(item)], short(item)
        shown = as_json(item)
    elif info:
        found = waiting_sessions(recent(FORGET_S / 3600), listed_sessions(doc), hidden())
        twin = pairs(found).get(info.session_id)
        keys = [session_key(i) for i in (info, twin) if i]
        name, shown = f"{info.needs or 'finished'} ({info.topic}).", session_row(info)
    else:
        raise Refused(f"No item with id {args.id!r} is open.")
    try:
        path = fogfile.data_dir() / NOT_TODAY
        with fogfile._locked(path) as owns:
            before = fogfile._read(path)
            fogfile.keep_foreign(path, before, lambda found: all(
                key.startswith(("line:", "session:")) and isinstance(day, str)
                for key, day in found.items()))
            today = date.today().isoformat()
            data = json.dumps(dict.fromkeys(put_off_today() | set(keys), today))
            fogfile._write(path, data.encode("utf-8"), before, owns)
    except OSError as error:
        raise fogfile.SaveError(f"Not saved ({error}): {args.id}") from error
    return {"hidden": shown}, [plain(f"Hidden until tomorrow: {name}")]


def cmd_board_done(args):
    doc = read("board")
    item, info = resolve(args.id, doc, "Nothing was closed.")
    if info:
        hide_with_copies(info, doc)
        text = info.needs or "finished"
        return ({"closed": session_row(info)},
                [f"Done: {text} ({info.topic}). Hidden until it has new activity."])

    key = line_key(item) if item and NUMBER.fullmatch(args.id.strip()) else None

    def change(doc):
        if key:  # read again under the lock: close only what the number stood for
            found = next((i for i in doc.items() if i.section in (YOU, OTHERS)
                          and not i.ticked and line_key(i) == key), None)
            if not found:
                raise Refused("That item changed just now. Nothing was closed.")
        else:
            found = find(doc, args.id, (YOU, OTHERS))
        return doc.move(found, "Done", done=date.today().isoformat())

    closed = update("board", change, f"close {args.id}")
    # A permission line is only a note. Closing it must not hide the session.
    if "tool" not in closed.fields:
        try:
            info = find_session(closed.fields.get("session", ""))
            if info:  # a session with a line has no copy: hide only it
                hide(info)
        except Exception as error:  # the close is saved: never say it is not
            print(f"The line is closed. Its session may show on the board again"
                  f" ({error.__cause__ or error}).", file=sys.stderr)
    return {"closed": as_json(closed)}, [f"Done: {short(closed)}"]


def plain(text: str) -> str:
    """One line with no control characters, so it cannot break the box."""
    kept = []
    for char in _ESCAPES.sub("", text):
        kind = unicodedata.category(char)
        if char.isspace() or kind in ("Zl", "Zp"):
            kept.append(" ")
        elif kind in ("Cc", "Cs") or (kind == "Cf" and char != ZWJ):
            continue
        else:
            kept.append(char)
    return " ".join("".join(kept).split())


def safe_name(text: str) -> str:
    """Only letters, digits, spaces, "-" and "_": safe to type in a command."""
    kept = "".join(c if c.isalnum() or c in "-_" else " " if c.isspace() else ""
                   for c in plain(text))
    return " ".join(kept.split())


def char_width(char: str) -> int:
    if (char == ZWJ or unicodedata.combining(char)
            or unicodedata.category(char) in ("Mn", "Me", "Cf")
            or "\U0001F3FB" <= char <= "\U0001F3FF"):  # skin tone marks
        return 0
    return 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1


def clusters(text: str) -> list[str]:
    """Characters as shown: a mark or a joined emoji stays with the one before."""
    found: list[str] = []
    for char in text:
        if found and (char_width(char) == 0 or found[-1].endswith(ZWJ)):
            found[-1] += char
        else:
            found.append(char)
    return found


def cluster_width(cluster: str) -> int:
    return char_width(cluster[0])


def text_width(text: str) -> int:
    return sum(cluster_width(c) for c in clusters(text))


def wrap(text: str, width: int, mark: str = "-") -> list[str]:
    """Rows of at most `width` columns: the mark on the first, "  " on the rest."""
    rows, row, used, empty = [], f"{mark} ", 2, True
    for word in text.split(" "):
        parts = clusters(word)
        size = sum(map(cluster_width, parts))
        if empty or used + 1 + size <= width:
            if not empty:
                row, used = row + " ", used + 1
            if used + size <= width:
                row, used, empty = row + word, used + size, False
                continue
        else:
            rows.append(row)
            row, used, empty = "  ", 2, True
        for part in parts:  # a word longer than a row
            if not empty and used + cluster_width(part) > width:
                rows.append(row)
                row, used = "  ", 2
            row, used, empty = row + part, used + cluster_width(part), False
    rows.append(row)
    return rows


def clipped(rows: list, max_rows: int | None, inner: int) -> list:
    """At most `max_rows` rows. A cut row ends in an ellipsis."""
    if not max_rows or len(rows) <= max_rows:
        return rows
    last = rows[max_rows - 1].rstrip()
    parts = clusters(last)
    while parts and sum(map(cluster_width, parts)) + 1 > inner:
        parts.pop()
    return rows[:max_rows - 1] + ["".join(parts).rstrip(" ,;:.") + "…"]


def rule(line: str, title: str = "") -> list[str]:
    """A short rule of `line`, with the title in it. A title too long for the rule
    goes under it, on its own line."""
    if not title:
        return [line * RULE_WIDTH]
    head = f"{line * 2} {title}"
    if text_width(head) > RULE_WIDTH:
        return [line * RULE_WIDTH, title]
    room = RULE_WIDTH - text_width(head) - 1
    return [f"{head} {line * room}" if room > 0 else head]


def box(sections, max_rows: int | None = None) -> list[str]:
    """Draw (title, items) sections as open boxes: no side borders, so they look the
    same in a proportional font. NEEDS YOU gets its own double rules and the others
    share one thin closing rule. An empty section says "nothing". With `max_rows`,
    an item is cut to that many rows."""
    inner = BOX_WIDTH - 4
    rows, thin = [], False
    for title, items in sections:
        double = title in DOUBLE
        line, mark = ("═", ">") if double else ("─", "-")
        thin = thin or not double
        rows += rule(line, plain(title))
        for item in items or ["nothing"]:
            rows += clipped(wrap(plain(item) or "nothing", inner, mark), max_rows, inner)
        if double:
            rows += rule(line)
    if thin:
        rows += rule("─")
    return rows


def short_date(value: str) -> str:
    """ "today 09:05", "yesterday", "Dec 5", or "Dec 5 2025". Else as given."""
    try:
        day = date.fromisoformat(value[:10])
    except ValueError:
        return value
    if day == date.today():
        return f"today {value[11:16]}".strip()
    if day == date.today() - timedelta(days=1):
        return "yesterday"
    shown = f"{MONTHS[day.month - 1]} {day.day}"
    return shown if day.year == date.today().year else f"{shown} {day.year}"


def recent(hours: float = 24) -> list[sessions.SessionInfo]:
    return sessions.scan_sessions(sessions.log_roots(), since_hours=hours)


def recent_within(hours: float) -> list[sessions.SessionInfo]:
    """recent(), or an error after LOGS_WAIT_S seconds."""
    done: dict = {}

    def go():
        try:
            done["found"] = recent(hours)
        except BaseException as error:
            done["error"] = error

    worker = threading.Thread(target=go, daemon=True)
    worker.start()
    worker.join(LOGS_WAIT_S)
    if "error" in done:
        raise done["error"]
    if "found" not in done:
        raise TimeoutError(f"they took over {LOGS_WAIT_S:g} seconds")
    return done["found"]


def session_json(info: sessions.SessionInfo) -> dict:
    """No reply text: only the one-line summary in "needs" leaves the log."""
    return {"tool": info.tool, "session": info.session_id, "topic": info.topic,
            "cwd": info.cwd, "last_at": info.last_at, "state": info.state,
            "needs": info.needs, "may_be_stale": info.may_be_stale,
            "readable": info.readable}


def stale_note(info: sessions.SessionInfo) -> str:
    return "may be out of date" if info.may_be_stale else ""


def cmd_sessions(args):
    found = recent(args.hours)
    lines = []
    for info in found:
        if not info.readable:
            what = info.needs
        elif info.state == "stalled":
            what = "stopped part way"
        elif info.needs:
            what = f"needs you — {info.needs}"
        else:
            what = "finished" if info.state == "waiting-you" else info.state
        parts = [f"{info.topic} ({TOOLS[info.tool]}): {what}",
                 f"list: {'waiting on you' if info.needs and info.readable else 'none'}",
                 f"{datetime.fromtimestamp(info.last_at):%H:%M}", stale_note(info)]
        lines.append(" · ".join(part for part in parts if part))
    empty = f"No sessions in the last {args.hours:g} hours."
    return ({"sessions": [session_json(i) for i in found]},
            bullets(lines, args.full, "list every session") or [empty])


def cmd_open(args):
    rows = live.open_sessions()
    if rows is None:
        return {"open": None}, ["Claude Code could not be asked which sessions are open."]
    data = {"open": [{"name": n, "state": s, "kind": k} for n, s, k in rows]}
    lines = [plain(live.row_text(*row)) for row in rows]
    return data, ([f"{len(rows)} open in Claude Code now:"] + bullets(lines, True, "")
                  if rows else ["No Claude Code sessions are open."])


def since(info: sessions.SessionInfo) -> str:
    return f"{datetime.fromtimestamp(info.last_at):%Y-%m-%d %H:%M}"


def session_row(info: sessions.SessionInfo) -> dict:
    return {"id": info.session_id, "text": info.needs or "finished",
            "topic": info.topic, "since": since(info), "section": YOU,
            "tool": info.tool, "session": info.session_id,
            "may_be_stale": info.may_be_stale}


# Stand-in texts for a question that was not recorded. Two of them can differ.
UNNAMED = ("approve the plan", "answer a question")


def question_key(info: sessions.SessionInfo):
    """The same question in the same folder. None if there is nothing to compare:
    no question, or a stand-in text. Compares the whole text, not the cut one."""
    if not info.needs or info.needs in UNNAMED:
        return None
    return (info.full or info.needs).casefold(), str(info.cwd or "").casefold()


def pairs(found) -> dict:
    """Session id -> its copy from the other tool, for the same question. Each
    session has at most one copy. Two sessions of one tool are never copies."""
    paired, waiting = {}, {}
    for info in found:  # newest first
        key = question_key(info)
        if not key:
            continue
        others = [o for o in waiting.get(key, []) if o.tool != info.tool]
        if others:
            waiting[key].remove(others[0])
            paired[info.session_id] = others[0]
            paired[others[0].session_id] = info
        else:
            waiting.setdefault(key, []).append(info)
    return paired


def merge_repeats(found, wanted=lambda info: True):
    """(sessions to show, session id -> tool names). Copies are paired before the
    filter, so a filtered view pairs as the full board does. The newer copy that
    `wanted` accepts stays."""
    paired, kept, tools, gone = pairs(found), [], {}, set()
    for info in found:
        if info.session_id in gone:
            continue
        twin = paired.get(info.session_id)
        if twin:
            gone.add(twin.session_id)
        shown = next((i for i in (info, twin) if i and wanted(i)), None)
        if not shown:
            continue
        if twin:
            tools[shown.session_id] = {TOOLS[info.tool], TOOLS[twin.tool]}
        kept.append(shown)
    return kept, tools


def session_line(info: sessions.SessionInfo, tools=()) -> str:
    notes = short_date(since(info))
    names = " and ".join(sorted(tools) or [TOOLS[info.tool]])
    return (f"{info.topic} ({names}): {info.needs or 'finished'}"
            f" ({notes})")


def board_line(item: fogfile.Item, who: str = "") -> str:
    when = waiting(item) or short_date(item.fields.get("since", ""))
    return line(item, who, when)


def candidates(you, asked) -> list:
    """(sort key, key, topic, need, since) of what can be picked up: permission
    prompts first, then what has waited longest. An unknown time goes last."""
    found = [("tool" not in item.fields, started(item), line_key(item), about(item),
              NEEDS_OK if "tool" in item.fields else REQUEST) for item in you]
    found += [(True, info.acted_at or info.last_at, session_key(info), info.topic, ASKED)
              for info in asked]
    return sorted(((kind, since is None, since or 0), key, topic, need, since)
                  for kind, since, key, topic, need in found)


LABEL_SKIP = frozenset("""a an the we i you he she it they them my our your this that
these those and or but so of in on at to for with from by as is are was were be been
have has had do does did not no ok okay please can could would should will lets let's
just also then there here need needs needed want wants like how what when where why who
which if than into out up about all any anything something everything some more very
really thing things get got make""".split())
def folder_name(cwd: str | None) -> str:
    """The project name of a working folder: its last name. The user's home folder
    is "Home", not the account name."""
    if not cwd:
        return ""
    return "Home" if sessions.is_home(cwd) else Path(cwd).name


LABEL_WORDS = (4, 3, 2, 1)  # how many topic words, most first
LABEL_PUNCT = ".,;:!?\"'()"


def label_names(items: list, rooms: list, tidy) -> list:
    """What to call each item, as (project, topic) pairs, each in a room of that many
    columns. An item with a project, which is the folder name of its working folder,
    reads "Project - words": 1 to 4 keywords of its topic, with the filler and the
    project name left out, as many as fit the room. No keywords fit or exist: the
    project alone. No project: the topic, else "Untitled". `tidy` makes a name safe
    for where it is shown. No text is made up: every word is from the topic."""
    found = []
    for (project, topic), room in zip(items, rooms):
        name = tidy(project)
        if not name:
            found.append(tidy(topic) or "Untitled")
            continue
        skip = {w.strip(LABEL_PUNCT).casefold() for w in name.split()} | LABEL_SKIP
        words, seen = [], set()
        for word in tidy(topic).split():
            word = word.strip(LABEL_PUNCT)
            key = word.casefold()
            if len(key) > 1 and key not in skip and key not in seen:
                seen.add(key)
                words.append(word)
        for count in LABEL_WORDS:
            more = " ".join(words[:count])
            if more and text_width(f"{name} - {more}") <= room:
                name = f"{name} - {more}"
                break
        found.append(name)
    return found


def choice_name(label: str, need: str) -> str:
    label = safe_name(label)[:CHOICE_TOPIC_CHARS].strip() or "Untitled"
    return f"{label}: {need}"


TOP3_CHOICE = "Show my top 3"
SESSION_NOTE = "Session lines may be out of date."


def top3_on() -> bool:
    try:
        import settings
        return bool(settings.load()["top3"])
    except Exception:
        return False


def choices(ranked: list, numbers: dict, open_ideas: int,
            projects: dict | None = None) -> list[str]:
    """The answers to "Where do you want to pick up?", the suggested one first.
    `projects` is {key: folder name}; an item named there is called by it."""
    projects = projects or {}
    top = ranked[:CHOICES_MAX - 1]
    labels = label_names([(projects.get(key, ""), topic) for _, key, topic, _, _ in top],
                         [CHOICE_TOPIC_CHARS] * len(top), safe_name)
    found = []
    for (_, key, _, need, since), label in zip(top, labels):
        name = choice_name(label, need)
        if not found:
            wait = wait_text(since) if since else ""
            name += f" - {', '.join(n for n in ('suggested', wait) if n)}"
        # The number is last, so a menu that numbers its own options shows no
        # second number in front.
        found.append(name + (f" (board {numbers[key]})" if key in numbers else ""))
    if open_ideas and len(found) < CHOICES_MAX - 1:
        found.append("Your ideas")
    if top and len(found) < CHOICES_MAX - 1 and top3_on():
        found.append(TOP3_CHOICE)
    return (found or ["The whole board"]) + ["Something else"]


def cut(text: str, room: int) -> str:
    """At most `room` columns. A cut is at a whole word and ends in an ellipsis."""
    text = plain(text)
    if text_width(text) <= room:
        return text
    kept = ""
    for word in text.split(" "):
        more = f"{kept} {word}".strip()
        if text_width(more) + 1 > room:
            break
        kept = more
    if not kept:
        for cluster in clusters(text.split(" ")[0]):
            if text_width(kept + cluster) + 1 > room:
                break
            kept += cluster
    return kept.rstrip(" ,;:.") + "…"


START_ROOM = 84  # columns of the START HERE line: two rows of the box, with room to wrap


def start_here(number: str, topic: str, need: str, wait: str) -> str:
    """The START HERE line. It shows the waiting time and fits two rows: the topic and
    then the words of the item are cut first."""
    tail = f" ({wait})" if wait else ""
    head = f"START HERE: {number}{cut(topic or 'no topic', 30)}: "
    return head + cut(need, max(START_ROOM - text_width(head) - text_width(tail), 12)) + tail


def cmd_board(args):
    doc = read("board")
    wanted = None if args.topic is None else args.topic.strip().casefold()
    # --about: one project or topic, all of it, older questions and ideas too.
    asked_about = getattr(args, "about", None)
    about = safe_name(asked_about or "").casefold()
    if asked_about is not None and not about:
        return {"you": [], "others": []}, box([("BOARD", [
            "Name a project or topic to show."])])
    show_all, show_older, with_ideas = (
        (True, True, True) if about else (args.all, args.older, args.ideas))

    def hit(*names):
        return not about or any(about in safe_name(name).casefold()
                                for name in names if name)

    def matches(topic, *more):
        return wanted in (None, topic.casefold()) and hit(topic, *more)

    def group(section):
        items = [item for item in doc.items(section)
                 if not item.ticked and matches(item.fields.get("topic", ""))]
        return sorted(items, key=lambda item: item.fields.get("topic", "").casefold())

    you, others = group(YOU), group(OTHERS)
    # A session with its own line in the board file shows once, as that line.
    listed = listed_sessions(doc)
    unreadable = no_end = 0
    scanned = []
    try:
        closed = hidden()
        scanned = recent_within(FORGET_S / 3600)
        unreadable = sum(not info.readable for info in scanned)
        no_end = sum(info.state == "stalled" for info in scanned)
        found, tools = merge_repeats(
            waiting_sessions(scanned, listed, closed),
            lambda info: matches(info.topic, Path(info.cwd or "").name))
    except Exception as error:  # the board file must still show
        print(f"Could not read the session logs ({error}).", file=sys.stderr)
        found, tools, logs_failed = [], {}, True
    else:
        logs_failed = False
    now = time.time()
    away = put_off_today()
    later = [item for item in you + others if line_key(item) in away]
    you = [item for item in you if line_key(item) not in away]
    others = [item for item in others if line_key(item) not in away]
    asked, older, finished, later_rows = [], [], [], []  # each newest first
    for info in found:
        age = now - info.last_at
        if info.needs and age < OLDER_S:
            group = asked
        elif info.needs and age <= FORGET_S:
            group = older
        elif not info.needs and age <= DAY_S:
            group = finished
        else:
            continue
        (later_rows if session_key(info) in away else group).append(info)
    ranked = candidates(you, asked + (older if show_older else []))
    folders = {i.session_id: folder_name(i.cwd) for i in scanned}
    projects = {session_key(i): folder_name(i.cwd) for i in asked + older}
    projects.update({line_key(item): folders.get(item.fields.get("session", ""), "")
                     for item in you})
    shown = asked if show_all else asked[:ASKED_SHOWN]
    # What is suggested must be on screen, also past the newest five.
    first = next((i for i in asked if ranked and session_key(i) == ranked[0][1]), None)
    if first and first not in shown:
        shown = shown[:-1] + [first]
    more = len(asked) - len(shown)

    open_ideas = []
    if with_ideas:
        open_ideas = [item for item in read("idea").items()
                      if is_idea(item) and hit(item.fields.get("project", ""))]
    full_others = others if show_all else []
    full_done = finished if show_all else []
    full_older = older if show_older else []
    full_later = later if show_all else []
    full_later_rows = later_rows if show_all else []
    keys = ([line_key(i) for i in you] + [session_key(i) for i in shown + full_older]
            + [line_key(i) for i in full_others] + [session_key(i) for i in full_done]
            + [line_key(i) for i in full_later]
            + [session_key(i) for i in full_later_rows])
    assigned = assign_numbers(keys)
    numbers = assigned or {}

    def number(key):
        return f"{numbers[key]}. " if key in numbers else ""

    def file_row(item, who=""):
        return number(line_key(item)) + board_line(item, who)

    def log_row(info, names=()):
        return number(session_key(info)) + session_line(info, names)

    def other_row(item):
        return file_row(item, item.fields.get("who") or "someone else")

    def with_number(row, key):
        return dict(row, number=numbers[key]) if key in numbers else row

    def line_json(item):
        return with_number(as_json(item), line_key(item))

    def row_json(info):
        return with_number(session_row(info), session_key(info))

    result = {"you": [line_json(i) for i in you] + [row_json(i) for i in shown],
              "others": [line_json(i) for i in others],
              "more_asked": more, "finished": len(finished), "older": len(older),
              "unreadable": unreadable, "no_end": no_end,
              "not_today": len(later) + len(later_rows),
              "choices": choices(ranked, numbers, len(open_ideas), projects)}
    # The suggested item shows once, on the START HERE line, not again as a row.
    first_key = ranked[0][1] if ranked else None
    needs = [file_row(item) for item in you if line_key(item) != first_key] + [
        log_row(i, tools.get(i.session_id, ())) for i in shown
        if session_key(i) != first_key]
    if ranked:
        _, key, topic, need, since = ranked[0]
        # The line says what was asked, not only the kind of ask, as the row did.
        real = {line_key(i): i.text for i in you if "tool" not in i.fields}
        real.update({session_key(i): i.needs for i in asked + older if i.needs})
        need = real.get(key, need)
        wait = wait_text(since) if since else ""
        needs.insert(0, start_here(number(key), topic, need, wait))
    if more:
        needs.append(f"{more} more asked something ({SAY_ALL})")
    if show_older:
        result["older_items"] = [row_json(i) for i in older]
        needs += [log_row(i, tools.get(i.session_id, ()))
                  for i in older if session_key(i) != first_key]
    elif older:
        noun = "question" if len(older) == 1 else "questions"
        needs.append(f"{len(older)} {noun} waiting 3+ days ({SAY_OLDER})")
    if show_all:
        result["finished_items"] = [row_json(i) for i in finished]
    # Every group but NEEDS YOU is one count line, unless all of it is asked for.
    also = []
    if not show_all:
        if others:
            also.append(f"{len(others)} waiting on someone else ({SAY_ALL})")
        if finished:
            also.append(f"{len(finished)} more finished ({SAY_ALL})")
        if result["not_today"]:
            also.append(f"{result['not_today']} hidden until tomorrow ({SAY_ALL})")
    # Say so, or a changed log format would only empty the board.
    if logs_failed:
        also.append("Session logs could not be read. Sessions are left out.")
    if about:
        unreadable = no_end = 0  # counts that a filter cannot narrow are left out
    if unreadable:
        noun = "session" if unreadable == 1 else "sessions"
        also.append(f"{unreadable} {noun} could not be read ({SAY_SESSIONS})")
    if no_end:
        noun = "session" if no_end == 1 else "sessions"
        also.append(f"{no_end} {noun} stopped part way ({SAY_SESSIONS})")
    # One note for the whole box, at the bottom of NEEDS YOU. A session row has no
    # note of its own.
    if shown or (show_older and older):
        needs.append(SESSION_NOTE)
    elif full_done or full_later_rows:
        also.append(SESSION_NOTE)
    if assigned is None:
        also.append(f"Numbers are off: {NUMBERS} in the data folder could not be used.")
    # "Where was I?" also says what is still running.
    running = live.open_sessions() if args.ideas and not about else None
    sections = [(title, rows) for title, rows in (
        ("NEEDS YOU", needs),
        ("OPEN NOW", live.board_rows(running or [], SAY_OPEN)),
        ("WAITING ON SOMEONE ELSE", [other_row(item) for item in full_others]),
        ("FINISHED", [log_row(info) for info in full_done]),
        ("NOT TODAY", [file_row(item) for item in full_later]
         + [log_row(info) for info in full_later_rows]),
        ("ALSO", also)) if rows]
    if about and not open_ideas and all(title == "ALSO" for title, _ in sections):
        name = safe_name(asked_about)
        return result, box([("BOARD", [f'Nothing on the board or in your ideas'
                                       f' matches "{name}".'])] + sections, ROW_LINES)
    if not sections and not about:
        sections = [("BOARD", ["Nothing is waiting."])]
    if with_ideas:
        newest = open_ideas if about else open_ideas[-IDEAS_SHOWN:]
        result["open_ideas"] = len(open_ideas)
        result["ideas"] = [as_json(item) for item in newest]
        count = f"{len(open_ideas)} open idea" + ("" if len(open_ideas) == 1 else "s")
        if show_all and open_ideas:
            more_ideas = ". The newest:" if len(open_ideas) > len(newest) else "."
            sections.append(("IDEAS", [count + more_ideas]
                             + [line(item) for item in newest]))
        else:
            row = f"{count} ({SAY_IDEAS})" if open_ideas else "No open ideas."
            if sections and sections[-1][0] == "ALSO":
                sections[-1][1].append(row)
            else:
                sections.append(("ALSO", [row]))
    # The text is the box. The JSON keeps the ids for closing an item.
    return result, box(sections, ROW_LINES)


def hidden_chars(text: str) -> bool:
    """True if the text holds a control or invisible character, or an odd space."""
    return bool(_BLANKS.search(text)) or any(
        c != " " and unicodedata.category(c)[0] in "CZ" for c in text)


def way_back(tool: str, session_id, folder, windows: bool):
    """(command or None, folder or None, why there is no command or None). An
    unsafe value is in none of the three. The command is never run here."""
    reason = None
    if not isinstance(folder, str) or not folder:
        folder, reason = None, "the log gives no folder"
    elif hidden_chars(folder):
        folder, reason = None, "the folder name has hidden or control characters"
    elif not re.match(r"[A-Za-z]:[\\/]|\\\\" if windows else "/", folder):
        folder, reason = None, "the log gives no full folder path"
    if not isinstance(session_id, str) or not SAFE_ID.fullmatch(session_id):
        reason = "the session id in the log is not a safe one"
    if reason:
        return None, folder, reason
    command = f"{RESUME[tool]} {session_id}"
    # Else the folder and the command are shown apart.
    if not windows and not any(mark in folder for mark in OTHER_SHELL_MARKS):
        command = f"cd {shlex.quote(folder)} && {command}"
    return command, folder, None


def way_lines(command, folder, reason, windows: bool) -> list[str]:
    where = f"Folder: {folder}" if folder else "Folder: not known."
    if reason:
        return [f"No command shown: {reason}.", where]
    if not command.startswith("cd "):
        why = ("is not supported on Windows" if windows else
               "is not shown: the folder name has a quote or backslash")
        return [f"A ready-to-paste command {why}. Go to the folder yourself.",
                where, f"Then: {command}"]
    return ["To get back, run this yourself:", command]


def cmd_back(args):
    """Say how to reopen the session of a board line, an idea or a session row."""
    def answer(title, command=None, folder=None, reason=None, lines=None):
        return ({"command": command, "folder": folder, "reason": reason},
                [plain(title)] + lines)

    def none(title, why):
        return answer(title, reason=why, lines=[f"No session to reopen: {why}.",
                                                "Folder: not known."])

    doc = read("board")
    numbered = NUMBER.fullmatch(args.id.strip())
    if numbered:
        item, found = resolve(args.id, doc, "Nothing was changed.")
    else:
        found = None
        item = (find(doc, args.id, (YOU, OTHERS))
                if matching(doc, args.id, (YOU, OTHERS)) else None)
    if item:
        title, wanted = line(item), item.fields.get("session", "")
        if item.section == OTHERS:
            return none(title, "this line waits on someone else")
        if not wanted:
            return none(title, "this line records none")
    else:
        ideas = read("idea")
        if not numbered and matching(ideas, args.id, ("Open",)):
            return none(line(find(ideas, args.id, ("Open",))),
                        "an idea is not tied to one")
        title, wanted = "", found.session_id if found else args.id.strip()
    try:
        scanned = recent_within(FORGET_S / 3600)
    except Exception as error:
        raise Refused(f"Could not read the session logs ({error}).") from error
    info = next((i for i in scanned if wanted and i.session_id == wanted), None)
    if not info:
        if item:
            return none(title, f"no log of its session changed in the last"
                               f" {FORGET_S // DAY_S} days was found")
        raise Refused(f"No item with id {args.id!r} is open.")
    title = f"{title or info.topic} ({TOOLS[info.tool]})"
    if not info.readable:
        return none(title, "its log could not be read")
    folder, uncertain = info.cwd, False
    if info.tool == "claude" and SAFE_ID.fullmatch(info.session_id):
        folder = sessions.start_folder(sessions.log_roots()["claude"], info.session_id)
        uncertain = folder is None
    windows = os.name == "nt"
    command, folder, reason = way_back(info.tool, info.session_id, folder, windows)
    if uncertain:
        reason = "start folder not certain"
    return answer(title, command, folder, reason,
                  way_lines(command, folder, reason, windows))


def ago_text(since: float) -> str:
    """ "just now", "5 min ago", "2 hours ago" or "2 days ago"."""
    minutes = max(int((time.time() - since) // 60), 0)
    if minutes < 1:
        return "just now"
    if minutes < 60:
        return f"{minutes} min ago"
    count, unit = ((minutes // 1440, "day") if minutes >= 1440
                   else (minutes // 60, "hour"))
    return f"{count} {unit}{'' if count == 1 else 's'} ago"


MATCH_LINES = 5
MATCH_TITLE = 40


def start_text(info) -> tuple[float, str]:
    """(the time to sort by, how the row says when): "9 days ago, 2:15 pm", the
    start of the session. If its log has no time, the last use: "last used 2 days
    ago"."""
    start = sessions.started_at(info.tool, info.session_id)
    if start is None:
        return info.last_at, f"last used {ago_text(info.last_at)}"
    clock = datetime.fromtimestamp(start).strftime("%I:%M %p").lstrip("0").lower()
    return start, f"{ago_text(start)}, {clock}"


def match_lines(wanted: str, found: list) -> str:
    """The message for words that fit more than one session: one line for each, with
    its start time and short title, newest first. The id is for the next command."""
    newest, seen = [], set()
    for info in sorted(found, key=lambda i: i.last_at, reverse=True):
        if info.session_id not in seen:
            seen.add(info.session_id)
            newest.append(info)
    when = {i.session_id: start_text(i) for i in newest}
    newest.sort(key=lambda i: when[i.session_id][0], reverse=True)
    rows = [f"- {when[i.session_id][1]}: {cut(i.topic, MATCH_TITLE)}"
            + (f" (id: {i.session_id})" if SAFE_ID.fullmatch(i.session_id) else "")
            for i in newest[:MATCH_LINES]]
    more = len(newest) - MATCH_LINES
    return "\n".join([f"More than one session matches {wanted!r}. Ask which one:"] + rows
                     + ([f"{more} more match."] if more > 0 else []))


def by_words(wanted: str) -> sessions.SessionInfo | None:
    """The one recent session whose topic or folder holds every word of `wanted`."""
    words = [w for w in re.split(r"\W+", wanted.lower()) if w]
    if not words:
        return None
    try:
        scanned = recent_within(FORGET_S / 3600)
    except Exception as error:
        raise Refused(f"Could not read the session logs ({error}).") from error
    found = [i for i in scanned if i.readable and all(
        w in f"{i.topic} {os.path.basename(i.cwd)}".lower() for w in words)]
    if len({i.session_id for i in found}) > 1:
        raise Choose(match_lines(wanted, found))
    return found[0] if found else None


def cmd_recent(args):
    """The last messages of the session behind a board line, for a summary."""
    wanted = args.target.strip()
    item, info = resolve(wanted, read("board"), "Nothing was changed.")
    if not item and not info:
        info = by_words(wanted)
    if not item and not info:
        raise Refused(f"Nothing on the board matches {wanted!r}.")
    if item:
        title, tool = line(item), item.fields.get("tool") or "claude"
        session = item.fields.get("session", "")
        if item.section == OTHERS or not session:
            return ({"title": title, "messages": []},
                    [plain(title), "No session is tied to this line. Not found."])
    else:
        title, tool, session = info.topic, info.tool, info.session_id
    shown = sessions.recent_messages(tool, session)
    rows = [f"{'You' if role == 'user' else 'Assistant'}: {plain(text)}"
            for role, text in shown]
    return ({"title": title, "tool": tool,
             "messages": [{"role": r, "text": plain(t)} for r, t in shown]},
            [plain(title)] + (rows or ["No messages were found for this session. Not found."]))


def cmd_top3(args):
    import focus
    return focus.command_top3(args)


def cmd_top_of_mind(args):
    import focus
    return focus.command_mind(args)


def cmd_checkin(args):
    import focus
    return focus.command_checkin(args)


def cmd_wakeup(args):
    import breaks
    return breaks.command_wakeup(args)


def cmd_cards(args):
    import breaks
    return breaks.command_cards(args)


def cmd_focus(args):
    import breaks
    try:
        return breaks.command_focus(args)
    except breaks.Refused as error:
        raise Refused(str(error)) from error


def cmd_focus_sound(args):
    import breaks
    return breaks.command_focus_sound(args)


def cmd_motion(args):
    import breaks
    return breaks.command_motion(args)


def cmd_cleanup(args):
    import cleanup
    try:
        return cleanup.command_cleanup(args)
    except cleanup.Refused as error:
        raise Refused(str(error)) from error


def cmd_tiny(args):
    import tiny
    return tiny.command_tiny(args)


def cmd_tip(args):
    import tips
    try:
        return tips.command_tip(args)
    except tips.BadNumber as error:
        raise Refused(str(error)) from error


def cmd_where(args):
    try:
        folder = str(fogfile.data_dir())
    except OSError as error:
        raise Refused(f"Could not open the data folder ({error}).") from error
    return {"dir": folder}, [folder]


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="fog.py", description="Ideas and board.")
    commands = top.add_subparsers(dest="command", required=True)

    def command(name, run, help_text):
        sub = commands.add_parser(name, help=help_text)
        sub.add_argument("--json", action="store_true", help="print one JSON object")
        sub.set_defaults(run=run)
        return sub

    sub = command("idea", cmd_idea, "save an idea")
    sub.add_argument("text")
    sub.add_argument("--project")
    sub = command("ideas", cmd_ideas, "list ideas")
    sub.add_argument("--project")
    sub.add_argument("--all", action="store_true")
    sub.add_argument("--full", action="store_true", help="not only the newest five")
    sub = command("close", cmd_close, "close an idea")
    sub.add_argument("id")
    how = sub.add_mutually_exclusive_group(required=True)
    how.add_argument("--done", action="store_true")
    how.add_argument("--dropped", action="store_true")
    sub = command("old", cmd_old, "show the oldest open idea")
    sub.add_argument("--min-days", type=int, required=True)
    sub = command("wait-you", cmd_wait_you, "add to Waiting on you")
    sub.add_argument("topic")
    sub.add_argument("text")
    sub.add_argument("--session")
    sub = command("wait-other", cmd_wait_other, "add to Waiting on someone else")
    sub.add_argument("topic")
    sub.add_argument("text")
    sub.add_argument("--who", required=True)
    sub = command("clear-session", cmd_clear_session, "close a session's line")
    sub.add_argument("session")
    sub = command("board-done", cmd_board_done, "close a board item")
    sub.add_argument("id")
    sub = command("not-today", cmd_not_today, "hide a board item until tomorrow")
    sub.add_argument("id")
    sub = command("board", cmd_board, "show both lists")
    sub.add_argument("--topic")
    sub.add_argument("--all", action="store_true", help="list every session")
    sub.add_argument("--older", action="store_true",
                     help="list questions waiting 3 to 14 days")
    sub.add_argument("--ideas", action="store_true",
                     help="add the newest open ideas")
    sub.add_argument("--about",
                     help="only this project or topic (any case, part of a name)"
                          ", with older questions and all its ideas")
    sub = command("back", cmd_back, "show how to reopen an item's session")
    sub.add_argument("id")
    sub = command("top3", cmd_top3, "show or set your top 3")
    how = sub.add_mutually_exclusive_group()
    how.add_argument("--on", action="store_true")
    how.add_argument("--off", action="store_true")
    how.add_argument("--yes", action="store_true", help="take the suggested 3")
    how.add_argument("--order", help="the suggested 3 in this order, such as 2,1,3")
    how.add_argument("--ignore", action="store_true", help="no top 3 today")
    how.add_argument("--change", action="store_true",
                     help="suggest a new top 3 to replace the saved one")
    sub = command("top-of-mind", cmd_top_of_mind, "set or show what is top of mind")
    sub.add_argument("text", nargs="?")
    sub.add_argument("--off", action="store_true")
    sub = command("checkin", cmd_checkin, "set or show the check-in minutes")
    how = sub.add_mutually_exclusive_group()
    how.add_argument("--minutes", type=int)
    how.add_argument("--off", action="store_true")
    sub = command("wakeup", cmd_wakeup, "a short change of activity: dot or maze")
    sub.add_argument("game", nargs="?", choices=("dot", "maze"))
    sub.add_argument("--still", action="store_true", help="slow jumps, no gliding")
    sub = command("cards", cmd_cards, "three cards, pick one")
    sub.add_argument("--still", action="store_true", help="no card flip")
    sub = command("focus", cmd_focus, "start a focus run or a check timer")
    sub.add_argument("--minutes", type=int)
    sub.add_argument("--replace", action="store_true", help="end the running timer")
    sub.add_argument("--check", action="store_true", help="the 10 minute check timer")
    sub.add_argument("then", nargs="?", help="what to open when time is up")
    sub.set_defaults(usage_error=sub.error)
    for name, run, help_text in (
            ("focus-sound", cmd_focus_sound, "a chime at time up, on or off"),
            ("motion", cmd_motion, "motion in the games, on or off")):
        how = command(name, run, help_text).add_mutually_exclusive_group(required=True)
        how.add_argument("--on", action="store_true")
        how.add_argument("--off", action="store_true")
    sub = command("tiny", cmd_tiny, "show, start or end tiny steps")
    how = sub.add_mutually_exclusive_group()
    how.add_argument("--good-enough", help="what is good enough: starts tiny steps")
    how.add_argument("--next", action="store_true", help="save the next step")
    how.add_argument("--end", action="store_true", help="end tiny steps")
    sub.add_argument("--replace", action="store_true", help="drop the open ones")
    sub.add_argument("step", nargs="?", help="one small step")
    sub.set_defaults(usage_error=sub.error)
    command("cleanup", cmd_cleanup, "list what the cleanup walk goes through")
    sub = command("tip", cmd_tip, "show a tip, only when asked")
    sub.add_argument("number", nargs="?", help="show tip N, 1 to 9")
    sub.add_argument("--all", action="store_true", help="show the short list")
    sub = command("recent", cmd_recent, "show the last messages of one board item")
    sub.add_argument("target", help="a board number, or words from its topic")
    command("open", cmd_open, "show the Claude Code sessions that are open now")
    sub = command("sessions", cmd_sessions, "show recent sessions")
    sub.add_argument("--hours", type=float, default=24)
    sub.add_argument("--full", action="store_true", help="not only the newest five")
    command("where", cmd_where, "print the data folder")
    return top


def main(argv=None) -> int:
    # A Windows pipe may not be UTF-8. Emoji must not crash the output.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    argv = sys.argv[1:] if argv is None else argv
    try:
        args = parser().parse_args(argv)
    except SystemExit as stop:
        if stop.code == 2 and argv[:1] and argv[0] in SAVING:
            print(f"Not saved: {' '.join(argv[1:])}", file=sys.stderr)
        raise
    try:
        import runs
        runs.sweep()  # files of panes that died: they may hold typed text
    except Exception:
        pass  # never a reason to fail the command
    try:
        result, lines = args.run(args)
    except Choose as choice:
        print(choice)  # a question for the user, not a failure
        return 0
    except (Refused, fogfile.SaveError) as error:
        print(error, file=sys.stderr)
        return 1
    except Exception as error:
        if args.command not in SAVING:
            raise
        typed = " ".join(str(value) for key in ("topic", "text", "id", "session",
                                                    "good_enough", "step")
                         if (value := getattr(args, key, None)))
        print(f"Not saved: {typed} ({type(error).__name__}: {error})", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result))
    else:
        print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
