"""The progress files: one per document, in brain-fog-horn's data folder.

They hold outlines and ticks, never the text of a document.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import stat
import time
from contextlib import contextmanager
from pathlib import Path

PREFIX = "study-"
SITTING = "study-sitting.json"
PICTURES = "study-pictures.json"
FORMAT = 1
CHUNK = 1 << 20
LOCK_WAIT_S = 2.0
LOCK_STALE_S = 30.0
RETRY_STEP_S = 0.05

_DOC_NAME = re.compile(re.escape(PREFIX) + r"([0-9a-f]{16})\.json")


class NotFound(Exception):
    """There is no file at the path."""


class NotAFile(Exception):
    """The path is a folder, a pipe or something else that is not a file."""


class NotSaved(Exception):
    """Nothing was saved, and the file is as it was."""

    def __init__(self, why: object, path: Path):
        super().__init__(f"Not saved ({why}): {path.name}")


def data_dir(create: bool = True) -> Path:
    """The same folder as brain-fog-horn's."""
    chosen = os.environ.get("BRAIN_FOG_HORN_DIR")
    try:
        path = Path(chosen).expanduser() if chosen else Path.home() / "brain-fog-horn"
    except RuntimeError as error:  # "~someone" who is not a user here
        raise NotSaved(error, Path(chosen or "brain-fog-horn")) from error
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


def doc_key(path: Path | None = None, title: str | None = None) -> str:
    """The name of a document's progress: from its path, or else its title."""
    name = (f"path:{path}" if path is not None
            else f"title:{title.strip().casefold()}")
    # A file name that is not UTF-8 reaches Python with surrogates in it.
    return hashlib.sha256(name.encode("utf-8", "surrogateescape")).hexdigest()[:16]


def doc_file(key: str) -> Path:
    return data_dir(create=False) / f"{PREFIX}{key}.json"


def resolve(raw: str) -> Path:
    return Path(raw).expanduser().resolve()


def need_file(path: Path) -> None:
    """Raise unless there is a regular file at the path."""
    # Look before opening: opening a pipe would wait for a writer for ever.
    try:
        mode = os.stat(path).st_mode
    except (FileNotFoundError, NotADirectoryError):
        raise NotFound(str(path)) from None
    if not stat.S_ISREG(mode):
        raise NotAFile(str(path))


def fingerprint(path: Path) -> str:
    need_file(path)
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        while chunk := source.read(CHUNK):
            digest.update(chunk)
    return "sha256:" + digest.hexdigest()


def read(path: Path) -> dict | None:
    """The file's contents, None if there is no file. Raise NotSaved for a file
    that is not ours: the data folder may be one that another program uses."""
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            raise NotSaved("not a file", path)
        found = json.loads(path.read_bytes().decode("utf-8-sig"))
    except FileNotFoundError:
        if os.path.islink(path):
            raise NotSaved("a link to nothing", path) from None
        return None
    except (OSError, ValueError, RecursionError) as error:
        raise NotSaved(f"cannot read it: {error}", path) from error
    if not _ours(found):
        raise NotSaved("not a fog-study file", path)
    return found


def _ours(data: object) -> bool:
    return (isinstance(data, dict) and type(data.get("format")) is int
            and data["format"] == FORMAT)


@contextmanager
def _locked(path: Path):
    lock = path.with_name(path.name + ".lock")
    deadline = time.monotonic() + LOCK_WAIT_S
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except (FileExistsError, PermissionError) as error:
            # PermissionError: on Windows, a deleted lock that is still closing.
            why = error
        try:
            if time.time() - lock.stat().st_mtime > LOCK_STALE_S:
                lock.unlink()  # left by a process that died
                continue
        except OSError:
            pass
        if time.monotonic() >= deadline:
            if isinstance(why, FileExistsError):
                why = "another session is holding the file"
            raise NotSaved(why, path)
        time.sleep(RETRY_STEP_S)
    try:
        yield
    finally:
        try:
            lock.unlink()
        except OSError:
            pass  # it goes stale and the next writer takes it


def write(path: Path, data: dict) -> None:
    """Replace the file in one step, unless it is not ours."""
    if not _ours(data):
        raise NotSaved("not fog-study data", path)
    content = json.dumps(data).encode("utf-8")
    temp = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with _locked(path):
            read(path)
            try:
                temp.write_bytes(content)
                os.replace(temp, path)
            finally:
                temp.unlink(missing_ok=True)
    except OSError as error:
        raise NotSaved(error, path) from error


def remove(path: Path) -> bool:
    """False if there was no file."""
    try:
        path.unlink()
    except FileNotFoundError:
        return False
    return True


def all_docs() -> list[tuple[str, dict]]:
    """The key and contents of every document file that can be read."""
    found = []
    for path in sorted(data_dir(create=False).glob(PREFIX + "*.json")):
        name = _DOC_NAME.fullmatch(path.name)
        if not name:
            continue
        try:
            data = read(path)
        except NotSaved:
            continue
        if data is not None:
            found.append((name[1], data))
    return found
