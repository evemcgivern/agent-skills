"""Pieces, ticks and the list. No file or clock access.

Titles, headings and starts come from documents. They are data, shown as plain
text.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from store import FORMAT

HEADING_MAX = 120
START_MAX = 80
TITLE_MAX = 120
PIECES_MAX = 200
WINDOW = 5
ROW_HEADING = 60
RECOMMEND_MAX = 3
PICTURE_MAX = 300
INTEREST_MAX = 60
INTERESTS_MAX = 3
DONE_PERCENT = 65
IDLE_S = 3600

# The two joiners that real scripts and emoji need.
_JOINERS = "\u200c\u200d"
# Arabic signs that are seen, though they count as format characters.
_SEEN_SIGNS = "\u0600\u0601\u0602\u0603\u0604\u0605\u06dd"


def invisible(char: str) -> bool:
    """A character that is not seen, so it could hide words from the user or
    reorder them: a format character, a tag or a variation selector supplement."""
    return ("\U000e0000" <= char <= "\U000e0fff"
            or (unicodedata.category(char) == "Cf" and char not in _JOINERS + _SEEN_SIGNS))


def clean(text: str, limit: int) -> str:
    """One line of plain text, at most `limit` characters."""
    # Cs: half of a surrogate pair, which cannot be printed.
    plain = "".join(
        " " if unicodedata.category(char) in ("Cc", "Cs") else char
        for char in text if not invisible(char))
    plain = " ".join(plain.split())
    return plain if len(plain) <= limit else plain[:limit - 1] + "…"


def _need_shape(good: bool) -> None:
    if not good:
        raise ValueError("not the shape of a fog-study file")


def _text(value: object) -> str:
    _need_shape(isinstance(value, str))
    return value


def _number(value: object) -> int:
    _need_shape(type(value) is int)
    return value


def _index(value: object) -> int:
    _need_shape(_number(value) >= 0)
    return value


def _list(value: object) -> list:
    _need_shape(isinstance(value, list))
    return value


@dataclass
class Piece:
    heading: str
    start: str


@dataclass
class Doc:
    kind: str  # "file" or "pasted"
    title: str
    path: str | None
    fingerprint: str | None
    pieces: list[Piece]
    ticked: set[int]
    picture: str = ""  # the comparison built so far
    picture_of: str = ""  # the interest it was built from

    def to_json(self) -> dict:
        return {
            "format": FORMAT,
            "kind": self.kind,
            "title": self.title,
            "path": self.path,
            "fingerprint": self.fingerprint,
            "pieces": [{"heading": p.heading, "start": p.start} for p in self.pieces],
            "ticked": sorted(self.ticked),
            # Only when there is one: files without a picture stay as they were.
            **({"picture": self.picture, "picture_of": self.picture_of}
               if self.picture_of else {}),
        }

    @classmethod
    def from_json(cls, data: dict) -> Doc:
        try:
            _need_shape(data["kind"] in ("file", "pasted"))
            for key in ("path", "fingerprint"):
                _need_shape(data[key] is None or isinstance(data[key], str))
            # The file may have been edited by hand, so clean the words again.
            pieces = [
                Piece(clean(_text(piece["heading"]), HEADING_MAX),
                      clean(_text(piece["start"]), START_MAX))
                for piece in _list(data["pieces"])]
            ticked = {number for number in map(_number, _list(data["ticked"]))
                      if 0 <= number < len(pieces)}
            return cls(data["kind"], clean(_text(data["title"]), TITLE_MAX),
                       data["path"], data["fingerprint"], pieces, ticked,
                       # Not in older files.
                       clean(_text(data.get("picture", "")), PICTURE_MAX),
                       clean(_text(data.get("picture_of", "")), INTEREST_MAX))
        except (KeyError, TypeError) as error:
            raise ValueError("not the shape of a fog-study file") from error


@dataclass
class Pictures:
    """How the reader wants pictures. `interests` is None until they are asked,
    and empty if they skipped."""

    on: bool = True
    interests: list[str] | None = None
    use: int = 0

    def interest(self) -> str | None:
        if not self.interests:
            return None
        return self.interests[self.use % len(self.interests)]

    def state(self) -> str:
        if not self.on:
            return "off"
        if self.interests is None:
            return "ask"
        return "on" if self.interests else "none"

    def to_json(self) -> dict:
        return {"format": FORMAT, "on": self.on,
                "interests": self.interests, "use": self.use}

    @classmethod
    def from_json(cls, data: dict) -> Pictures:
        try:
            _need_shape(isinstance(data["on"], bool))
            interests = data["interests"]
            if interests is not None:
                interests = [clean(_text(i), INTEREST_MAX)
                             for i in _list(interests)][:INTERESTS_MAX]
            return cls(data["on"], interests, _index(data["use"]))
        except (KeyError, TypeError) as error:
            raise ValueError("not the shape of a fog-study file") from error


@dataclass
class Sitting:
    doc: str
    planned: list[int]
    skipped: set[int]
    current: int | None
    said_done: bool
    last_active: float
    unshown: bool = False  # the 65% line named `current` but did not show it

    def to_json(self) -> dict:
        return {
            "format": FORMAT,
            "doc": self.doc,
            "planned": list(self.planned),
            "skipped": sorted(self.skipped),
            "current": self.current,
            "said_done": self.said_done,
            "last_active": self.last_active,
            "unshown": self.unshown,
        }

    @classmethod
    def from_json(cls, data: dict) -> Sitting:
        try:
            current = data["current"]
            _need_shape(isinstance(data["said_done"], bool))
            unshown = data.get("unshown", False)  # not in older files
            _need_shape(isinstance(unshown, bool))
            when = data["last_active"]
            # The limit keeps out NaN, and numbers too big to subtract from a time.
            _need_shape(type(when) in (int, float) and abs(when) < 1e15)
            return cls(
                _text(data["doc"]),
                list(dict.fromkeys(_index(n) for n in _list(data["planned"]))),
                {_index(n) for n in _list(data["skipped"])},
                None if current is None else _index(current),
                data["said_done"],
                float(when),
                unshown)
        except (KeyError, TypeError) as error:
            raise ValueError("not the shape of a fog-study file") from error


def is_open(sitting: Sitting, now: float) -> bool:
    return 0 <= now - sitting.last_active <= IDLE_S


def carry_ticks(old: Doc | None, pieces: list[Piece]) -> set[int]:
    """The ticks for new pieces: those with a ticked heading and start."""
    if old is None:
        return set()
    done = {(old.pieces[i].heading, old.pieces[i].start) for i in old.ticked}
    return {i for i, p in enumerate(pieces) if (p.heading, p.start) in done}


def unticked(doc: Doc) -> list[int]:
    return [i for i in range(len(doc.pieces)) if i not in doc.ticked]


def recommended(doc: Doc) -> int:
    return min(RECOMMEND_MAX, len(unticked(doc)))


def plan(doc: Doc, n: int) -> list[int]:
    left = unticked(doc)
    if not 1 <= n <= len(left):
        raise ValueError(f"cannot plan {n} of {len(left)} pieces")
    return left[:n]


def next_piece(doc: Doc, sitting: Sitting, after: int | None) -> int | None:
    """The next unticked piece other than `after`, skipped ones last."""
    count = len(doc.pieces)
    order = (range(count) if after is None
             else [*range(after + 1, count), *range(after)])
    left = [i for i in order if i not in doc.ticked]
    fresh = [i for i in left if i not in sitting.skipped]
    return (fresh or left or [None])[0]


def need(planned: int) -> int:
    """DONE_PERCENT of the plan, rounded up. Whole numbers: 0.65 * 20 is not 13."""
    return (DONE_PERCENT * planned + 99) // 100


def done_now(doc: Doc, sitting: Sitting) -> bool:
    """True when it is time to say, once, that the sitting counts as done."""
    ticked = sum(1 for i in sitting.planned if i in doc.ticked)
    return bool(sitting.planned) and not sitting.said_done and ticked >= need(len(sitting.planned))


def count_line(doc: Doc) -> str:
    return f"Ticked: {len(doc.ticked)} of {len(doc.pieces)}"


def window(doc: Doc, current: int | None) -> list[str]:
    """The count, then WINDOW rows with the current piece in the middle."""
    first = max(0, min((current or 0) - WINDOW // 2, len(doc.pieces) - WINDOW))
    rows = [count_line(doc)]
    for i, piece in enumerate(doc.pieces[first:first + WINDOW], first):
        mark = "> " if i == current else "  "
        box = "[x] " if i in doc.ticked else "[ ] "
        rows.append(f"{mark}{box}{i + 1}. {clean(piece.heading, ROW_HEADING)}")
    return rows


def piece_lines(doc: Doc, i: int) -> list[str]:
    if i + 1 < len(doc.pieces):
        end = f"Ends: where piece {i + 2} starts ({doc.pieces[i + 1].start})"
    else:
        end = "Ends: at the end of the document"
    return [f"Piece {i + 1} of {len(doc.pieces)}: {doc.pieces[i].heading}",
            f"Starts: {doc.pieces[i].start}", end]
