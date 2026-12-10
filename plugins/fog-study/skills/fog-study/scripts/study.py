"""The fog-study commands: cut a document into pieces and tick them off.

Every word from the user or the document comes after `--`, and is data.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import outline  # noqa: E402
import store  # noqa: E402
import wordtext  # noqa: E402

PATH_SHOWN = 4096
NO_SITTING = "No study sitting is open."
IDLE = "The study sitting closed after 60 idle minutes. Your ticks are saved."
NOT_CUT = "No pieces are saved for this document. Cut it first."
DONE = ("That is about 65% of the pieces planned for this sitting. "
        "That counts as done. Stop here, or go on?")


class Problem(Exception):
    """One line for the user. Nothing more was done."""


def shown(path: object) -> str:
    return outline.clean(str(path), PATH_SHOWN)


def locate(value: str, pasted: bool) -> tuple[str, str, Path | None]:
    """A document's key, title and, unless it was pasted, path."""
    if pasted:
        title = outline.clean(value, outline.TITLE_MAX)
        if not title:
            raise Problem("The title is empty.")
        return store.doc_key(title=title), title, None
    try:
        path = store.resolve(value)
    except (OSError, RuntimeError):
        raise Problem(f"Cannot read: {shown(value)}") from None
    return (store.doc_key(path=path),
            outline.clean(path.name, outline.TITLE_MAX), path)


def fingerprint(path: Path) -> str:
    try:
        return store.fingerprint(path)
    except OSError:
        raise Problem(f"Cannot read: {shown(path)}") from None


def load(path: Path, kind):
    """A Doc or Sitting from its file, None if there is no file."""
    data = store.read(path)
    if data is None:
        return None
    try:
        return kind.from_json(data)
    except ValueError:
        raise store.NotSaved("not a fog-study file", path) from None


def drop(path: Path) -> None:
    store.read(path)  # remove() takes whatever is there
    try:
        store.remove(path)
    except OSError as error:
        raise store.NotSaved(error.strerror, path) from error


def sitting_file() -> Path:
    return store.data_dir(create=False) / store.SITTING


def sitting_on(key: str) -> outline.Sitting | None:
    """The sitting, if the one on file is for this document."""
    try:
        sitting = load(sitting_file(), outline.Sitting)
    except store.NotSaved:
        return None
    return sitting if sitting is not None and sitting.doc == key else None


def saved_doc(key: str) -> outline.Doc | None:
    return load(store.doc_file(key), outline.Doc)


def save_doc(key: str, doc: outline.Doc) -> None:
    store.write(store.doc_file(key), doc.to_json())


def save_sitting(sitting: outline.Sitting) -> None:
    store.write(sitting_file(), sitting.to_json())


def find_elsewhere(path: Path,
                   mark: str | None) -> tuple[str, outline.Doc] | None:
    """Saved progress for this file under another name: the same file whatever
    its bytes, or else one with these bytes whose old path is gone. Where the
    old path is still another file, this one is a copy."""
    gone = None
    for key, data in store.all_docs():
        try:
            doc = outline.Doc.from_json(data)
        except ValueError:
            continue
        if doc.kind != "file" or not doc.path:
            continue
        try:
            if os.path.samefile(doc.path, path) and (  # as in another case
                    # A link put there since, to the file or to a folder
                    # above it, may lead to another document.
                    os.path.realpath(doc.path) == doc.path
                    or (mark is not None and doc.fingerprint == mark)):
                return key, doc
        except (FileNotFoundError, NotADirectoryError):
            if mark is not None and doc.fingerprint == mark:
                gone = gone or (key, doc)
        except (OSError, ValueError):
            pass  # cannot tell, so leave it where it is
    return gone


def recall(key: str, title: str, path: Path | None,
           mark: str | None = None) -> tuple[outline.Doc | None, str | None]:
    """The saved document, or None. If it was under another name, bring it under
    this key and return the old path too."""
    doc = saved_doc(key)
    if doc is not None or path is None:
        return doc, None
    if mark is None:
        try:
            mark = store.fingerprint(path)
        except (OSError, store.NotFound, store.NotAFile):
            pass  # without the bytes, only the same file can be found
    found = find_elsewhere(path, mark)
    if found is None:
        return None, None
    old_key, doc = found
    old_path = doc.path
    doc.path, doc.title = str(path), title
    save_doc(key, doc)
    drop(store.doc_file(old_key))
    if sitting := sitting_on(old_key):
        sitting.doc = key
        save_sitting(sitting)
    return doc, old_path


