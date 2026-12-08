"""The pane program, with a fake terminal and a fake clock."""

import os
import signal
import threading
import time
import types
import unittest
from unittest import mock

import pane_base

import fogfile
import games
import pane
import runs
import settings
import stoptime
import term
from term import Key, Mouse

START = 1000.0
ABANDONED = ["No timer is running yet.", "Press g to start 25 minutes.",
             "Close this window to stop."]
KEYS = ["g = switch now", "m = 5 more minutes", "e = close"]


class FakeTerminal:
    """Each step is (seconds that pass, events or something to do)."""

    def __init__(self, steps, size=(48, 14)):
        self.now = START
        self.steps = list(steps)
        self.dimensions = size
        self.written = []
        self.timeouts = []
        self.entered = self.exited = False

    def clock(self):
        return self.now

    def __enter__(self):
        self.entered = True
        return self

    def __exit__(self, *_error):
        self.exited = True
        self.written_inside = len(self.written)

    def read(self, timeout):
        self.timeouts.append(timeout)
        if not self.steps:
            raise AssertionError("the pane did not close")
        seconds, what = self.steps.pop(0)
        self.now += seconds
        if callable(what):
            what = what()
        return what or []

    def size(self):
        return self.dimensions

    def write(self, text):
        self.written.append(text)

    @property
    def text(self):
        return "".join(self.written)


def press(*names, after=0.1):
    return (after, [Key(name) for name in names])


def wait(seconds):
    return (seconds, [])


def hang_up(number=None):
    return (0.1, lambda: signal.raise_signal(number or signal.SIGHUP))


posix = unittest.skipIf(os.name == "nt", "POSIX signals")


class Case(pane_base.NoLaunch):
    def setUp(self):
        super().setUp()
        self.sent = []
        self.chimes = []
        self.raises = []
        self.can_raise = False
        self.ok = True

    def notifier(self, text):
        self.sent.append(text)
        return self.ok

    def chimer(self):
        self.chimes.append(True)
        return True

    def make(self, kind="focus", abandoned=False, **fields):
        if kind in runs.TIMED:
            fields.setdefault("minutes", 25)
            fields.setdefault("then", "open the report")
        made = runs.create(kind, now=START, **fields)
        if abandoned:
            self.assertFalse(runs.wait_ready(made.id, wait=0))
        return made

    def go(self, made, steps, tidy=False, **options):
        terminal = FakeTerminal(steps, **options)
        pane.run(made, terminal, terminal.clock, self.notifier, self.chimer, tidy,
                 raiser=self.raiser)
        for thread in threading.enumerate():  # the chime plays beside the pane
            if thread is not threading.current_thread():
                thread.join(2)
        return terminal

    def raiser(self, write):
        self.raises.append(write)
        return self.can_raise

    def saw(self, made, into):
        """A step that notes what the pane file holds."""
        return (0.1, lambda: into.append(runs.load(made.id)))


