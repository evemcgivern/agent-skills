"""Read recent Claude Code and Codex session logs. Never writes.

A log that cannot be understood is listed as unreadable, and the others still show.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

# Internal format, may change. Neither tool documents these files.
# Checked 2026-12-05 against the versions named below.
FIELDS = {
    "claude": {  # Claude Code 2.1.336 and 2.1.337
        "files": "*/*.jsonl",  # deeper files belong to subagents
        "entry": "entrypoint", "headless": ("sdk-cli", "sdk-py"),
        "meta": "isMeta", "call": "tool_use", "call_id": "id", "name": "name",
        "input": "input", "result": "tool_result", "result_id": "tool_use_id",
        "asks": ("AskUserQuestion", "ExitPlanMode"), "questions": "questions",
        "question": "question", "interrupted": "[Request interrupted",
        # Typed commands that Claude Code runs itself. A skill command starts
        # with "<command-message>" and is not in this list.
        "local": ("<command-name>", "<local-command-", "<bash-"),
        "type": "type", "time": "timestamp", "id": "sessionId", "cwd": "cwd",
        "title_type": "ai-title", "title": "aiTitle",
        "stub_type": "continued-in",  # a log with no turns that points elsewhere
        "stops": ("end_turn", "tool_use", "stop_sequence", "max_tokens",
                  "pause_turn", "refusal", None),
        "turn_types": ("user", "assistant"), "message": "message",
        "content": "content", "stop": "stop_reason", "finished": "end_turn",
        "part_type": "type", "reply_part": "text", "text": "text",
    },
    "codex": {  # Codex 0.172.0
        "files": "**/*.jsonl",
        "type": "type", "time": "timestamp", "payload": "payload",
        "meta_type": "session_meta", "id": "id", "cwd": "cwd",
        # Threads that no person talks to.
        "source": "thread_source", "skipped": ("subagent", "security_scan"),
        "item_type": "response_item", "message_type": "message", "role": "role",
        "content": "content", "part_type": "type", "ask_part": "input_text",
        "reply_part": "output_text", "text": "text",
        "event_type": "event_msg", "started": "task_started",
        "complete": "task_complete", "aborted": "turn_aborted",
        "skip_topic": ("# AGENTS.md", "<"),
        # Runs started by a script or by another agent.
        "automated": {"source": "exec", "originator": "Claude Code"},
        "call": "function_call", "output_type": "function_call_output",
        "call_id": "call_id", "name": "name", "arguments": "arguments",
        "output": "output", "accepted": "accepted",
        "ask": "request_user_input", "ask_async": "request_user_input_async",
        "answer": "<send_user_message_question_reply",
        "questions": "questions", "question": ("question", "title"),
    },
}
CLAUDE_TAIL = 1024 * 1024
CLAUDE_BACK = 16 * 1024 * 1024  # furthest from the end to look for a turn
CODEX_HEAD = CODEX_TAIL = 256 * 1024
CODEX_BACK = 16 * 1024 * 1024  # widest tail, for a very large last record
STALE_S = 2 * 3600
TOPIC_CHARS = 60
NEEDS_CHARS = 120
BROKEN = "could not read (format may have changed)"

_NEEDS_LINE = re.compile(r"^[ \t>*_#-]*Needs you[*_]*:[*_]*[ \t]*(.*\S)", re.M | re.I)
# Not after an abbreviation: "e.g.", "vs.", "Dr.", "no. 12", "etc. before".
_SENTENCE_END = re.compile(
    r"(?<=[.!?])(?<!\.[A-Za-z]\.)(?<!\bvs\.)(?<!\bDr\.)(?<!\bMr\.)(?<!\bMs\.)(?<!\bMrs\.)"
    r"(?!(?<=\b[Nn]o\.)\s+\d)(?!(?<=\bapprox\.)\s+\d)(?!(?<=\betc\.)\s+[a-z0-9])\s+")
# Lines that may follow a question: status lines, rules, options, quotes.
_AFTER = re.compile(r"[^\w\s]|\d+[.)]\s|[A-Za-z][.)]\s|Status\b")
AFTER_LINES = 10
_TURN_LINE = re.compile(rb'"type":\s*"(?:user|assistant|ai-title)"')  # parse no others
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]+")
_TICKS = re.compile(r"`+")
# Quote and shell characters. A session topic or folder name can be anyone's
# text, and the agent may type it into a command.
_MARKS = str.maketrans("", "", "'\"`$\\\u2018\u2019\u201a\u201b")


@dataclass
class SessionInfo:
    tool: str  # "claude" or "codex"
    session_id: str
    cwd: str
    topic: str
    last_at: float
    last_assistant: str
    state: str  # "working", "waiting-you", "idle" or "stalled" (no end of turn)
    needs: str
    may_be_stale: bool
    readable: bool
    # Last turn activity. System records move last_at but not this.
    acted_at: float = 0.0
    # The question before it is cut, to compare two questions. Never shown.
    full: str = ""


def log_roots() -> dict[str, Path]:
    claude = os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude"
    codex = os.environ.get("CODEX_HOME") or "~/.codex"
    return {"claude": Path(claude).expanduser() / "projects",
            "codex": Path(codex).expanduser() / "sessions"}


def _clean(text: str) -> str:
    """One line, with no terminal control codes."""
    return " ".join(_CONTROL.sub(" ", text).split())


def safe_topic(text: str) -> str:
    return " ".join(text.translate(_MARKS).split())


HOME = "Home"


def is_home(folder) -> bool:
    """True for the user's home folder."""
    try:
        return bool(folder) and os.path.normpath(str(folder)) == os.path.normpath(
            os.path.expanduser("~"))
    except (OSError, ValueError):
        return False


