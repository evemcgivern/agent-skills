"""Safe reading and writing of the ideas and board Markdown files.

Lines this module does not recognise are kept word for word, in place.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import string
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, TypeVar

LOCK_WAIT_S = 5.0
LOCK_STALE_S = 30.0
REPLACE_RETRY_S = 5.0
RETRY_STEP_S = 0.05

TEMPLATES = {
    "idea": "# Ideas\n\n## Open\n\n## Done\n\n## Dropped\n",
    "board": "# Board\n\n## Waiting on you\n\n## Waiting on someone else\n\n## Done\n",
}
CLOSED_SECTIONS = ("Done", "Dropped")
ID_CHARS = string.ascii_lowercase + string.digits
SEP = " · "
_BLANK = ("", "\r")

_ITEM = re.compile(r"- \[([ xX])\] (.*)")
_TOPIC = re.compile(r"\*\*(.+?)\*\*: (.*)")
_FIELD = re.compile(
    r"(?:(project|who|session|tool|agent|check|id): (.*\S)"
    r"|(added|since|done|dropped) (\d{4}-\d\d-\d\d(?: \d\d:\d\d)?))\s*"
)
_COLON_KEYS = ("project", "who", "session", "tool", "agent", "check")

T = TypeVar("T")


class SaveError(Exception):
    """Nothing was saved. The message repeats the item text."""


@dataclass
class Item:
    kind: str  # "idea" or "board"
    text: str
    section: str
    fields: dict[str, str]  # a board item keeps its topic in fields["topic"]
    id: str
    raw: str | None  # the line as read from the file
    ticked: bool = False  # "- [x]": done, wherever the line is

@dataclass
class Doc:
    kind: str
    lines: list[str | Item]
    newline: str = "\n"
    touched: list[str] = field(default_factory=list)  # texts, for SaveError

    def items(self, section: str | None = None) -> list[Item]:
        return [line for line in self.lines if isinstance(line, Item)
                and section in (None, line.section)]

    def add(self, item: Item) -> Item:
        """Put the item in its section. An idea that is already open is not
        added again: the open one is returned."""
        item.text = _one_line(item.text)
        item.fields = {k: _one_line(v) for k, v in item.fields.items()}
        self.touched.append(item.text)
        if item.kind == "idea" and item.section == "Open":
            for other in self.items("Open"):
                if other.ticked:
                    continue
                # An empty project is not written, so it reads back as None.
                if (other.text, other.fields.get("project") or None) == (
                        item.text, item.fields.get("project") or None):
                    return other
        if not item.id:
            item.id = new_id({other.id for other in self.items()})
        self._insert(item.section, [item])
        return item

    def move(self, item: Item, section: str, **fields: str) -> Item:
        """Move the item, and any indented lines under it, to another section."""
        self.touched.append(item.text)
        start = next(i for i, line in enumerate(self.lines) if line is item)
        end = start + 1
        while end < len(self.lines):
            line = self.lines[end]
            if not (isinstance(line, str) and line[:1] in (" ", "\t") and line.strip()):
                break
            end += 1
        block = self.lines[start:end]
        del self.lines[start:end]
        item.section, item.ticked = section, section in CLOSED_SECTIONS
        item.fields.update(fields)
        if not item.id:  # typed by hand
            item.id = new_id({other.id for other in self.items()})
        self._insert(section, block)
        return item

    def _insert(self, section: str, block: list) -> None:
        start = next((i for i, line in enumerate(self.lines)
                      if _heading(line) == section), None)
        if start is None:
            while self.lines and self.lines[-1] in _BLANK:
                self.lines.pop()
            if self.lines:
                self.lines.append("")
            self.lines += [f"## {section}", *block, ""]
            return
        end = start + 1
        while end < len(self.lines) and _heading(self.lines[end]) is None:
            end += 1
        while self.lines[end - 1] in _BLANK:
            end -= 1
        self.lines[end:end] = block
        if end + len(block) == len(self.lines):
            self.lines.append("")  # end the file with a newline


def data_dir(create: bool = True) -> Path:
    chosen = os.environ.get("BRAIN_FOG_HORN_DIR")
    path = Path(chosen).expanduser() if chosen else Path.home() / "brain-fog-horn"
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


def new_id(existing: set[str]) -> str:
    while True:
        new = "".join(secrets.choice(ID_CHARS) for _ in range(4))
        if new not in existing:
            return new


def _one_line(text: str) -> str:
    return " ".join(text.splitlines()).strip()


def _heading(line) -> str | None:
    if isinstance(line, str) and line.startswith("## "):
        return line[3:].strip()
    return None


# A "·" inside a text or value gets a backslash, so it never reads as a field.
def _escape(value: str) -> str:
    return re.sub(r"(\\*)·", lambda m: m[1] * 2 + "\\·", value)


def _unescape(value: str) -> str:
    return re.sub(r"(\\+)·", lambda m: "\\" * (len(m[1]) // 2) + "·", value)


def _split(body: str) -> tuple[str, dict[str, str]]:
    """The text part of a line, as typed, and the fields that follow it."""
    parts = body.split(SEP)
    found: dict[str, str] = {}
    while len(parts) > 1:
        tail = _FIELD.fullmatch(parts[-1])
        if not tail or (tail[1] or tail[3]) in found:
            break
        found[tail[1] or tail[3]] = _unescape(tail[2] or tail[4])
        parts.pop()
    return SEP.join(parts), found


def _parse_item(line: str, kind: str, section: str) -> Item | None:
    match = _ITEM.fullmatch(line.removesuffix("\r"))
    if not match:
        return None
    text, found = _split(match[2])
    fields = {}
    if kind == "board":
        topic = _TOPIC.fullmatch(text)
        if topic:
            fields["topic"], text = _unescape(topic[1]), topic[2]
    item_id = found.pop("id", "")
    fields.update(reversed(list(found.items())))
    return Item(kind, _unescape(text), section, fields, item_id, line,
                match[1] != " ")


def _render_item(item: Item) -> str:
    read = None
    if item.raw is not None:
        read = _parse_item(item.raw, item.kind, item.section)
        if read == item:
            return item.raw
    box = "x" if item.ticked or item.section in CLOSED_SECTIONS else " "
    topic = item.fields.get("topic")
    if read and (read.text, read.fields.get("topic")) == (item.text, topic):
        # Unchanged words are written back as typed, with no added backslashes.
        text = _split(_ITEM.fullmatch(item.raw.removesuffix("\r"))[2])[0]
    else:
        text = _escape(_one_line(item.text))
        if item.kind == "board" and topic:
            text = f"**{_escape(_one_line(topic))}**: {text}"
    parts = [f"- [{box}] {text}"]
    for key, value in item.fields.items():
        if key != "topic" and value:
            joint = ": " if key in _COLON_KEYS else " "
            parts.append(key + joint + _escape(_one_line(value)))
    if item.id:
        parts.append(f"id: {item.id}")
    return SEP.join(parts)


def parse(text: str, kind: str) -> Doc:
    # In a file with mixed endings, each "\r" stays on its own line.
    crlf = text.count("\r\n")
    newline = "\r\n" if crlf and crlf == text.count("\n") else "\n"
    section = ""
    lines: list[str | Item] = []
    for line in text.split(newline):
        heading = _heading(line)
        if heading is not None:
            section = heading
        lines.append(_parse_item(line, kind, section) or line)
    return Doc(kind, lines, newline)


def render(doc: Doc) -> str:
    return doc.newline.join(
        _render_item(line) if isinstance(line, Item) else line for line in doc.lines)


def _age(path: Path) -> float:
    return time.time() - path.stat().st_mtime


def _create(path: Path, content: str) -> bool:
    try:
        handle = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    with os.fdopen(handle, "w") as out:
        out.write(content)
    return True


def _clear_stale(lock: Path) -> None:
    """Remove a lock left by a dead process. A second lock makes sure that two
    waiting writers cannot both remove it, and so remove a new owner's lock."""
    breaker = lock.with_name(lock.name + ".break")
    try:
        if _age(lock) <= LOCK_STALE_S:
            return
        if not _create(breaker, ""):
            if _age(breaker) > LOCK_STALE_S:
                breaker.unlink()
            return
        try:
            if _age(lock) > LOCK_STALE_S:
                lock.unlink()
        finally:
            breaker.unlink()
    except (FileNotFoundError, PermissionError):
        pass