class TimerRun(Case):
    def test_claims_the_file_then_starts(self):
        made, seen = self.make(), []
        terminal = self.go(made, [self.saw(made, seen), press("e")])
        self.assertEqual((seen[0].state, seen[0].pid), ("running", os.getpid()))
        self.assertEqual(seen[0].ends_at, START + 25 * 60)
        self.assertIn("25 min left", terminal.text)
        self.assertTrue(terminal.exited)
        self.assertIsNone(runs.load(made.id))
        self.assertEqual(self.sent, [])

    def test_gone_file_closes_at_once(self):
        made = self.make()
        runs.remove(made.id)
        terminal = self.go(made, [])
        self.assertFalse(terminal.entered)
        self.assertFalse(runs.pane_path(made.id).exists())

    def test_a_file_another_process_has_is_left_alone(self):
        made = self.make()
        runs.claim(made.id, os.getppid(), START)
        terminal = self.go(made, [])
        self.assertFalse(terminal.entered)
        self.assertEqual(runs.load(made.id).pid, os.getppid())

    def test_file_removed_while_running_closes_silently(self):
        made = self.make(minutes=1)
        self.go(made, [(0.1, lambda: runs.remove(made.id)), wait(1.0)])
        self.assertEqual(self.sent, [])
        self.assertFalse(runs.pane_path(made.id).exists())

    def test_a_replaced_pane_sends_nothing_even_when_it_is_due(self):
        made = self.make(minutes=1)

        def replace():
            runs.start_timer("focus", 5, "other", False, True, now=START)

        self.go(made, [(600, replace)])
        self.assertEqual(self.sent, [])
        self.assertFalse(runs.pane_path(made.id).exists())

    def test_a_save_does_not_bring_a_removed_file_back(self):
        made = self.make(minutes=1)

        def notifier(text):
            runs.remove(made.id)  # replaced while the notification was going
            return True

        terminal = FakeTerminal([wait(60), wait(1.0)])
        pane.run(made, terminal, terminal.clock, notifier, self.chimer)
        self.assertFalse(runs.pane_path(made.id).exists())

    def test_a_failed_save_does_not_stop_the_timer(self):
        made = self.make(minutes=1)
        with mock.patch.object(runs, "update",
                               side_effect=fogfile.SaveError("held")):
            terminal = self.go(made, [wait(60), press("e")])
        self.assertEqual(len(self.sent), 1)
        self.assertIn("Time is up.", terminal.text)

    def test_time_up_notifies_chimes_and_is_saved(self):
        made, seen = self.make(minutes=1, sound=True), []
        terminal = self.go(made, [wait(60), self.saw(made, seen), press("e")])
        self.assertEqual(self.sent, ["Time is up. Next: open the report"])
        self.assertEqual(len(self.chimes), 1)
        self.assertEqual(seen[0].state, "timeup")
        self.assertIn("Notification sent.", terminal.text)

    def test_notify_failure_is_shown_in_the_pane(self):
        self.ok = False
        terminal = self.go(self.make(minutes=1), [wait(60), wait(0.1), press("e")])
        self.assertIn("The notification could not be sent.", terminal.text)

    def test_go_draws_the_then_line_bold_and_closes(self):
        made = self.make(minutes=1)
        terminal = self.go(made, [wait(60), press("g"), wait(stoptime.GO_SHOW_S)])
        self.assertIn("\x1b[1mopen the report\x1b[22m", terminal.text)
        self.assertIsNone(runs.load(made.id))

    def test_a_click_lands_on_the_label_drawn_at_the_top_left(self):
        made, seen = self.make(minutes=1), []
        click = Mouse("press", 0, 5)
        terminal = self.go(made, [wait(60), wait(0.1), (0.1, [click]),
                                  self.saw(made, seen), press("e")])
        self.assertIn("\x1b[1;1H\x1b[2KTime is up.", terminal.text)
        for row, label in enumerate(KEYS, 5):
            self.assertIn(f"\x1b[{row};1H\x1b[2K{label}", terminal.text)
        self.assertEqual((seen[0].state, seen[0].more_used), ("running", 1))

    def test_a_run_overdue_at_a_key_still_sends_time_up(self):
        # A key from before the screen changed closes nothing.
        self.go(self.make(minutes=1), [press("e", after=9999), press("e")])
        self.assertEqual(self.sent, ["Time is up. Next: open the report"])

    def test_then_text_is_cleaned_before_it_is_drawn(self):
        made = self.make(then="a\x1b[31m‮b c\x07")
        terminal = self.go(made, [press("e")])
        self.assertIn("Then: ab c", terminal.text)
        for bad in ("\x1b[31m", "‮", " ", "\x07"):
            self.assertNotIn(bad, terminal.text)

    def test_a_very_long_then_never_hides_time_up(self):
        made = self.make(minutes=1, then="read the next part " * 60)
        terminal = self.go(made, [wait(60), press("e")])
        self.assertIn("Time is up.", terminal.text)
        for label in KEYS:
            self.assertIn(label, terminal.text)
        self.assertNotIn(games.TOO_SMALL, terminal.text)