def folder_label(cwd: str) -> str:
    """The project name of a working folder: its last name. The home folder is
    "Home", not the name of the user's account."""
    return HOME if is_home(cwd) else safe_topic(Path(cwd).name)


def project_label(name: str) -> str:
    """A stored project name as it is shown. Files that were saved before this
    keep the account name for the home folder. It is shown as "Home". Nothing is
    rewritten."""
    try:
        account = Path(os.path.expanduser("~")).name
    except (OSError, ValueError):
        return name
    return HOME if name and account and name.casefold() == account.casefold() else name


def _clip(text: str, limit: int) -> str:
    """At most `limit` characters. A cut ends at a whole word and shows "…"."""
    if len(text) <= limit:
        return text
    head, space, _ = text[:limit].rpartition(" ")
    if len(head) < limit // 2:  # one very long word: cut inside it
        return text[:limit - 1] + "…"
    return head.rstrip(" ,;:.(-") + "…"


def _unquote(text: str) -> str:
    """No Markdown backticks around the whole text, and none without a partner.
    Code spans inside the text stay."""
    runs = list(_TICKS.finditer(text))
    paired = []  # (opening, closing)
    at = 0
    while at < len(runs):
        close = next((j for j in range(at + 1, len(runs))
                      if runs[j].group() == runs[at].group()), None)
        if close is not None:
            paired.append((runs[at], runs[close]))
        at = at + 1 if close is None else close + 1
    kept = {run.start() for pair in paired
            if not (pair[0].start() == 0 and pair[1].end() == len(text))
            for run in pair}
    return _TICKS.sub(lambda m: m.group() if m.start() in kept else "", text).strip()


def _needs(reply: str, limit: int = NEEDS_CHARS) -> str:
    """What the reply asks for, or "". A "Needs you:" line wins. Else a question
    in the last two sentences of the last line, not counting lines in _AFTER."""
    asked = _NEEDS_LINE.findall(reply)
    if asked:
        found = asked[-1].rstrip("*_ ")
        if found.rstrip(".").lower() in ("nothing", "none"):
            return ""
        return _unquote(_clip(_clean(found), limit))
    skipped = 0
    for line in reversed(reply.splitlines()):
        line = line.strip()
        for sentence in reversed(_SENTENCE_END.split(line)[-2:]):
            if sentence.rstrip(" *_\"')`").endswith("?"):
                return _unquote(_clip(_clean(sentence), limit))
        if line:
            skipped += 1
            if not _AFTER.match(line) or skipped > AFTER_LINES:
                break
    return ""


def _records(data: bytes) -> list[dict]:
    found = []
    for line in data.split(b"\n"):
        try:
            record = json.loads(line.decode("utf-8", "replace"))
        except (ValueError, RecursionError):
            continue
        if isinstance(record, dict):
            found.append(record)
    return found


def _tail(handle, limit: int) -> list[dict]:
    size = handle.seek(0, os.SEEK_END)
    handle.seek(max(0, size - limit))
    data = handle.read(min(size, limit))
    if size > limit:
        data = data.partition(b"\n")[2]  # the first line is cut in half
    return _records(data)


