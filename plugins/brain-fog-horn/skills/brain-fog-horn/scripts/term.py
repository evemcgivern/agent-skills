"""Draw in the pane and read its keys and mouse.

Bold is the only style: no colour, no reverse video, no blink, no bell. The
input modes are changed for the pane's own run and put back on exit.
"""

from __future__ import annotations

import codecs
import ctypes
import os
import re
import select
import sys
import time
import unicodedata
from dataclasses import dataclass
from typing import Callable

WINDOWS = os.name == "nt"

ENTER = "\x1b[?1049h\x1b[?25l\x1b[?1002h\x1b[?1006h"
LEAVE = "\x1b[?1006l\x1b[?1002l\x1b[?25h\x1b[?1049l"

ESCAPE_WAIT = 0.05  # seconds before a lone escape is the Escape key


@dataclass(frozen=True)
class Key:
    name: str


@dataclass(frozen=True)
class Mouse:
    kind: str  # "press", "drag" or "release"
    x: int  # 0-based column
    y: int  # 0-based row


_MOUSE = re.compile(r"\x1b\[<(\d+);(\d+);(\d+)([Mm])")
_SEQUENCE = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|O[@-~])")
_PARTIAL = re.compile(r"\x1b(?:\[[0-?]*[ -/]*|O)?\Z")
_ARROWS = {"A": "up", "B": "down", "C": "right", "D": "left"}
_NAMED = {" ": "space", "\r": "enter", "\n": "enter"}


def decode(data: str) -> tuple[list, str]:
    """Split terminal input into events and an unfinished tail to keep."""
    events: list = []
    position = 0
    while position < len(data):
        mouse = _MOUSE.match(data, position)
        if mouse:
            button, column, row = (int(mouse[n]) for n in (1, 2, 3))
            # Left button only: 64 is the wheel, the low two bits the others.
            if not button & (64 | 3):
                if mouse[4] == "m":
                    kind = "release"
                else:
                    kind = "drag" if button & 32 else "press"
                events.append(Mouse(kind, column - 1, row - 1))
            position = mouse.end()
            continue
        if _PARTIAL.match(data, position):
            break
        sequence = _SEQUENCE.match(data, position)
        if sequence:
            text = sequence[0]
            if len(text) == 3 and text[2] in _ARROWS:
                events.append(Key(_ARROWS[text[2]]))
            position = sequence.end()
            continue
        char = data[position]
        position += 1
        if char == "\x1b":
            events.append(Key("esc"))
        elif char in _NAMED:
            events.append(Key(_NAMED[char]))
        elif char.isprintable():
            events.append(Key(char))
    return events, data[position:]


# Windows console values.
_KEY_EVENT, _MOUSE_EVENT = 1, 2
_MOUSE_MOVED, _DOUBLE_CLICK = 1, 2
_LEFT_BUTTON = 1
_VIRTUAL_KEYS = {0x0D: "enter", 0x1B: "esc", 0x20: "space",
                 0x25: "left", 0x26: "up", 0x27: "right", 0x28: "down"}
_LINE_INPUT, _ECHO_INPUT, _MOUSE_INPUT = 0x0002, 0x0004, 0x0010
_QUICK_EDIT, _EXTENDED_FLAGS = 0x0040, 0x0080
_VT_PROCESSING = 0x0004
_STD_INPUT, _STD_OUTPUT = -10, -11


def translate_win(record) -> Key | Mouse | None:
    """One console input record as an event, or None for the ones not used."""
    if record.EventType == _KEY_EVENT:
        key = record.KeyEvent
        if not key.bKeyDown:
            return None
        if key.wVirtualKeyCode in _VIRTUAL_KEYS:
            return Key(_VIRTUAL_KEYS[key.wVirtualKeyCode])
        char = key.uChar.UnicodeChar
        return Key(char) if char.isprintable() else None
    if record.EventType == _MOUSE_EVENT:
        mouse = record.MouseEvent
        left = mouse.dwButtonState & _LEFT_BUTTON
        if mouse.dwEventFlags == _MOUSE_MOVED:
            kind = "drag" if left else None
        elif mouse.dwEventFlags in (0, _DOUBLE_CLICK):
            kind = "press" if left else None if mouse.dwButtonState else "release"
        else:
            kind = None  # the wheel
        if kind:
            return Mouse(kind, mouse.dwMousePosition.X, mouse.dwMousePosition.Y)
    return None