class CheckRun(Case):
    def test_hold_checkin_restarts_the_interval(self):
        made = self.make("check", minutes=stoptime.CHECK_MINUTES)
        self.write_state(checkin={"last": 1.0, "sid": "s1", "at": 2.0})
        self.go(made, [wait(600), press("e")])
        # A box already asked keeps its answer.
        self.assertEqual(self.state()["checkin"],
                         {"last": START + 600, "sid": "s1", "at": 2.0})

    def test_hold_checkin_failure_does_not_stop_the_pane(self):
        made = self.make("check", minutes=stoptime.CHECK_MINUTES)
        with mock.patch.object(settings, "update_state",
                               side_effect=RuntimeError("held")) as update:
            terminal = self.go(made, [wait(600), press("e")])
        update.assert_called_once()
        self.assertEqual(self.sent, [stoptime.CHECK_TEXT])
        self.assertIn(stoptime.CHECK_TEXT, terminal.text)
        self.assertTrue(terminal.exited)
        self.assertIsNone(runs.load(made.id))


class Front(Case):
    def test_after_a_raise_typing_does_nothing_until_it_stops(self):
        self.can_raise = True
        made, seen = self.make(minutes=1), []
        self.go(made, [wait(60), press("m", "g", "e"), press("e", after=2),
                       press("m", after=2), self.saw(made, seen),
                       press("e", after=4)])
        self.assertEqual(len(self.raises), 1)
        self.assertEqual((seen[0].state, seen[0].more_used), ("timeup", 0))
        self.assertIsNone(runs.load(made.id))

    def test_time_up_is_drawn_before_anything_slow(self):
        made, drawn = self.make(minutes=1, sound=True), []
        terminal = FakeTerminal([wait(60), press("e")])

        def slow(name, result):
            def run(*_args):
                drawn.append((name, "Time is up." in terminal.text))
                return result
            return run

        pane.run(made, terminal, terminal.clock, slow("notify", True),
                 slow("chime", True), raiser=slow("front", False))
        for thread in threading.enumerate():
            if thread is not threading.current_thread():
                thread.join(2)
        self.assertEqual(sorted(drawn), [("chime", True), ("front", True),
                                         ("notify", True)])
        self.assertEqual(drawn[0][0], "notify")

    def test_nothing_is_raised_while_it_counts(self):
        self.go(self.make(), [press("e")])
        self.assertEqual(self.raises, [])


class Tidy(Case):
    """The window that the tool opened itself ends on one line."""

    END = "\x1b[H\x1b[2J\x1b[3JDone. You can close this window.\r\n"

    def test_a_timer_window_ends_on_done(self):
        for kind in ("focus", "check"):
            terminal = self.go(self.make(kind), [press("e")], tidy=True)
            # After the pane's own screen is left, so it is the window's.
            self.assertEqual(terminal.written[terminal.written_inside:],
                             [self.END], kind)

    def test_a_command_run_by_hand_clears_nothing(self):
        terminal = self.go(self.make(), [press("e")])
        self.assertNotIn("\x1b[3J", terminal.text)
        self.assertNotIn("Done.", terminal.text)

    def test_only_the_flag_in_the_launcher_asks_for_it(self):
        made = self.make()
        for extra, tidy in (([], False), (["--tidy"], True)):
            with mock.patch.object(pane, "run") as run:
                pane.main(["--dir", str(self.dir), "--run", made.id, *extra])
            self.assertEqual(run.call_args.args[-1], tidy)

    def test_a_game_window_is_not_cleared(self):
        terminal = self.go(self.make("cards"), [press("q")], tidy=True)
        self.assertNotIn("\x1b[3J", terminal.text)