def file_line(doc: outline.Doc) -> list[str]:
    # A new session has only the printed lines, so name the file to read.
    return [f"File: {shown(doc.path)}"] if doc.kind == "file" and doc.path else []


def piece(doc: outline.Doc, current: int) -> list[str]:
    return [*outline.window(doc, current), "",
            *outline.piece_lines(doc, current), *file_line(doc)]


def stopped(doc: outline.Doc) -> str:
    return (f"Stopped. Ticked: {len(doc.ticked)} of {len(doc.pieces)}."
            " Your place is saved.")


def check(args: argparse.Namespace) -> list[str]:
    key, title, path = locate(args.source, args.pasted)
    mark = None if path is None else fingerprint(path)
    doc, old_path = recall(key, title, path, mark)
    status, moved_from = "same", None
    if doc is None:
        status = "new"
    elif path is not None and doc.fingerprint != mark:
        status = "changed"
    elif old_path is not None:
        status, moved_from = "moved", shown(old_path)
    ticked, total, best = (
        (0, 0, 0) if doc is None
        else (len(doc.ticked), len(doc.pieces), outline.recommended(doc)))
    if args.json:
        return [json.dumps({
            "status": status, "ticked": ticked, "total": total,
            "recommended": best, "moved_from": moved_from})]
    if status == "new":
        return ["No saved progress for this document."]
    if status == "changed":
        return ["This file has changed since it was cut into pieces."]
    found_line = [f"Found your progress from {moved_from}."] if moved_from else []
    return [*found_line, f"Saved progress: {ticked} of {total} ticked.",
            f"Recommended for this sitting: {best}."]


def cut(args: argparse.Namespace) -> list[str]:
    source, *words = args.values
    key, title, path = locate(source, args.pasted)
    pieces = [
        outline.Piece(outline.clean(heading, outline.HEADING_MAX),
                      outline.clean(start, outline.START_MAX))
        for heading, start in zip(words[::2], words[1::2])]
    mark = None if path is None else fingerprint(path)
    old, _ = recall(key, title, path, mark)
    doc = outline.Doc(
        "pasted" if path is None else "file", title,
        None if path is None else str(path), mark, pieces,
        outline.carry_ticks(old, pieces))
    if old is not None:
        doc.picture, doc.picture_of = old.picture, old.picture_of
    save_doc(key, doc)
    if sitting_on(key):
        drop(sitting_file())  # its piece numbers belong to the old pieces
    return [f"Saved {len(pieces)} pieces.",
            f"Recommended for this sitting: {outline.recommended(doc)}."]


def keep(args: argparse.Namespace) -> list[str]:
    key, title, path = locate(args.source, False)
    doc, _ = recall(key, title, path)
    if doc is None:
        raise Problem(NOT_CUT)
    doc.fingerprint = fingerprint(path)
    save_doc(key, doc)
    return ["Kept the old pieces."]


def sit(args: argparse.Namespace) -> list[str]:
    key, title, path = locate(args.source, args.pasted)
    doc, _ = recall(key, title, path)
    if doc is None:
        raise Problem(NOT_CUT)
    if not outline.unticked(doc):
        return [f"All {len(doc.pieces)} pieces are ticked."]
    try:
        planned = outline.plan(doc, int(args.plan))
    except ValueError:
        raise Problem("Plan must be a whole number from 1 to"
                      f" {len(outline.unticked(doc))}.") from None
    save_sitting(outline.Sitting(
        key, planned, set(), planned[0], False, time.time()))
    return piece(doc, planned[0])


def sitting_doc(sitting: outline.Sitting) -> outline.Doc | None:
    # The name goes into a file path, so it must look like one of ours.
    if not re.fullmatch(r"[0-9a-f]{16}", sitting.doc):
        return None
    return saved_doc(sitting.doc)


def close_idle(sitting: outline.Sitting, command: str, now: float) -> list[str]:
    """Close a sitting left too long. A late "finished" still ticks the piece
    that was shown."""
    try:
        doc = sitting_doc(sitting)
    except store.NotSaved:
        if command == "finished":
            raise
        doc = None
    lines = []
    current = sitting.current
    if (command == "finished" and now - sitting.last_active > outline.IDLE_S
            and doc is not None and not sitting.unshown
            and current is not None and current < len(doc.pieces)
            and current not in doc.ticked):
        doc.ticked.add(current)
        save_doc(sitting.doc, doc)
        lines.append(f"Ticked: {doc.pieces[current].heading}.")
    drop(sitting_file())
    return [*lines, IDLE, *(file_line(doc) if doc else [])]