def _owns(lock: Path, token: str) -> bool:
    try:
        return lock.read_text() == token
    except OSError:
        return False


@contextmanager
def _locked(path: Path):
    """Yield a check that says whether this process still holds the lock."""
    lock = path.with_name(path.name + ".lock")
    token = secrets.token_hex(8)
    deadline = time.monotonic() + LOCK_WAIT_S
    while True:
        denied = None
        try:
            if _create(lock, token):
                break
        except PermissionError as error:
            # A read-only folder, or on Windows a deleted lock still closing.
            denied = error
        _clear_stale(lock)
        if time.monotonic() >= deadline:
            if denied:
                raise SaveError(f"cannot write in the folder: {denied}")
            raise SaveError("another session is holding the file")
        time.sleep(RETRY_STEP_S)
    try:
        yield lambda: _owns(lock, token)
    finally:
        if _owns(lock, token):
            try:
                lock.unlink()
            except OSError:
                pass  # it goes stale and the next writer takes it


def _read(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def keep_foreign(path: Path, before: bytes | None, own: Callable[[dict], bool]) -> None:
    """Raise if the file is not one the tool wrote. The data folder may be one
    that another program uses, with a file of the same name."""
    if before is None or not before.strip():
        return
    try:
        found = json.loads(before.decode("utf-8-sig"))
        ok = isinstance(found, dict) and own(found)
    except (ValueError, RecursionError):
        ok = False
    if not ok:
        raise SaveError(f"Not saved: {path.name} in the data folder is not "
                        "brain-fog-horn's own file, so it is left as it is.")


def _write(path: Path, data: bytes, before: bytes | None, owns) -> None:
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        if before is not None:
            shutil.copymode(path, temp)
        deadline = time.monotonic() + REPLACE_RETRY_S
        while True:
            if not owns():
                raise SaveError("another session took over the file")
            if _read(path) != before:
                raise SaveError("the file changed while saving")
            try:
                os.replace(temp, path)
                return
            except PermissionError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(RETRY_STEP_S)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def _not_saved(path: Path, change, kind: str, doc: Doc | None, why) -> SaveError:
    if doc is None:
        # The change never ran. Run it on a scratch copy to learn the item text.
        doc = parse(TEMPLATES[kind], kind)
        try:
            doc = parse(path.read_bytes().decode("utf-8-sig"), kind)
        except (OSError, UnicodeError):
            pass
        try:
            change(doc)
        except Exception:
            pass  # the save error below matters more
    texts = "; ".join(dict.fromkeys(doc.touched))
    return SaveError(f"Not saved to {path.name} ({why}): {texts}")


def locked_update(path: Path, change: Callable[[Doc], T], kind: str) -> T:
    """Lock, read, apply `change`, and replace the file in one step."""
    doc = None
    try:
        path = Path(path).resolve()  # replace the target of a link, not the link
        path.parent.mkdir(parents=True, exist_ok=True)
        with _locked(path) as owns:
            before = _read(path)
            text = TEMPLATES[kind] if before is None else before.decode("utf-8-sig")
            doc = parse(text, kind)
            result = change(doc)
            new = render(doc)
            if before is None or new != text:
                _write(path, new.encode("utf-8"), before, owns)
            return result
    except (SaveError, OSError, UnicodeError) as error:
        raise _not_saved(path, change, kind, doc, error) from error