class Closing(Case):
    @posix
    def test_close_signal_before_time_up_sends_one_cancel_and_removes_the_file(self):
        for number in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
            with self.subTest(number=number):
                self.sent.clear()
                before = signal.getsignal(number)
                made = self.make()
                terminal = self.go(made, [hang_up(number)])
                self.assertEqual(self.sent, [stoptime.CANCEL_TEXT])
                self.assertTrue(terminal.exited)
                self.assertFalse(runs.pane_path(made.id).exists())
                self.assertEqual(signal.getsignal(number), before)

    @posix
    def test_close_signal_after_time_up_sends_nothing_more(self):
        self.go(self.make(minutes=1), [wait(60), hang_up()])
        self.assertEqual(self.sent, ["Time is up. Next: open the report"])

    @posix
    def test_a_run_overdue_at_a_close_sends_time_up_not_cancel(self):
        def close():
            signal.raise_signal(signal.SIGHUP)

        self.go(self.make(minutes=1), [(9999, close)])
        self.assertEqual(self.sent, ["Time is up. Next: open the report"])

    def test_a_terminal_that_went_away_closes_the_pane(self):
        made = self.make()
        terminal = FakeTerminal([wait(0.1)])
        sizes = [(48, 14)]
        def size():
            if sizes:
                return sizes.pop()
            raise OSError("not a terminal")

        terminal.size = size
        pane.run(made, terminal, terminal.clock, self.notifier, self.chimer)
        self.assertEqual(self.sent, [stoptime.CANCEL_TEXT])
        self.assertTrue(terminal.exited)
        self.assertFalse(runs.pane_path(made.id).exists())

    def test_every_read_waits_so_a_gone_terminal_does_not_spin(self):
        terminal = self.go(self.make(), [wait(0.1), wait(0.1), press("e")])
        self.assertEqual(terminal.timeouts, [games.FRAME_S] * 3)

    def test_terminal_is_restored_after_an_error(self):
        made = self.make()

        def fail():
            raise RuntimeError("boom")

        terminal = FakeTerminal([(0.1, fail)])
        with self.assertRaises(RuntimeError):
            pane.run(made, terminal, terminal.clock, self.notifier, self.chimer)
        self.assertTrue(terminal.exited)
        self.assertFalse(runs.pane_path(made.id).exists())

    def test_windows_close_event_asks_to_stop_and_waits_for_the_pane(self):
        calls, stopped, finished = [], [], threading.Event()
        finished.set()
        kernel32 = types.SimpleNamespace(
            SetConsoleCtrlHandler=lambda handler, add: calls.append((handler, add)))
        fake = types.SimpleNamespace(
            WinDLL=lambda *a, **k: kernel32, c_int=int, c_uint32=int,
            WINFUNCTYPE=lambda *types_: (lambda function: function))
        with mock.patch.object(term, "WINDOWS", True), \
                mock.patch.object(pane, "ctypes", fake):
            restore = pane._watch_close(lambda: stopped.append(True), finished)
        handler = calls[0][0]
        self.assertEqual(handler(0), 0)  # Ctrl+C is not a close
        self.assertEqual(stopped, [])
        self.assertEqual(handler(2), 1)
        self.assertEqual(stopped, [True])
        restore()
        self.assertEqual(calls, [(handler, 1), (handler, 0)])