def _last_time(records: list[dict], key: str) -> float:
    for record in reversed(records):
        try:
            # Python 3.9 does not read a "Z" suffix.
            return datetime.fromisoformat(record[key].replace("Z", "+00:00")).timestamp()
        except (KeyError, AttributeError, ValueError):
            continue
    raise KeyError(key)


def _acted(records: list[dict], key: str, otherwise: float) -> float:
    try:
        return _last_time(records, key)
    except KeyError:
        return otherwise


def _joined(content: list, f: dict, part: str) -> str:
    return "\n".join(item[f["text"]] for item in content
                     if item.get(f["part_type"]) == part)


def _info(tool, session_id, cwd, topic, last_at, reply, state, question,
          now, acted_at) -> SessionInfo:
    """`question` is a question-tool call that has no answer yet, or ""."""
    if not isinstance(session_id, str) or not isinstance(cwd, str):
        raise TypeError("session id or folder is not text")
    now = time.time() if now is None else now
    if question:
        state, needs = "waiting-you", _unquote(_clip(_clean(question), NEEDS_CHARS))
        full = _unquote(_clean(question))
    elif state == "waiting-you":
        needs, full = _needs(reply), _needs(reply, len(reply) + 1)
    else:
        needs = full = ""
    topic = safe_topic(_clean(topic)) or folder_label(cwd)
    return SessionInfo(tool, session_id, cwd, topic, last_at, reply, state, needs, now - last_at > STALE_S, True, acted_at, full)


def _unreadable(tool: str, path: Path, now: float | None) -> SessionInfo:
    now = time.time() if now is None else now
    try:
        last_at = path.stat().st_mtime
    except OSError:
        last_at = now
    return SessionInfo(tool, path.stem, "", safe_topic(_clean(path.parent.name)), last_at, "",
                       "idle", BROKEN, now - last_at > STALE_S, False, last_at)


def start_folder(root: Path, session_id: str) -> str | None:
    """The first folder a Claude Code log records that matches the name it is
    filed under, else None. `session_id` must be a checked id."""
    f = FIELDS["claude"]

    def filed(folder: str) -> str:  # how Claude Code names a log's folder
        return re.sub(r"[^A-Za-z0-9]", "-", folder)

    try:
        for path in root.glob(f"*/{session_id}.jsonl"):
            with open(path, "rb") as handle:
                for line in handle:
                    for record in _records(line):
                        folder = record.get(f["cwd"])
                        if isinstance(folder, str) and filed(folder) == path.parent.name:
                            return folder
    except OSError:
        pass
    return None


def _blocks(content) -> list[dict]:
    return content if isinstance(content, list) else []


def _said(record: dict, f: dict) -> str:
    content = record[f["message"]][f["content"]]
    return content if isinstance(content, str) else _joined(content, f, f["reply_part"])


def _claude_question(turns: list[dict], f: dict) -> str:
    pending = {}
    for record in turns:
        for block in _blocks(record[f["message"]][f["content"]]):
            kind = block.get(f["part_type"])
            if kind == f["call"] and block.get(f["name"]) in f["asks"]:
                asked = (block.get(f["input"]) or {}).get(f["questions"])
                if block[f["name"]] == "ExitPlanMode":
                    text = "approve the plan"
                else:
                    text = asked[0].get(f["question"]) if asked else ""
                pending[block[f["call_id"]]] = text or "answer a question"
            elif kind == f["result"]:
                pending.pop(block.get(f["result_id"]), None)
    return list(pending.values())[-1] if pending else ""


def _earlier_turns(path: Path, f: dict) -> list[dict]:
    """Turn and title records, read backward in chunks for when the tail holds no
    turn. Reads one chunk more than the first turn found, for context."""
    wanted = (*f["turn_types"], f["title_type"])
    found, carry = [], b""
    with open(path, "rb") as handle:
        end = handle.seek(0, os.SEEK_END)
        limit = max(0, end - CLAUDE_BACK)
        while end > limit:
            start = max(limit, end - CLAUDE_TAIL)
            handle.seek(start)
            lines = (handle.read(end - start) + carry).split(b"\n")
            carry = lines.pop(0) if start else b""  # may begin in an earlier chunk
            had = any(r[f["type"]] in f["turn_types"] for r in found)
            found = [r for line in lines if _TURN_LINE.search(line)
                     for r in _records(line) if r.get(f["type"]) in wanted] + found
            if had:
                break
            end = start
    return found


