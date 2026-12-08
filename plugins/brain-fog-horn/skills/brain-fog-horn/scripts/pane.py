"""The program in the pane: a break game or the focus timer.

The terminal starts it, never the agent. It claims its pane file, runs until the
game or the timer ends, and removes the file. A file that is removed under it
(the run was replaced) closes it with nothing sent.
"""

from __future__ import annotations

import argparse
import contextlib
import ctypes
import os
import random
import signal
import sys
import threading
import time
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fogfile  # noqa: E402
import notify  # noqa: E402
import term  # noqa: E402

# "runs", and "games" and "stoptime" that go with it, are imported inside the
# functions: main() sets the data folder first.

CHECK_FILE_S = 1.0
BUSY_TEXT = "A timer is already running."
STOP_TEXT = "Close this window to stop."
DONE_TEXT = "Done. You can close this window."
_CLEAR = "\x1b[H\x1b[2J\x1b[3J"  # the screen and what scrolled off it

_CTRL_CLOSE_EVENT = 2
_WIN_CLOSE_WAIT_S = 4.5  # Windows ends the process about 5 s after a close


def _watch_close(stop: Callable[[], object],
                 finished: threading.Event) -> Callable[[], None]:
    """Call `stop` when the window is closed or the process is told to end.
    Returns what puts the old handlers back."""
    if term.WINDOWS:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        def on_event(event: int) -> int:
            if event != _CTRL_CLOSE_EVENT:
                return 0
            stop()
            # This is another thread, and the process ends when it returns.
            finished.wait(_WIN_CLOSE_WAIT_S)
            return 1

        handler = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint32)(on_event)
        kernel32.SetConsoleCtrlHandler(handler, 1)
        return lambda: kernel32.SetConsoleCtrlHandler(handler, 0)
    # A flag, not an exception: a notification being sent is not cut off.
    # SIGINT is Ctrl+C in the pane.
    old = {number: signal.signal(number, lambda *_: stop())
           for number in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT)}

    def restore() -> None:
        for number, handler in old.items():
            signal.signal(number, handler)

    return restore


class _View:
    """What the pane is showing: a game, a timer, or a late timer's question."""

    started = None  # a late timer's pane, once "g" started it

    def __init__(self, pane):
        self.pane_id = pane.id
        self.done = False

    def replaced(self, found) -> bool:
        return found is None

    def close(self, now: float) -> None:
        pass  # only a timer has something to say

    def drawn(self) -> None:
        pass  # only a timer has something that waits for the screen


class _Game(_View):
    def __init__(self, pane, now: float):
        import games

        super().__init__(pane)

        rng = random.Random()
        if pane.kind == "dot":
            self._game = games.Dot(pane.still, now, pane.back_to)
        elif pane.kind == "maze":
            self._game = games.Maze(now, rng, pane.back_to)
        else:
            self._game = games.Cards(pane.still, now, rng, pane.back_to)

    def frame(self, cols: int, rows: int, now: float):
        return self._game.frame(cols, rows, now), set()

    def step(self, events: list, now: float) -> None:
        self._game.feed(events, now)
        self.done = self._game.done(now)


class _Timer(_View):
    def __init__(self, pane, notifier, chimer, raiser):
        import stoptime

        super().__init__(pane)
        self._timer = stoptime.Timer(pane)
        self._notifier, self._chimer = notifier, chimer
        self._raiser = raiser  # takes nothing: brings this window forward
        self._slow: list[str] = []  # done once the screen shows the change

    def frame(self, cols: int, rows: int, now: float):
        lines = self._timer.frame(cols, rows, now)
        return lines, self._timer.bold

    def step(self, events: list, now: float) -> None:
        # tick first: a run overdue after sleep still sends its time up.
        self._act(self._timer.tick(now))
        self._act(self._timer.feed(events, now))

    def close(self, now: float) -> None:
        self._act(self._timer.tick(now))
        self._act(self._timer.cancel())

    def drawn(self) -> None:
        """The notification, the raise and the chimes. A slow one must not
        hold up the screen, so they come after it is drawn."""
        import runs

        waiting, self._slow = self._slow, []
        for action in waiting:
            if self.done:
                return
            if action == "front":
                self._timer.raised(self._raiser())
            elif action == "chime":
                # Beside the pane: three plays would hold up the screen and keys.
                threading.Thread(target=self._chimer, daemon=True).start()
            elif runs.load(self._timer.pane.id) is None:
                self.done = True  # replaced: say nothing
            else:
                self._timer.notified(self._notifier(action[len("notify:"):]))

    def _act(self, actions: list[str]) -> None:
        import runs

        for action in actions:
            if self.done:
                return
            if action == "save":
                try:
                    runs.update(self._timer.pane)
                except fogfile.SaveError:
                    pass  # the timer goes on
            elif action == "hold_checkin":
                self._hold_checkin()
            elif action == "close":
                self.drawn()  # no later frame: send what waits, then end
                self.done = True
            else:
                if action == "front":
                    self._timer.raised(True)  # no key counts until it is done
                self._slow.append(action)

    def _hold_checkin(self) -> None:
        """The check-in waits a full interval from this time up."""
        try:
            import focus
            import settings

            now = self._timer.pane.timeup_at
            settings.update_state(lambda state: focus.hold_checkin(state, now))
        except Exception:
            pass  # the timer goes on