class Abandoned(Case):
    def test_abandoned_pane_waits_for_g(self):
        made, seen = self.make(abandoned=True), []
        terminal = self.go(made, [press("enter", "e", "q", "esc"), wait(30),
                                  self.saw(made, seen), press("g"),
                                  self.saw(made, seen), press("e")])
        for line in ABANDONED:
            self.assertIn(line, terminal.text)
        self.assertEqual(seen[0].state, "abandoned")
        self.assertEqual((seen[1].state, seen[1].pid), ("running", os.getpid()))
        self.assertEqual(seen[1].ends_at, seen[1].ready_at + 25 * 60)
        self.assertIn("25 min left", terminal.text)
        self.assertEqual(self.sent, [])
        self.assertIsNone(runs.load(made.id))

    def test_one_minute_is_singular(self):
        made = self.make(abandoned=True, minutes=1)
        terminal = self.go(made, [wait(59), wait(1)])
        self.assertIn("Press g to start 1 minute.", terminal.text)

    def test_untouched_for_60_seconds_it_closes_and_removes_the_file(self):
        made = self.make(abandoned=True)
        self.go(made, [wait(59), wait(1)])
        self.assertFalse(runs.pane_path(made.id).exists())
        self.assertEqual(self.sent, [])

    @posix
    def test_closing_it_sends_nothing(self):
        made = self.make(abandoned=True)
        self.go(made, [hang_up()])
        self.assertEqual(self.sent, [])
        self.assertFalse(runs.pane_path(made.id).exists())

    def test_g_starts_no_second_timer(self):
        for claimed in (True, False):  # counting, or still being opened
            with self.subTest(claimed=claimed):
                made, seen = self.make(abandoned=True), []
                other = self.make()
                if claimed:
                    runs.claim(other.id, os.getpid(), START)
                terminal = self.go(made, [press("g"), self.saw(made, seen),
                                          wait(60)])
                self.assertEqual(seen[0].state, "abandoned")
                self.assertIn("A timer is already running.", terminal.text)
                self.assertIsNotNone(runs.load(other.id))
                self.assertIsNone(runs.load(made.id))
                runs.remove(other.id)

    def test_it_leaves_the_file_when_another_pane_started_it(self):
        made = self.make(abandoned=True)

        def other_pane_takes_it():
            runs.revive(made.id, os.getppid(), START)

        for steps in ([(1.0, other_pane_takes_it)],
                      [(0.1, other_pane_takes_it), press("g")]):
            self.go(made, steps)
            self.assertEqual(runs.load(made.id).pid, os.getppid())
            taken = runs.load(made.id)
            taken.state, taken.pid = "abandoned", 0
            runs.save(taken)

    def test_an_abandoned_game_still_opens_for_the_command_run_by_hand(self):
        made = self.make("dot", abandoned=True)
        terminal = self.go(made, [press("q")])
        self.assertIn(games.Dot.START[0], terminal.text)
        self.assertNotIn("No timer", terminal.text)
        self.assertIsNone(runs.load(made.id))


class GameRun(Case):
    def test_game_end_removes_the_file(self):
        for kind in ("dot", "maze", "cards"):
            with self.subTest(kind=kind):
                made = self.make(kind)
                launcher = self.dir / f"pane-{made.id}.sh"
                launcher.write_text("x", encoding="utf-8")
                terminal = self.go(made, [press("1"), wait(200)])
                self.assertTrue(terminal.exited)
                self.assertFalse(runs.pane_path(made.id).exists())
                self.assertFalse(launcher.exists())
                self.assertEqual((self.sent, self.chimes), ([], []))

    def test_back_to_is_cleaned_before_it_is_drawn(self):
        made = self.make("dot")
        made.back_to = "send‮ it"
        runs.save(made)
        terminal = self.go(made, [press("x"), wait(games.DOT_S),
                                  wait(games.BACK_TO_S)])
        self.assertIn("Back to: send it", terminal.text)
        self.assertNotIn("‮", terminal.text)


class Main(Case):
    def run_main(self, made):
        os.environ["BRAIN_FOG_HORN_DIR"] = str(self.root / "elsewhere")
        with mock.patch.object(pane, "run") as run, \
                mock.patch.object(term, "Terminal") as terminal:
            self.assertEqual(
                pane.main(["--dir", str(self.dir), "--run", made]), 0)
        self.assertEqual(os.environ["BRAIN_FOG_HORN_DIR"], str(self.dir))
        return run, terminal

    def test_games_get_a_steady_clock_and_timers_the_wall_clock(self):
        for kind, clock in (("dot", time.monotonic), ("focus", time.time),
                            ("check", time.time)):
            made = self.make(kind)
            run, terminal = self.run_main(made.id)
            self.assertEqual(run.call_args.args[:3],
                             (made, terminal.return_value, clock))
            self.assertEqual(run.call_args.args[3:5],
                             (pane.notify.notify, pane.notify.chime))
            self.assertIs(run.call_args.kwargs["raiser"], pane.notify.front)

    def test_a_missing_file_ends_without_touching_the_terminal(self):
        self.dir.mkdir(parents=True)
        launcher = self.dir / "pane-abc.command"
        launcher.write_text("x", encoding="utf-8")
        run, terminal = self.run_main("abc")
        run.assert_not_called()
        terminal.assert_not_called()
        self.assertFalse(launcher.exists())


if __name__ == "__main__":
    unittest.main()