class _Coord(ctypes.Structure):
    _fields_ = [("X", ctypes.c_short), ("Y", ctypes.c_short)]


class _Char(ctypes.Union):
    _fields_ = [("UnicodeChar", ctypes.c_wchar), ("AsciiChar", ctypes.c_char)]


class _KeyRecord(ctypes.Structure):
    _fields_ = [("bKeyDown", ctypes.c_int32), ("wRepeatCount", ctypes.c_uint16),
                ("wVirtualKeyCode", ctypes.c_uint16),
                ("wVirtualScanCode", ctypes.c_uint16), ("uChar", _Char),
                ("dwControlKeyState", ctypes.c_uint32)]


class _MouseRecord(ctypes.Structure):
    _fields_ = [("dwMousePosition", _Coord), ("dwButtonState", ctypes.c_uint32),
                ("dwControlKeyState", ctypes.c_uint32),
                ("dwEventFlags", ctypes.c_uint32)]


class _Event(ctypes.Union):
    _fields_ = [("KeyEvent", _KeyRecord), ("MouseEvent", _MouseRecord)]


class _InputRecord(ctypes.Structure):
    _anonymous_ = ("Event",)
    _fields_ = [("EventType", ctypes.c_uint16), ("Event", _Event)]


def _kernel32():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    # A handle is pointer sized; without these types ctypes would cut it.
    handle, dword = ctypes.c_void_p, ctypes.c_uint32
    out = ctypes.POINTER(dword)
    for name, argtypes in (
            ("GetStdHandle", [dword]),
            ("GetConsoleMode", [handle, out]),
            ("SetConsoleMode", [handle, dword]),
            ("GetNumberOfConsoleInputEvents", [handle, out]),
            ("ReadConsoleInputW",
             [handle, ctypes.POINTER(_InputRecord), dword, out])):
        getattr(kernel32, name).argtypes = argtypes
    kernel32.GetStdHandle.restype = handle
    return kernel32


def _columns(char: str) -> int:
    if unicodedata.category(char) in ("Mn", "Me", "Cf"):
        return 0
    return 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1


def _fit(line: str, cols: int) -> str:
    """The line cut to the width. Control characters become spaces, so text
    from outside cannot add a colour, a bell or a new line."""
    kept = []
    used = 0
    for char in line:
        if unicodedata.category(char) in ("Cc", "Cs"):
            char = " "
        used += _columns(char)
        if used > cols:
            break
        kept.append(char)
    return "".join(kept)


class Screen:
    def __init__(self, write: Callable[[str], None]):
        self._write = write
        self._size = None
        self._shown: list[str] = []

    def draw(self, lines: list[str], cols: int, rows: int,
             bold: set[int] = frozenset()) -> None:
        wanted = []
        for row in range(rows):
            text = _fit(lines[row], cols) if row < len(lines) else ""
            wanted.append(f"\x1b[1m{text}\x1b[22m" if text and row in bold else text)
        out = []
        if self._size != (cols, rows):
            self._size = (cols, rows)
            self._shown = [""] * rows
            out.append("\x1b[2J")
        # Clear the row before writing it: clearing after a full-width row
        # would take its last character in some terminals.
        out += [f"\x1b[{row + 1};1H\x1b[2K{text}"
                for row, text in enumerate(wanted) if text != self._shown[row]]
        self._shown = wanted
        if out:
            self._write("".join(out))


