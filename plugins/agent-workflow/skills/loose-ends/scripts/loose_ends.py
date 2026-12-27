#!/usr/bin/env python3
"""Find what an agent left open at the end of its replies, and remember what was closed.

Reads Claude Code and Codex session logs on this computer. `scan` writes nothing.
`close` and `reopen` write one file: closed.json in ~/.local/state/loose-ends
(or LOOSE_ENDS_DIR). No network.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

NOT = r"(?:n't| not)(?: yet| actually)?"
THEM = r"(?:it|both|them|that|this|those|these)"
LEFT = rf"\bi(?:'ve| have|'m| am)? (?:left|leaving) {THEM}(?: (?:alone|as|there|unchanged|for)\b|\s*[.;,]|$)|\bleft {THEM} alone\b"
KINDS = [
    ("waiting", re.compile(r"^⏸")),
    ("unchecked", re.compile(
        rf"\bnot (?:yet )?(?:re-?)?(?:checked|tested|verified|confirmed|proven)\b|\bun(?:tested|verified|checked)\b"
        rf"|\b(?:have|has|did|could|was|were){NOT} (?:re-?)?(?:check|test|verif|confirm|run\b|ran\b|tried\b|try\b|prove)", re.I)),
    ("noticed", re.compile(
        rf"^\W*(?:i )?noticed\b|\bdid{NOT} (?:touch|change|fix)|\bhave{NOT} (?:touched|changed|fixed)|{LEFT}", re.I)),
    ("owed", re.compile(
        rf"\bstill (?:owed|open|needs?|to do|missing|broken|waits|waiting)\b|\b(?:have|has){NOT} (?:been )?(?:done|started|built|filed|committed|updated|added|merged)\b"
        r"|\bdeserves its own issue\b", re.I)),
    ("offered", re.compile(
        r"\bsay (?:go|the word|so if you|so and i)\b|\bif you(?:'d)? (?:want|like)\b|\bwant me to\b|\bshould i\b|\bi can (?:also )?.{3,80}\bif\b", re.I)),
]
# A note that opens its line, or says outright that something was left, is a loose end.
# Anything else that matches KINDS is a passing mention: counted, and listed with --wide.
CLEAR = re.compile(
    rf"^\W*(?:i |also |separately,? )?(?:noticed|not (?:yet )?(?:re-?)?(?:checked|tested|verified|confirmed|done|built|run)"
    rf"|un(?:tested|verified|checked)|still (?:owed|open|to do|needs?)|left open|open items?)\b"
    rf"|\bdid{NOT} (?:touch|change|fix) (?:it|either|them|that|this|any)\b|\bhave{NOT} (?:touched|fixed) (?:it|either|them|that|this|any)\b"
    rf"|{LEFT}"
    r"|\bsay (?:go|the word|so if you|so and i)\b|\bdeserves its own issue\b"
    rf"|\bi have{NOT} (?:been )?(?:done|started|built|filed|checked|tested|verified|run|tried)\b[^.]*\.?$", re.I)
RECAP = re.compile(r"^\W*(?:`?quick[- ]recap`?|[✅⏳🟢🟡🔴])", re.I)
HEADING = re.compile(r"^[^.]{3,60}:$")
NOTHING = re.compile(r"^⏸\s*(?:you:?)?\s*(?:nothing|none)\b", re.I)
STATES = ("fixed", "checked", "filed", "answered", "dropped")
COMMON = set("the a an is are was were it its this that to of in on for and or not did didn't touch noticed still i you "
             "so but be been have haven't has with as at by from".split())
TEXT_MAX, REPLY_MAX = 500, 240


def clean(text):
    text = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text)
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2066-\u2069]", " ", text)).strip()


def cut(text, size):
    return text if len(text) <= size else text[: size - 1].rstrip() + "…"


def words(text):
    return {w for w in re.findall(r"[a-z0-9#/_.'-]*[a-z0-9]", text.lower()) if w not in COMMON}


def leftovers(reply):
    """Yield (kind, text, clear) for each paragraph or bullet that leaves something open."""
    reply = re.sub(r"^[ \t]*(```|~~~).*?(?:^[ \t]*\1[ \t]*$|\Z)", "", reply, flags=re.S | re.M)
    heading = ""
    for line in reply.splitlines():
        if not line.strip() or line.lstrip().startswith(">"):
            continue
        bullet = re.match(r"^\s*(?:[-*+]|\d+[.)])\s+", line)
        text = clean(line[bullet.end():] if bullet else line).replace("**", "").lstrip("# ")
        if not bullet:
            heading = ""
            if HEADING.match(text) and CLEAR.search(text.replace("\u2019", "'")):
                heading = text  # "Not checked:" above a list belongs to every bullet
                continue
        elif heading:
            text = f"{heading} {text}"
        if not text or NOTHING.match(text):
            continue
        # Quoted words are examples or someone else's, so they do not count as a note.
        probe = re.sub(r'"[^"]*"|\u201c[^\u201d]*\u201d', '""', text.replace("\u2019", "'"))
        for kind, pattern in KINDS:
            if pattern.search(probe):
                clear = kind != "waiting" and not RECAP.match(probe) and bool(CLEAR.search(probe))
                yield kind, cut(text, TEXT_MAX), clear
                break


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text") or "" for b in content
                         if isinstance(b, dict) and b.get("type") in ("text", "input_text", "output_text"))
    return ""


def rows(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if '"assistant"' in line or '"user"' in line or '"session_meta"' in line or '"task_started"' in line:
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(row, dict):
                        yield row
    except OSError as error:
        print(f"Skipped a log: {error}", file=sys.stderr)


def claude_messages(path):
    for row in rows(path):
        message = row.get("message")
        if row.get("type") not in ("user", "assistant") or row.get("isSidechain") or row.get("isMeta") \
                or str(row.get("entrypoint")).startswith("sdk") \
                or not isinstance(message, dict):
            continue
        text = text_of(message.get("content"))
        if text.strip():
            yield {"who": row["type"], "text": text, "time": row.get("timestamp") or "", "cwd": row.get("cwd") or "",
                   "branch": row.get("gitBranch") or "", "session": row.get("sessionId") or path.stem, "tool": "claude"}


def codex_messages(path):
    cwd, session, copied = "", path.stem, False
    for row in rows(path):
        body = row.get("payload")
        if not isinstance(body, dict):
            continue
        if row.get("type") == "session_meta":
            cwd, session = body.get("cwd") or cwd, body.get("id") or session
            if body.get("thread_source") == "subagent" or isinstance(body.get("source"), dict) \
                    or body.get("originator") in ("Claude Code", "codex_exec"):
                return  # a helper or script run: its reply went to another agent, not to a person
        elif body.get("type") == "task_started":
            copied = str(body.get("turn_id")).startswith("external-import")  # copied in from another tool's log
        elif not copied and row.get("type") == "response_item" and body.get("type") == "message" \
                and body.get("role") in ("user", "assistant"):
            text = text_of(body.get("content"))
            if text.strip():
                yield {"who": body["role"], "text": text, "time": row.get("timestamp") or "", "cwd": cwd,
                       "branch": "", "session": session, "tool": "codex"}


def typed(text):
    """True for words a person typed, not a hook, notification or injected file."""
    return not re.match(r"\s*(?:<|Another Claude session sent a message|# AGENTS\.md|Caveat:|Base directory for this skill|This session is being continued)", text)


def turns(messages):
    """Yield (last reply of a turn, the person's next message or '')."""
    last, waiting = None, []
    for m in messages:
        if m["who"] == "assistant":
            last = m
            continue
        if last:
            waiting.append(last)
            last = None
        if typed(m["text"]):
            for reply in waiting:
                yield reply, clean(m["text"])
            waiting = []
    for reply in waiting + ([last] if last else []):
        yield reply, ""


def quoted(text, answer):
    """True when the person's next message repeats most of the note, so they already dealt with it."""
    mine = words(text)
    return len(mine) >= 3 and len(mine & words(answer)) / len(mine) >= 0.7


def repo_key(folder):
    """The main .git folder for a path, so worktrees count as one project."""
    path = Path(folder)
    for parent in (path, *path.parents):
        git = parent / ".git"
        try:
            if git.is_dir():
                return str(git.resolve())
            if git.is_file():
                target = git.read_text(encoding="utf-8").partition("gitdir:")[2].strip()
                return str((parent / target.split("/worktrees/")[0]).resolve())
        except OSError:
            break
    return str(path)


def log_files(cutoff):
    home = Path.home()
    claude = Path(os.environ.get("CLAUDE_CONFIG_DIR") or home / ".claude") / "projects"
    codex = Path(os.environ.get("CODEX_HOME") or home / ".codex") / "sessions"
    for root, pattern, reader in ((claude, "*/*.jsonl", claude_messages), (codex, "**/*.jsonl", codex_messages)):
        for path in root.glob(pattern):
            try:
                if path.stat().st_mtime >= cutoff:
                    yield path, reader
            except OSError:
                continue


def collect(days, project=None, session=None):
    cutoff = time.time() - days * 86_400
    since = datetime.fromtimestamp(cutoff, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    wanted, keys, found = project and repo_key(project), {}, {}
    for path, reader in log_files(cutoff):
        for reply, answer in turns(reader(path)):
            if reply["time"] < since or (session and reply["session"] != session):
                continue
            cwd = reply["cwd"]
            key = keys.setdefault(cwd, repo_key(cwd) if cwd else "")
            if wanted and key != wanted:
                continue
            for kind, text, clear in leftovers(reply["text"]):
                plain = " ".join(re.findall(r"\w+", text.lower()))
                ident = hashlib.sha256(f"{key}\n{plain}".encode()).hexdigest()[:8]
                item = {"id": ident, "kind": kind, "date": reply["time"][:10], "time": reply["time"], "text": text,
                        "reply": cut(answer, REPLY_MAX), "clear": clear, "picked_up": quoted(text, answer), "project": key, "folder": cwd, "branch": reply["branch"],
                        "session": reply["session"], "tool": reply["tool"], "seen": 1}
                old = found.get(ident)
                if old:
                    item = item if item["time"] > old["time"] else old
                    item["seen"] = old["seen"] + 1
                found[ident] = item
    return sorted(found.values(), key=lambda i: i["time"], reverse=True)


def record_path():
    return Path(os.environ.get("LOOSE_ENDS_DIR") or Path.home() / ".local" / "state" / "loose-ends") / "closed.json"


def load_record():
    path = record_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    sys.exit(f"Cannot read {path}. Nothing was changed. Fix or move that file, then try again.")


def save_record(data):
    path = record_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    handle, temporary = tempfile.mkstemp(dir=path.parent)  # mkstemp files are readable by the owner only
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(data, out, indent=1, ensure_ascii=False)
    os.replace(temporary, path)


def scan(args):
    record = load_record()
    dropped = [(v["project"], words(v["text"]), v["text"]) for v in record.values() if v["as"] == "dropped"]
    items = [i for i in collect(args.days, None if args.all else args.project, args.session) if i["id"] not in record]
    for item in items:
        mine = words(item["text"])
        for project, theirs, text in dropped:
            if project == item["project"] and mine and len(mine & theirs) / len(mine | theirs) >= 0.6:
                item["like_dropped"] = text
    weaker = sum(not i["clear"] for i in items)
    picked = sum(i["clear"] and i["picked_up"] for i in items)
    if not args.wide:
        items = [i for i in items if i["clear"] and not i["picked_up"]]
    shown = items[: args.limit] if args.limit else items
    if args.json:
        print(json.dumps({"total": len(items), "weaker": weaker, "picked_up": picked, "items": shown}, indent=1, ensure_ascii=False))
        return
    rest = "" if args.wide or not weaker + picked else (
        f"Not listed: {weaker} weaker mention{'' if weaker == 1 else 's'}, {picked} they already picked up. Add --wide to see them.")
    if not items:
        print(f"No loose ends found in the last {args.days} days. {rest}".strip())
        return
    for i in shown:
        name = Path(i["project"]).parent.name if i["project"].endswith(".git") else Path(i["project"]).name
        print(f"{i['id']}  {i['date']}  {i['kind']}  {name}{'@' + i['branch'] if i['branch'] else ''}  "
              f"session {i['session'][:8]}{'  seen ' + str(i['seen']) + ' times' if i['seen'] > 1 else ''}")
        print(f"  left open: {i['text']}")
        print(f"  they said next: {i['reply'] or '(nothing)'}")
        if "like_dropped" in i:
            print(f"  like one they dropped: {i['like_dropped']}")
    print(f"\n{len(items)} found." + (f" {len(items) - len(shown)} more not shown: raise --limit." if len(shown) < len(items) else ""))
    if rest:
        print(rest)


def close(args):
    record = load_record()
    for days in (min(14, args.days), args.days):  # recent logs first: reading all 90 days is slow
        found = {i["id"]: i for i in collect(days)}
        missing = [i for i in args.ids if i not in found and i not in record]
        if not missing:
            break
    if missing:
        sys.exit(f"No loose end with id {', '.join(missing)} in the last {args.days} days. Nothing was changed.")
    for ident in args.ids:
        source = found.get(ident) or record[ident]
        record[ident] = {"as": args.state, "date": datetime.now().strftime("%Y-%m-%d"), "note": clean(args.note),
                         "text": source["text"], "project": source["project"]}
    save_record(record)
    print(f"Closed as {args.state}: {', '.join(args.ids)}")


def reopen(args):
    record = load_record()
    if args.id not in record:
        sys.exit(f"{args.id} is not closed. Nothing was changed.")
    del record[args.id]
    save_record(record)
    print(f"Reopened: {args.id}")


def closed(_args):
    record = load_record()
    for ident, v in sorted(record.items(), key=lambda kv: kv[1]["date"], reverse=True):
        print(f"{ident}  {v['date']}  {v['as']}{' (' + v['note'] + ')' if v['note'] else ''}  {v['text']}")
    if not record:
        print("Nothing closed yet.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("scan", help="list what was left open, newest first")
    p.add_argument("--days", type=int, default=14)
    p.add_argument("--project", default=os.getcwd(), help="a folder in the project (default: here); covers its git worktrees")
    p.add_argument("--all", action="store_true", help="every project")
    p.add_argument("--session", help="only this session id")
    p.add_argument("--wide", action="store_true", help="also passing mentions, and notes the person already picked up")
    p.add_argument("--limit", type=int, default=40, help="0 shows all")
    p.add_argument("--json", action="store_true")
    p.set_defaults(run=scan)
    p = commands.add_parser("close", help="record that items are settled")
    p.add_argument("ids", nargs="+")
    p.add_argument("--as", dest="state", choices=STATES, required=True)
    p.add_argument("--note", default="", help="for example the issue or commit")
    p.add_argument("--days", type=int, default=90)
    p.set_defaults(run=close)
    p = commands.add_parser("reopen", help="undo a close")
    p.add_argument("id")
    p.set_defaults(run=reopen)
    commands.add_parser("closed", help="list what was settled").set_defaults(run=closed)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
