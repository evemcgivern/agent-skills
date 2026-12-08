"""The focus timer and the study check.

It only turns input and a time into lines of text and a list of actions:
"notify:<text>", "front", "chime", "save", "hold_checkin" and "close". The pane
carries them out.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fog  # noqa: E402
import runs  # noqa: E402
import term  # noqa: E402
from games import TOO_SMALL  # noqa: E402
from term import Key, Mouse  # noqa: E402

MORE_MAX = 2
MORE_S = 300
GO_SHOW_S = 4
QUIET_S = 3  # after a raise, keys count only after this long with none
CHECK_MINUTES = 10
BAR_CELLS = 10

CHECK_TEXT = "10 minutes in. Where are you?"
CHAT_LINE = 'Answer in chat: "where am I?"'
CANCEL_TEXT = "Focus run cancelled."

_GO, _MORE, _END = "g = switch now", "m = 5 more minutes", "e = close"


def time_up_text(then: str) -> str:
    return f"Time is up. Next: {then}"


def _bar(left: int, total: int) -> str:
    """Full at the start, with less filled as the minutes go."""
    full = min(BAR_CELLS, -(-BAR_CELLS * left // max(total, 1)))
    return "█" * full + "░" * (BAR_CELLS - full)


def _wrap(text: str, cols: int) -> list[str]:
    """Rows no wider than the window, broken at a space where there is one."""
    rows = []
    while text:
        head = term._fit(text, cols)
        if not head:
            break
        if len(head) < len(text) and text[len(head)] != " " and " " in head:
            head = head[:head.rindex(" ")]
        rows.append(head)
        text = text[len(head):].lstrip()
    return rows


def _cut(lines: list[str], room: int, cols: int) -> list[str]:
    """At most `room` rows (never none), the last one ending in "..." if cut."""
    room = max(room, 1)
    if len(lines) <= room:
        return lines
    return [*lines[:room - 1], term._fit(lines[room - 1], max(cols - 3, 0)) + "..."]


class Timer:
    def __init__(self, pane: runs.Pane):
        self.pane = pane  # changed here; "save" asks for it to be written
        self.done = False
        self.bold: set[int] = set()  # the rows of the last frame to draw bold
        self._then = fog.plain(pane.then)
        self._sent: bool | None = None  # what happened to the time-up notification
        self._went: float | None = None  # "g" was pressed
        self._keys: tuple[int, list[str]] | None = None  # first row and labels last drawn
        self._quiet_at = 0.0  # input before this is dropped, and moves it on
        self._raising = False  # the next tick starts the 3 seconds

    def start(self, now: float) -> list[str]:
        self.pane.ends_at = now + self.pane.minutes * 60
        self.pane.state = "running"
        return ["save"]

    def notified(self, ok: bool) -> None:
        """The pane says whether the system took the notification."""
        self._sent = ok

    def raised(self, ok: bool) -> None:
        """The pane says whether it is bringing, or tried to bring, the window
        forward."""
        self._raising = ok

    def feed(self, events: list, now: float) -> list[str]:
        actions: list[str] = []
        if self._raising or now < self._quiet_at:
            if events and not self._raising:
                self._quiet_at = now + QUIET_S  # still typing
            return actions  # meant for another window
        for event in events:
            if self.done or self._went is not None:
                break
            key = self._key(event)
            if key not in [label[0] for label in self._offered()]:
                continue
            self._keys = None  # the screen changes: the old rows take no press
            if key == "e":
                self.done = True
                actions.append("close")
            elif key == "g":
                self._went = now
                self.pane.missed_shown = True  # answered here, not again in chat
                actions.append("save")
            else:
                self.pane.more_used += 1
                self.pane.ends_at = now + MORE_S
                self.pane.state = "running"
                self._sent = None
                actions.append("save")
        return actions

    def tick(self, now: float) -> list[str]:
        if self.done:
            return []
        if self._raising:  # counted from here: raising can be slow
            self._raising, self._quiet_at = False, now + QUIET_S
        if self._went is not None:
            if now < self._went + GO_SHOW_S:
                return []
            self.done = True
            return ["close"]
        if self.pane.state != "running" or now < self.pane.ends_at:
            return []
        self.pane.state = "timeup"
        self.pane.timeup_at = now
        self.pane.missed_shown = False
        self._keys = None
        check = self.pane.kind == "check"
        text = CHECK_TEXT if check else time_up_text(self._then)
        chime = ["chime"] if self.pane.sound else []
        hold = ["hold_checkin"] if check else []  # one question at a time
        return [f"notify:{text}", "front", *chime, "save", *hold]

    def frame(self, cols: int, rows: int, now: float) -> list[str]:
        self.bold, self._keys = set(), None
        if self.done:
            return []
        if self._went is not None:
            lines = _cut(_wrap(self._then, cols), rows, cols)
            if len(lines) > rows:
                return [TOO_SMALL]
            self.bold = set(range(len(lines)))
            return lines
        keys = self._offered()  # one to a row
        head, then, tail = self._text(now)
        head, tail = ([row for text in part for row in _wrap(text, cols)]
                      for part in (head, tail))
        tail += ["", *keys]
        # Only the "then" text gives up rows, so "Time is up." is always there.
        lines = head + _cut(_wrap(then, cols), rows - len(head) - len(tail),
                            cols) + tail
        if max(map(len, keys)) > cols or len(lines) > rows:
            return [TOO_SMALL]
        self._keys = (len(lines) - len(keys), keys)
        return lines

    def cancel(self) -> list[str]:
        """The window is closing. Only a run that is still counting says so."""
        if self.done:
            return []
        self.done = True
        if self.pane.state == "timeup":
            return ["close"]
        return [f"notify:{CANCEL_TEXT}", "close"]

    def _offered(self) -> list[str]:
        if self.pane.state != "timeup" or self.pane.kind == "check":
            return [_END]
        if self.pane.more_used < MORE_MAX:
            return [_GO, _MORE, _END]
        return [_GO, _END]

    def _text(self, now: float) -> tuple[list[str], str, list[str]]:
        """The lines above the "then" text, that text, and the lines under it."""
        check = self.pane.kind == "check"
        if self.pane.state != "timeup":
            minutes = runs.minutes_left(self.pane, now)
            total = MORE_S // 60 if self.pane.more_used else self.pane.minutes
            left = f"{_bar(minutes, total)} {minutes} min left"
            if check:
                return [left, "Study check"], "", []
            return [left], f"Then: {self._then}", []
        head = [CHECK_TEXT, CHAT_LINE] if check else ["Time is up."]
        sent = []
        if self._sent is not None:
            sent = ["Notification sent." if self._sent
                    else "The notification could not be sent."]
        return head, "" if check else f"Next: {self._then}", sent

    def _key(self, event) -> str:
        """The key pressed, or the key of the label that was clicked."""
        if isinstance(event, Key):
            return event.name
        if isinstance(event, Mouse) and event.kind == "press" and self._keys:
            first, labels = self._keys
            at = event.y - first
            if 0 <= at < len(labels) and 0 <= event.x < len(labels[at]):
                return labels[at][0]
        return ""