def turn(args: argparse.Namespace) -> list[str]:
    """finished, skip, where and stop: the commands that need an open sitting."""
    sitting = load(sitting_file(), outline.Sitting)
    if sitting is None:
        return [NO_SITTING]
    now = time.time()
    if not outline.is_open(sitting, now):
        return close_idle(sitting, args.command, now)
    doc = sitting_doc(sitting)
    if doc is None:
        drop(sitting_file())
        return [NO_SITTING]
    if args.command == "stop":
        drop(sitting_file())
        return [stopped(doc)]

    # The file may have been edited by hand: keep to the pieces there are.
    count = len(doc.pieces)
    sitting.planned = [i for i in sitting.planned if i < count]
    sitting.last_active = now
    current = sitting.current
    lines = []
    saved_tick = None
    if current is None or current >= count or current in doc.ticked:
        # The user was not shown a piece, so there is none to tick or skip.
        sitting.current = outline.next_piece(doc, sitting, None)
    elif sitting.unshown:
        pass  # likewise: show it below
    elif args.command == "finished":
        doc.ticked.add(current)
        save_doc(sitting.doc, doc)
        saved_tick = f"Ticked: {doc.pieces[current].heading}."
        lines.append(saved_tick)
        sitting.current = outline.next_piece(doc, sitting, current)
    elif args.command == "skip":
        sitting.skipped.add(current)
        lines.append(f"Skipped: {doc.pieces[current].heading}. It stays unticked.")
        sitting.current = outline.next_piece(doc, sitting, current)

    try:
        if sitting.current is None:
            drop(sitting_file())
            lines.append(stopped(doc) if outline.unticked(doc)
                         else f"All {count} pieces are ticked.")
            return lines
        sitting.unshown = (args.command != "where"
                           and outline.done_now(doc, sitting))
        if sitting.unshown:
            sitting.said_done = True
            lines += [DONE, *outline.window(doc, sitting.current)]
        else:
            lines += piece(doc, sitting.current)
        save_sitting(sitting)
    except store.NotSaved:
        if saved_tick:  # the tick is on disk, so say so before the error
            print(saved_tick, flush=True)
        raise
    return lines


def forget(args: argparse.Namespace) -> list[str]:
    if args.source is None:
        sitting = load(sitting_file(), outline.Sitting)
        if sitting is None or not outline.is_open(sitting, time.time()):
            return [NO_SITTING]
        if not re.fullmatch(r"[0-9a-f]{16}", sitting.doc):
            return [NO_SITTING]
        key = sitting.doc
        doc = saved_doc(key)
    else:
        key, title, path = locate(args.source, args.pasted)
        doc, _ = recall(key, title, path)
    if doc is None:
        raise Problem(NOT_CUT)
    drop(store.doc_file(key))
    if sitting_on(key):
        drop(sitting_file())
    return [f"Forgot the progress for {doc.title}."]


def text(args: argparse.Namespace) -> list[str]:
    """A part of a Word file's text, for the agent to read. Nothing is saved."""
    _, _, path = locate(args.source, False)
    if path.suffix.lower() != ".docx":
        raise Problem("Only .docx Word files can be read here.")
    try:
        paras = wordtext.paragraphs(path)
    except wordtext.NotWord:
        raise Problem("This Word file could not be read.") from None
    except OSError:
        raise Problem(f"Cannot read: {shown(path)}") from None
    if not paras:
        raise Problem("This Word file has no text.")
    found = wordtext.parts(paras)
    try:
        number = int(args.part)
    except ValueError:
        number = 0
    if not 1 <= number <= len(found):
        raise Problem(f"No part {args.part}: this file has {len(found)}.")
    first = 1 + sum(map(len, found[:number - 1]))
    return [*(f"¶{n} {para}" for n, para in enumerate(found[number - 1], first)),
            f"Part {number} of {len(found)}."]


def open_doc() -> tuple[str, outline.Doc] | None:
    """The key and document of the open sitting."""
    sitting = load(sitting_file(), outline.Sitting)
    if sitting is None or not outline.is_open(sitting, time.time()):
        return None
    doc = sitting_doc(sitting)
    return None if doc is None else (sitting.doc, doc)