class _Waiting(_View):
    """A timer pane that was too late: it starts nothing until "g"."""

    def __init__(self, pane, now: float):
        super().__init__(pane)
        self._lines = ("No timer is running yet.",
                       f"Press g to start {pane.minutes} "
                       f"minute{'' if pane.minutes == 1 else 's'}.", STOP_TEXT)
        self._since = now

    def frame(self, cols: int, rows: int, now: float):
        import games
        import stoptime

        lines = [row for text in self._lines for row in stoptime._wrap(text, cols)]
        return ([games.TOO_SMALL] if len(lines) > rows else lines), set()

    def replaced(self, found) -> bool:
        # Removed, or started by the command run by hand in another window.
        return found is None or found.state != "abandoned"

    def step(self, events: list, now: float) -> None:
        import games
        import runs

        if term.Key("g") in events:
            try:
                state = runs.revive(self.pane_id, os.getpid(), now)
            except fogfile.SaveError:
                return
            if state == "running":
                self.started = runs.load(self.pane_id)
            elif state == "busy":
                self._lines, self._since = (BUSY_TEXT, STOP_TEXT), now
            self.done = state == "gone"
        elif now - self._since >= games.START_IDLE_S:
            self.done = True


def _loop(view, terminal, clock, notifier, chimer, raiser, closing) -> None:
    import games
    import runs

    screen = term.Screen(terminal.write)  # from the top left, as the mouse counts
    checked = clock()
    while True:
        events = []
        try:
            cols, rows = terminal.size()
            lines, bold = view.frame(cols, rows, clock())
            screen.draw(lines, cols, rows, bold)
            view.drawn()
            if view.done:
                return
            events = terminal.read(games.FRAME_S)  # waits, so nothing spins
        except OSError:
            closing.set()  # the window is gone
        now = clock()
        if not 0 <= now - checked < CHECK_FILE_S:
            checked = now
            if view.replaced(runs.load(view.pane_id)):
                return
        view.step(events, now)
        if view.started:
            view = _Timer(view.started, notifier, chimer, raiser)
        if view.done:
            return
        if closing.is_set():
            view.close(clock())
            return


def _release(pane_id: str) -> None:
    """Remove the file and its launcher, unless another process has the run."""
    import runs

    found = runs.load(pane_id)
    if found and found.pid not in (0, os.getpid()):
        return
    try:
        runs.remove(pane_id)
    except (fogfile.SaveError, OSError):
        pass  # the next command's sweep takes it


def run(pane, terminal, clock: Callable[[], float],
        notifier: Callable[[str], bool], chimer: Callable[[], bool],
        tidy: bool = False,
        raiser: Callable[[Callable], bool] = lambda write: False) -> None:
    """`clock` is the wall clock for a timer and a steady one for a game.

    `tidy` says the window was opened for this pane, so it may be cleared."""
    import runs

    closing, finished = threading.Event(), threading.Event()
    restore = _watch_close(closing.set, finished)
    try:
        state = runs.claim(pane.id, os.getpid(), clock())
        found = runs.load(pane.id)
        if state == "gone" or found is None:
            return
        def front() -> bool:
            return raiser(terminal.write)

        with terminal:
            if found.kind not in runs.TIMED:
                # Also when late: it is how the command run by hand works, and
                # nothing moves before a key.
                view = _Game(found, clock())
            elif state == "abandoned":
                view = _Waiting(found, clock())
            else:
                view = _Timer(found, notifier, chimer, front)
            _loop(view, terminal, clock, notifier, chimer, front, closing)
        if tidy and found.kind in runs.TIMED:
            with contextlib.suppress(OSError):  # the window may be gone
                terminal.write(_CLEAR + DONE_TEXT + "\r\n")
    finally:
        _release(pane.id)
        finished.set()
        restore()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="pane.py")
    parser.add_argument("--dir", required=True)
    parser.add_argument("--run", required=True)
    parser.add_argument("--tidy", action="store_true")  # only in a launcher
    args = parser.parse_args(argv)
    os.environ["BRAIN_FOG_HORN_DIR"] = args.dir

    import runs

    pane = runs.load(args.run)
    if pane is None:
        _release(args.run)  # a launcher may be left over
        return 0
    clock = time.time if pane.kind in runs.TIMED else time.monotonic
    run(pane, term.Terminal(), clock, notify.notify, notify.chime, args.tidy,
        raiser=notify.front)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