def _only_metadata(path: Path, f: dict) -> bool:
    """True if the whole file has records, but no turn and no message. Renamed
    turn types keep their message key, so they do not pass."""
    found = False
    with open(path, "rb") as handle:
        for line in handle:  # stop early: a real log can be hundreds of MB
            for record in _records(line):
                if record.get(f["type"]) in f["turn_types"] or f["message"] in record:
                    return False
                found = True
    return found


def _claude(path: Path, now: float | None) -> SessionInfo | None:
    """None for a headless session or a stub."""
    f = FIELDS["claude"]
    with open(path, "rb") as handle:
        records = _tail(handle, CLAUDE_TAIL)
    if not any(r.get(f["type"]) in f["turn_types"] for r in records):
        records = _earlier_turns(path, f) + records
    entry = next((r[f["entry"]] for r in reversed(records) if f["entry"] in r), None)
    if entry in f["headless"]:
        return None
    newest = {key: next((r[f[key]] for r in reversed(records) if f[key] in r), None)
              for key in ("id", "cwd")}
    title = next((r[f["title"]] for r in reversed(records)
                  if r.get(f["type"]) == f["title_type"]), "")
    turns = [r for r in records if r.get(f["type"]) in f["turn_types"]]
    if not turns and (any(r.get(f["type"]) == f["stub_type"] for r in records)
                      or _only_metadata(path, f)):
        return None
    turns[-1][f["message"]][f["content"]]  # a renamed key must not pass silently
    real = [r for r in turns if not (r[f["type"]] == "user" and (
        r.get(f["meta"]) or _said(r, f).startswith(f["local"])))]
    state = "idle"  # only local commands, or interrupted
    unknown = False  # a stop value that this reader does not know
    if real:
        last = real[-1]
        if last[f["type"]] == "assistant":
            done = last[f["message"]][f["stop"]] == f["finished"]
            state = "waiting-you" if done else "working"
            unknown = last[f["message"]][f["stop"]] not in f["stops"]
        elif not _said(last, f).startswith(f["interrupted"]):
            state = "working"
    reply = ""
    for record in reversed(turns):
        if record[f["type"]] != "assistant":
            continue
        content = record[f["message"]][f["content"]]
        reply = _joined(content, f, f["reply_part"])
        if reply:
            break
    last_at = _last_time(records, f["time"])
    info = _info("claude", newest["id"], newest["cwd"], title, last_at, reply,
                 state, _claude_question(real, f), now,
                 _acted(real, f["time"], last_at))
    # "working" after an unknown stop value, and quiet: the state is not known.
    if unknown and info.state == "working" and info.may_be_stale:
        raise ValueError("unknown stop value")
    return info


def _codex_step(record: dict, pending: dict, f: dict) -> None:
    """Apply one record to the open questions: call id -> (tool name, question)."""
    payload = record.get(f["payload"]) or {}
    kind = payload.get(f["type"])
    if kind == f["call"] and payload.get(f["name"]) in (f["ask"], f["ask_async"]):
        try:
            first = json.loads(payload[f["arguments"]])[f["questions"]][0]
            text = next((first[k] for k in f["question"] if first.get(k)), "")
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            text = ""
        pending[payload[f["call_id"]]] = (payload[f["name"]], text or "answer a question")
    elif kind == f["output_type"] and payload.get(f["call_id"]) in pending:
        # An async question returns "accepted" at once and is still open.
        try:
            still_open = (pending[payload[f["call_id"]]][0] == f["ask_async"] and
                          json.loads(payload[f["output"]])[f["accepted"]])
        except (ValueError, KeyError, TypeError):
            still_open = False
        if not still_open:
            del pending[payload[f["call_id"]]]
    elif kind == f["aborted"]:
        pending.clear()
    elif kind == f["message_type"] and payload.get(f["role"]) == "user":
        text = _joined(payload[f["content"]], f, f["ask_part"]).strip()
        if text.startswith(f["answer"]) or not text.startswith(f["skip_topic"]):
            pending.clear()


def _matching(data: bytes, needles: list[bytes], start: int = 0):
    """(offset, record), in file order, for each line from `start` that holds one
    of the needles. `bytes.find` is much faster than a regex or `mmap` here."""
    lines = {}  # offset where the line starts -> where it ends
    for needle in needles:
        at = data.find(needle, start)
        while at >= 0:
            end = data.find(b"\n", at)
            end = len(data) if end < 0 else end
            lines[data.rfind(b"\n", 0, at) + 1] = end
            at = data.find(needle, end)
    for begin in sorted(lines):
        for record in _records(data[begin:lines[begin]]):
            yield begin, record