class Terminal:
    """The pane's own terminal. Use as a context manager."""

    def __enter__(self) -> "Terminal":
        self._pending = ""
        self._restore: list[Callable[[], object]] = []
        try:
            if WINDOWS:
                self._enter_windows()
            else:
                self._enter_posix()
            self.write(ENTER)
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self

    def __exit__(self, *_error) -> None:
        # LEAVE goes first: Windows needs the output mode still set to read it.
        try:
            self.write(LEAVE)
        except (OSError, ValueError):
            pass  # the window is already closed
        while self._restore:
            try:
                self._restore.pop()()
            except Exception:  # termios.error is not an OSError
                pass

    def _enter_posix(self) -> None:
        import termios
        import tty

        fd = self._fd = sys.stdin.fileno()
        self._utf8 = codecs.getincrementaldecoder("utf-8")("replace")
        saved = termios.tcgetattr(fd)
        self._restore.append(
            lambda: termios.tcsetattr(fd, termios.TCSADRAIN, saved))
        tty.setcbreak(fd)

    def _enter_windows(self) -> None:
        kernel32 = self._kernel32 = _kernel32()
        self._input = kernel32.GetStdHandle(_STD_INPUT)
        output = kernel32.GetStdHandle(_STD_OUTPUT)
        # The extended-flags bit must be sent for quick edit to change at all.
        self._set_mode(self._input,
                       clear=_QUICK_EDIT | _LINE_INPUT | _ECHO_INPUT,
                       add=_MOUSE_INPUT | _EXTENDED_FLAGS,
                       restore=_EXTENDED_FLAGS)
        self._set_mode(output, clear=0, add=_VT_PROCESSING, restore=0)

    def _set_mode(self, handle, clear: int, add: int, restore: int) -> None:
        kernel32 = self._kernel32
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            raise OSError("this is not a console window")
        saved = mode.value
        self._restore.append(
            lambda: kernel32.SetConsoleMode(handle, saved | restore))
        if not kernel32.SetConsoleMode(handle, saved & ~clear | add):
            raise OSError("the console mode could not be set")

    def read(self, timeout: float) -> list:
        """The events that arrive within `timeout` seconds; may be empty."""
        if WINDOWS:
            return self._read_windows(timeout)
        events = self._read_posix(timeout) or []
        while self._pending == "\x1b":
            more = self._read_posix(ESCAPE_WAIT)
            if more is None:
                self._pending = ""
                more = [Key("esc")]
            events += more
        return events

    def _read_posix(self, timeout: float) -> list | None:
        """One read. None when nothing arrived."""
        if not select.select([self._fd], [], [], timeout)[0]:
            return None
        try:
            chunk = os.read(self._fd, 1024)
        except OSError:
            chunk = b""
        if not chunk:
            time.sleep(timeout)  # the terminal is gone; do not spin
            return None
        events, self._pending = decode(self._pending + self._utf8.decode(chunk))
        return events

    def _read_windows(self, timeout: float) -> list:
        kernel32 = self._kernel32
        deadline = time.monotonic() + timeout
        count = ctypes.c_uint32()
        while True:
            if not kernel32.GetNumberOfConsoleInputEvents(
                    self._input, ctypes.byref(count)):
                time.sleep(timeout)  # the console is gone; do not spin
                return []
            if count.value:
                records = (_InputRecord * count.value)()
                read = ctypes.c_uint32()
                kernel32.ReadConsoleInputW(
                    self._input, records, count.value, ctypes.byref(read))
                events = [translate_win(records[n]) for n in range(read.value)]
                events = [event for event in events if event]
                if events:
                    return events
            if time.monotonic() >= deadline:
                return []
            time.sleep(0.01)

    def size(self) -> tuple[int, int]:
        """(columns, rows)."""
        size = os.get_terminal_size(sys.stdout.fileno())
        return size.columns, size.lines

    def write(self, text: str) -> None:
        sys.stdout.write(text)
        sys.stdout.flush()
