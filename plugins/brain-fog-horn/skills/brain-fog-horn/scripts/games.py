"""The break games: a moving dot, a small maze and three cards.

Each game only turns input and a time into lines of text. Nothing moves before
the first key, and every game ends by itself.
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fog  # noqa: E402
import term  # noqa: E402
from term import Key, Mouse  # noqa: E402

START_IDLE_S = 60
DOT_S = 30
MAZE_S = 120
CARD_HOLD_S = 60
BACK_TO_S = 10
STILL_STEP_S = 2.0
FRAME_S = 0.1
FLIP_S = 0.6

MAZE_MAX = (10, 6)  # cells; one cell is 4 columns by 2 rows
MAZE_MIN = (3, 2)
TOO_SMALL = "Make this window bigger."

CARD_LINES: tuple[str, ...] = (
    "Small steps still count.",
    "You can come back to this.",
    "One thing at a time is enough.",
    "Good enough is a real finish line.",
    "Your place is saved. Take a breath.",
    "Slow progress is still progress.",
    "Start with the part you can see.",
    "It is fine to change your mind.",
    "Rest is part of the work.",
    "Pick one thing. Let the rest wait.",
    "You have done hard things before.",
    "Nothing here needs to be perfect.",
)

_STOP_KEYS = ("esc", "q")


def _text(lines: tuple[str, ...], cols: int, rows: int) -> list[str] | None:
    """The lines as they are, or None when they would not all be readable."""
    if rows < len(lines) or cols < max(len(line) for line in lines):
        return None
    return list(lines)


class Game:
    START: tuple[str, ...] = ()

    def __init__(self, start: float, back_to: str = ""):
        self._back_to = fog.plain(back_to)
        self._opened = start
        self._started: float | None = None  # the first key
        self._ended: float | None = None  # the "Back to" screen began
        self._closed = False
        self._visible = True  # the last frame fitted the window

    def feed(self, events: list, now: float) -> None:
        # Keys typed before the "Back to" screen was there do not dismiss it.
        was_ended = self._ended is not None
        self._advance(now)
        for event in events:
            if self._closed:
                return
            if isinstance(event, Key) and event.name in _STOP_KEYS:
                self._closed = True
            elif self._ended is not None:
                if was_ended and isinstance(event, Key):
                    self._closed = True
            elif self._started is None:
                self._first(event, now)
            else:
                self._play(event, now)

    def frame(self, cols: int, rows: int, now: float) -> list[str]:
        self._advance(now)
        if self._closed:
            return []
        if self._ended is not None:
            return [term._fit(f"Back to: {self._back_to}", cols)]
        lines = self._screen(cols, rows, now)
        self._visible = lines is not None
        return [TOO_SMALL] if lines is None else lines

    def done(self, now: float) -> bool:
        self._advance(now)
        return self._closed

    def _advance(self, now: float) -> None:
        if self._ended is None:
            if self._started is None:
                # Never started: just close, with nothing to go back from.
                if now >= self._opened + START_IDLE_S:
                    self._closed = True
            elif now >= self._limit():
                self._end(self._limit())
        if self._ended is not None and now >= self._ended + BACK_TO_S:
            self._closed = True

    def _end(self, at: float) -> None:
        if self._back_to:
            self._ended = at
        else:
            self._closed = True

    def _first(self, event, now: float) -> None:
        if isinstance(event, Key):
            self._started = now

    def _limit(self) -> float:
        raise NotImplementedError

    def _play(self, event, now: float) -> None:
        raise NotImplementedError

    def _screen(self, cols: int, rows: int, now: float) -> list[str] | None:
        raise NotImplementedError


# The path is x = cx + ax * sin(0.6 t), y = cy + ay * sin(0.4 t). These widest
# swings keep one frame's movement under one cell.
_X_SPEED, _Y_SPEED = 0.6, 0.4
_X_MOST, _Y_MOST = 16, 24


class Dot(Game):
    START = ("A dot moves for 30 seconds.", "Space pauses. Esc or q stops.",
             "Press any key to start.")

    def __init__(self, still: bool, start: float, back_to: str = ""):
        super().__init__(start, back_to)
        self._still = still
        self._paused_at: float | None = None
        self._paused = 0.0

    def _limit(self) -> float:
        return self._started + DOT_S  # a pause does not move this

    def _play(self, event, now: float) -> None:
        if event != Key("space"):
            return
        if self._paused_at is None:
            self._paused_at = now
        else:
            self._paused += now - self._paused_at
            self._paused_at = None

    def _screen(self, cols: int, rows: int, now: float) -> list[str] | None:
        if self._started is None:
            return _text(self.START, cols, rows)
        if cols < 5 or rows < 3:
            return None
        at = now if self._paused_at is None else self._paused_at
        t = at - self._started - self._paused
        if self._still:
            t = t // STILL_STEP_S * STILL_STEP_S
        cx, cy = (cols - 1) / 2, (rows - 1) / 2
        x = round(cx + min(cx, _X_MOST) * math.sin(_X_SPEED * t))
        y = round(cy + min(cy, _Y_MOST) * math.sin(_Y_SPEED * t))
        return [""] * y + [" " * x + "●"]


_STEPS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}

# Which line meets a corner point, from the walls that leave it.
_CORNERS = {
    "": " ", "u": "│", "d": "│", "l": "─", "r": "─", "ud": "│", "lr": "─",
    "dr": "┌", "dl": "┐", "ur": "└", "ul": "┘", "udr": "├", "udl": "┤",
    "dlr": "┬", "ulr": "┴", "udlr": "┼",
}


def make_maze(width: int, height: int, rng: random.Random) -> set[frozenset]:
    """The open passages between neighbour cells: one way between any two."""
    passages: set[frozenset] = set()
    seen = {(0, 0)}
    stack = [(0, 0)]
    while stack:
        x, y = stack[-1]
        fresh = [(x + dx, y + dy) for dx, dy in _STEPS.values()
                 if 0 <= x + dx < width and 0 <= y + dy < height
                 and (x + dx, y + dy) not in seen]
        if not fresh:
            stack.pop()
            continue
        cell = rng.choice(fresh)
        passages.add(frozenset(((x, y), cell)))
        seen.add(cell)
        stack.append(cell)
    return passages


def _draw_maze(width: int, height: int, passages: set[frozenset]) -> list[list[str]]:
    def upright(i: int, y: int) -> bool:
        """A wall left of cell (i, y). The right side of the exit is open."""
        if not 0 <= y < height or (i, y) == (width, height - 1):
            return False
        return frozenset(((i - 1, y), (i, y))) not in passages

    def level(x: int, j: int) -> bool:
        """A wall above cell (x, j)."""
        return (0 <= x < width
                and frozenset(((x, j - 1), (x, j))) not in passages)

    grid = [[" "] * (width * 4 + 1) for _ in range(height * 2 + 1)]
    for j in range(height + 1):
        for i in range(width + 1):
            arms = (("u", upright(i, j - 1)), ("d", upright(i, j)),
                    ("l", level(i - 1, j)), ("r", level(i, j)))
            grid[j * 2][i * 4] = _CORNERS["".join(n for n, on in arms if on)]
            if level(i, j):
                grid[j * 2][i * 4 + 1:i * 4 + 4] = "───"
            if upright(i, j):
                grid[j * 2 + 1][i * 4] = "│"
    return grid


class Maze(Game):
    START = ("Find the exit: arrow keys, or drag.",
             "It ends at the exit or after 2 minutes.",
             "Esc or q stops. Press any key to start.")

    def __init__(self, start: float, rng: random.Random, back_to: str = ""):
        super().__init__(start, back_to)
        self._rng = rng
        self._build(MAZE_MAX)

    def _build(self, size: tuple[int, int]) -> None:
        self.size = size  # cells
        self.passages = make_maze(*size, self._rng)
        self.at = (0, 0)

    def _limit(self) -> float:
        return self._started + MAZE_S

    def _play(self, event, now: float) -> None:
        if not self._visible:
            return
        x, y = self.at
        if isinstance(event, Key) and event.name in _STEPS:
            dx, dy = _STEPS[event.name]
            cell = (x + dx, y + dy)
        elif (isinstance(event, Mouse) and event.kind == "drag"
              and event.x % 4 and event.y % 2):  # inside a cell, not on a line
            cell = (event.x // 4, event.y // 2)
        else:
            return
        # Only neighbours share a passage.
        if frozenset((self.at, cell)) not in self.passages:
            return
        self.at = cell
        if cell == (self.size[0] - 1, self.size[1] - 1):
            self._end(now)

    def _screen(self, cols: int, rows: int, now: float) -> list[str] | None:
        if self._started is None:
            return _text(self.START, cols, rows)
        fits = (min(MAZE_MAX[0], (cols - 1) // 4),
                min(MAZE_MAX[1], (rows - 1) // 2))
        if fits[0] < MAZE_MIN[0] or fits[1] < MAZE_MIN[1]:
            return None
        # A maze in play is only replaced when it no longer fits.
        too_big = self.size[0] > fits[0] or self.size[1] > fits[1]
        if too_big or (self.at == (0, 0) and self.size != fits):
            self._build(fits)
        grid = _draw_maze(*self.size, self.passages)
        x, y = self.at
        grid[y * 2 + 1][x * 4 + 2] = "●"
        return ["".join(row) for row in grid]


_CARDS_TEXT = ("Pick a card: 1, 2 or 3, or click one.", "Esc or q stops.")
_CARD_W, _CARD_H, _CARD_GAP = 9, 5, 2
_CARD_TOP = len(_CARDS_TEXT) + 1
# The picked card as it turns over: (width, face down).
_FLIP = ((9, True), (5, True), (1, True), (5, False), (9, False))


def _card(width: int, down: bool) -> list[str]:
    """One card, centred in the room of a full-width one."""
    if width == 1:
        rows = ["│"] * _CARD_H
    else:
        inside = width - 2
        blank = "│" + " " * inside + "│"
        rows = ["┌" + "─" * inside + "┐", blank,
                "│" + ("?" if down else " ").center(inside) + "│", blank,
                "└" + "─" * inside + "┘"]
    return [row.center(_CARD_W) for row in rows]


class Cards(Game):
    START = _CARDS_TEXT

    def __init__(self, still: bool, start: float, rng: random.Random,
                 back_to: str = ""):
        super().__init__(start, back_to)
        self._flip = 0.0 if still else FLIP_S
        self._rng = rng
        self.picked: int | None = None
        self._line = ""

    def _first(self, event, now: float) -> None:
        number = None
        if isinstance(event, Key) and event.name in ("1", "2", "3"):
            number = int(event.name) - 1
        elif (isinstance(event, Mouse) and event.kind == "press"
              and self._visible and _CARD_TOP <= event.y < _CARD_TOP + _CARD_H):
            slot, column = divmod(event.x, _CARD_W + _CARD_GAP)
            if slot < 3 and column < _CARD_W:
                number = slot
        if number is not None:
            self.picked = number
            self._line = self._rng.choice(CARD_LINES)
            self._started = now

    def _limit(self) -> float:
        return self._started + self._flip + CARD_HOLD_S

    def _play(self, event, now: float) -> None:
        if isinstance(event, Key) and now >= self._started + self._flip:
            self._end(now)

    def _screen(self, cols: int, rows: int, now: float) -> list[str] | None:
        if cols < max(len(line) for line in _CARDS_TEXT) or rows < _CARD_TOP + _CARD_H + 2:
            return None
        cards = [_card(_CARD_W, True) for _ in range(3)]
        under = ""
        if self.picked is not None:
            turned = now - self._started
            if turned < self._flip:
                step = int(turned / self._flip * len(_FLIP))
                cards[self.picked] = _card(*_FLIP[step])
            else:
                cards[self.picked] = _card(*_FLIP[-1])
                under = self._line
        gap = " " * _CARD_GAP
        return [*_CARDS_TEXT, "",
                *(gap.join(row).rstrip() for row in zip(*cards)), "", under]