def _open_question(data: bytes, f: dict) -> str:
    ask = b'"' + f["ask"].encode()  # the quote leaves out most plain mentions
    calls = {}  # call id -> offset of the line
    for offset, record in _matching(data, [ask]):
        found = {}
        _codex_step(record, found, f)
        for call_id in found:
            calls[call_id] = offset
    if not calls:
        return ""
    # Only lines that can open or close a question are parsed.
    # A fixed list: one search for each call id would be slow.
    needles = [ask, f["aborted"].encode(), b'"user"', f["output_type"].encode()]
    pending = {}
    for _, record in _matching(data, needles, min(calls.values())):
        _codex_step(record, pending, f)
    return list(pending.values())[-1][1] if pending else ""


def _codex_question(handle, f: dict) -> tuple[str, bool]:
    """An unanswered question anywhere in the log, and whether any turn start is
    recorded. Codex can keep working after an async question, so the tail is not
    enough."""
    handle.seek(0)
    data = handle.read()
    return _open_question(data, f), f'"{f["started"]}"'.encode() in data


def _codex_acted(record: dict, f: dict) -> bool:
    """True for a turn event, a reply, a tool call or a message from a person."""
    payload = record.get(f["payload"]) or {}
    kind = payload.get(f["type"])
    if record.get(f["type"]) == f["event_type"]:
        return kind in (f["started"], f["complete"], f["aborted"])
    if kind != f["message_type"]:
        return kind in (f["call"], f["output_type"])
    if payload.get(f["role"]) == "assistant":
        return True
    if payload.get(f["role"]) != "user":
        return False
    text = _joined(payload[f["content"]], f, f["ask_part"]).strip()
    return text.startswith(f["answer"]) or not text.startswith(f["skip_topic"])


def _codex(path: Path, now: float | None) -> SessionInfo | None:
    """None for a subagent, an automated run or a stub."""
    f = FIELDS["codex"]
    with open(path, "rb") as handle:
        first = _records(handle.readline())[0]
        if first[f["type"]] != f["meta_type"]:
            raise KeyError(f["meta_type"])
        meta = first[f["payload"]]
        if meta.get(f["source"]) in f["skipped"] or any(
                meta.get(key) == value for key, value in f["automated"].items()):
            return None
        handle.seek(0)
        head = _records(handle.read(CODEX_HEAD))
        limit = CODEX_TAIL
        tail = _tail(handle, limit)
        # A very large last record leaves no whole line in the tail.
        while (limit < min(CODEX_BACK, handle.seek(0, os.SEEK_END))
               and not any(f["time"] in r for r in tail)):
            limit *= 4
            tail = _tail(handle, limit)
        handle.seek(0)
        # A stub holds nothing but its first line.
        if (handle.seek(0, os.SEEK_END) <= CODEX_HEAD
                and all(r.get(f["type"]) == f["meta_type"] for r in head)):
            return None
        question, started = _codex_question(handle, f)

    def messages(records, role):
        for record in records:
            if record.get(f["type"]) != f["item_type"]:
                continue
            payload = record[f["payload"]]
            if (payload.get(f["type"]) == f["message_type"]
                    and payload.get(f["role"]) == role):
                yield payload[f["content"]]

    topic = ""
    for content in messages(head, "user"):
        text = _joined(content, f, f["ask_part"]).strip()
        if text and not text.startswith(f["skip_topic"]):
            topic = _clip(_clean(text), TOPIC_CHARS)
            break
    reply = next((text for content in messages(reversed(tail), "assistant")
                  if (text := _joined(content, f, f["reply_part"]))), "")
    # "task_started" is often before the tail, so no event means still working.
    states = {f["started"]: "working", f["complete"]: "waiting-you", f["aborted"]: "idle"}
    state = "working"
    for record in tail:
        if record.get(f["type"]) == f["event_type"]:
            state = states.get(record[f["payload"]].get(f["type"]), state)
    last_at = _last_time(tail, f["time"])
    acted = [r for r in tail if _codex_acted(r, f)]
    info = _info("codex", meta[f["id"]], meta[f["cwd"]], topic, last_at, reply,
                 state, question, now, _acted(acted, f["time"], last_at))
    # A running turn writes often. Quiet with no end event: it crashed or was
    # left. With no turn start anywhere, the format is not the one known here.
    if info.state == "working" and info.may_be_stale:
        if not started:
            raise ValueError("no turn events")
        info.state = "stalled"
    return info