def pictures(args: argparse.Namespace) -> list[str]:
    """The reader's interests, and the comparison built from one of them."""
    path = store.data_dir(create=False) / store.PICTURES
    saved = load(path, outline.Pictures) or outline.Pictures()
    action, words = (args.values or ["show"])[0], args.values[1:]
    interest = saved.interest()

    if action == "show":
        found = open_doc()
        so_far = (found[1].picture
                  if found and found[1].picture_of == interest else "")
        return [json.dumps({
            "state": saved.state(), "interests": saved.interests or [],
            "interest": interest, "picture": so_far})]
    if action == "line":
        found = open_doc()
        if found is None:
            return [NO_SITTING]
        if interest is None:
            raise Problem("No interest is saved.")
        key, doc = found
        doc.picture = outline.clean(" ".join(words), outline.PICTURE_MAX)
        doc.picture_of = interest
        save_doc(key, doc)
        return ["Picture saved."]

    if action == "save":
        kept = [clean for word in words
                if (clean := outline.clean(word, outline.INTEREST_MAX))]
        if len(kept) > outline.INTERESTS_MAX:
            raise Problem(f"Give at most {outline.INTERESTS_MAX} interests.")
        saved.interests, saved.use = kept, 0
        line = (f"Saved on this computer: {', '.join(kept)}." if kept
                else "Skipped. You will not be asked again.")
    elif action in ("on", "off"):
        saved.on = action == "on"
        if saved.on and saved.interests == []:
            saved.interests = None  # they skipped, and now want pictures
        line = f"Pictures are {action}."
    elif action == "next":
        if len(saved.interests or []) < 2:
            return ["No other interest is saved."]
        saved.use = (saved.use + 1) % len(saved.interests)
        line = f"Now using: {saved.interest()}."
    else:  # forget
        for key, data in store.all_docs():
            try:
                doc = outline.Doc.from_json(data)
            except ValueError:
                continue
            if doc.picture or doc.picture_of:
                doc.picture = doc.picture_of = ""
                save_doc(key, doc)
        saved.interests, saved.use = None, 0
        line = "Forgot your interests and their pictures."
    store.write(path, saved.to_json())
    return [line]


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="study.py", description=__doc__)
    commands = top.add_subparsers(dest="command", required=True)

    def add(name, run, pasted=False):
        sub = commands.add_parser(name)
        sub.set_defaults(run=run)
        if pasted:
            sub.add_argument("--pasted", action="store_true",
                             help="the first value is a title, not a path")
        return sub

    sub = add("check", check, pasted=True)
    sub.add_argument("--json", action="store_true")
    sub.add_argument("source")
    # One list: a second positional would eat a heading that is "--".
    add("cut", cut, pasted=True).add_argument(
        "values", nargs="+", metavar="SOURCE HEADING START")
    add("keep", keep).add_argument("source")
    sub = add("sit", sit, pasted=True)
    sub.add_argument("--plan", required=True)
    sub.add_argument("source")
    for name in ("finished", "skip", "where", "stop"):
        add(name, turn)
    add("forget", forget, pasted=True).add_argument("source", nargs="?")
    # One list again: the words after "--" may be anything.
    add("pictures", pictures).add_argument(
        "values", nargs="*", metavar="ACTION [WORDS]")
    sub = add("text", text)
    sub.add_argument("--part", default="1")
    sub.add_argument("source")
    return top


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    top = parser()
    args = top.parse_args(argv)
    if args.command == "cut":
        words = len(args.values) - 1
        if not words or words % 2 or words > 2 * outline.PIECES_MAX:
            top.error(f"cut takes 1 to {outline.PIECES_MAX}"
                      " pairs of HEADING and START")
    if args.command == "pictures" and args.values:
        action, *rest = args.values
        if (action not in ("save", "on", "off", "next", "forget", "line")
                or (rest and action not in ("save", "line"))
                or (not rest and action == "line")):
            top.error("pictures takes save, on, off, next, forget or line")
    try:
        lines = args.run(args)
    except (Problem, store.NotSaved) as error:
        problem = str(error)
    except store.NotFound as error:
        problem = f"Not found: {error}"
    except store.NotAFile as error:
        problem = f"Not a regular file: {error}"
    else:
        print("\n".join(lines))
        return 0
    print(outline.clean(problem, PATH_SHOWN), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