_READERS = {"claude": _claude, "codex": _codex}


def _read(tool: str, path: Path, now: float | None) -> SessionInfo | None:
    try:
        return _READERS[tool](path, now)
    except Exception:  # any surprise in one log must not hide the others
        return _unreadable(tool, path, now)


def read_claude(path: Path, now: float | None = None) -> SessionInfo | None:
    return _read("claude", path, now)


def read_codex(path: Path, now: float | None = None) -> SessionInfo | None:
    return _read("codex", path, now)


RECENT_MESSAGES = 8
RECENT_MESSAGE_CHARS = 700
RECENT_TOTAL_CHARS = 4000
_SESSION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")
_ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")  # a color code is not text


def recent_messages(tool: str, session_id: str, roots: dict[str, Path] | None = None
                    ) -> list[tuple[str, str]]:
    """The last few things a person and the assistant said in one session, oldest
    first, as (role, one line of text). Tool calls and results are left out.
    [] if the log is not found or not understood. Never writes."""
    if tool not in FIELDS or not _SESSION_ID.fullmatch(session_id or ""):
        return []
    f = FIELDS[tool]
    root = (roots or log_roots())[tool]
    pattern = f"*/{session_id}.jsonl" if tool == "claude" else f"**/*{session_id}*.jsonl"
    try:
        path = next(iter(sorted(root.glob(pattern))), None)
        if path is None:
            return []
        with open(path, "rb") as handle:
            records = _tail(handle, CLAUDE_TAIL)
    except OSError:
        return []
    found = []
    for record in records:
        try:
            if tool == "claude":
                if record.get(f["type"]) not in f["turn_types"] or record.get(f["meta"]):
                    continue
                role, text = record[f["type"]], _said(record, f)
                skip = ("<", f["interrupted"])
            else:
                if record.get(f["type"]) != f["item_type"]:
                    continue
                payload = record[f["payload"]]
                role = payload.get(f["role"])
                if payload.get(f["type"]) != f["message_type"] or role not in ("user", "assistant"):
                    continue
                text = _joined(payload[f["content"]], f,
                               f["ask_part"] if role == "user" else f["reply_part"])
                skip = f["skip_topic"]
        except (KeyError, TypeError, AttributeError):
            continue
        text = _clean(_ANSI.sub("", text))
        if text and not (role == "user" and text.startswith(skip)):
            found.append((role, _clip(text, RECENT_MESSAGE_CHARS)))
    found = found[-RECENT_MESSAGES:]
    while found and sum(len(text) for _, text in found) > RECENT_TOTAL_CHARS:
        found.pop(0)
    return found


START_HEAD = 64 * 1024


def started_at(tool: str, session_id: str, roots: dict[str, Path] | None = None
               ) -> float | None:
    """When the log of one session first records a time, else None. It reads the
    first 64 KB only, and never writes."""
    if tool not in FIELDS or not _SESSION_ID.fullmatch(session_id or ""):
        return None
    key = FIELDS[tool]["time"]
    root = (roots or log_roots())[tool]
    pattern = f"*/{session_id}.jsonl" if tool == "claude" else f"**/*{session_id}*.jsonl"
    try:
        path = next(iter(sorted(root.glob(pattern))), None)
        if path is None:
            return None
        with open(path, "rb") as handle:
            data = handle.read(START_HEAD)
    except OSError:
        return None
    if len(data) == START_HEAD:
        data = data.rpartition(b"\n")[0]  # the last line is cut in half
    for record in _records(data):
        try:
            return datetime.fromisoformat(record[key].replace("Z", "+00:00")).timestamp()
        except (KeyError, AttributeError, ValueError, TypeError):
            continue
    return None


def scan_sessions(roots: dict[str, Path], since_hours: float = 24,
                  now: float | None = None) -> list[SessionInfo]:
    """Sessions whose log changed within `since_hours`, newest first."""
    now = time.time() if now is None else now
    found = []
    for tool, root in roots.items():
        for path in root.glob(FIELDS[tool]["files"]):
            try:
                if now - path.stat().st_mtime > since_hours * 3600:
                    continue
            except OSError:
                continue  # removed while scanning
            info = _read(tool, path, now)
            if info:
                found.append(info)
    return sorted(found, key=lambda info: info.last_at, reverse=True)
