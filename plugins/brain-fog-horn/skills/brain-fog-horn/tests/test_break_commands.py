"""The fog.py commands that open a break or a timer pane. No pane is opened:
`opener.open_pane` is a fake that claims the pane file as the pane would."""

import contextlib
import io
import json
import os
import platform
import sys
import threading
import time
import unittest
from datetime import datetime
from unittest import mock

import pane_base

import fog
import notify
import opener
import runs
import settings

SPLIT = opener.Way("tmux", "split pane")


class Commands(pane_base.NoLaunch):
    def setUp(self):
        super().setUp()
        self.opened = []  # (pane as written before opening, keep_focus)
        self.opens = True
        self.way = SPLIT
        for patch in (mock.patch.object(opener, "open_pane", self.open_pane),
                      mock.patch.object(notify, "can_notify", lambda: True),
                      mock.patch.object(notify, "can_chime", lambda: True)):
            patch.start()
            self.addCleanup(patch.stop)

    def open_pane(self, pane_id, keep_focus):
        self.opened.append((runs.load(pane_id), keep_focus))
        argv = opener.pane_argv(sys.executable, self.dir, pane_id)
        opener.write_launcher(self.dir, pane_id, argv, platform.system())
        if not self.opens:
            return opener.NONE
        claim = threading.Timer(0.1, runs.claim, (pane_id, os.getpid(), time.time()))
        claim.start()
        self.addCleanup(claim.join)
        return self.way

    def run_cmd(self, argv, opens=True):
        self.opens = opens
        args = fog.parser().parse_args(argv)
        return args.run(args)

    def main(self, *argv):
        """(exit code, stdout, stderr) of fog.main, in process."""
        out, err = (io.TextIOWrapper(io.BytesIO(), encoding="utf-8") for _ in range(2))
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = fog.main(list(argv))
            except SystemExit as stop:
                code = stop.code
        texts = []
        for stream in (out, err):
            stream.flush()
            texts.append(stream.buffer.getvalue().decode("utf-8"))
        return (code, *texts)

    def pane(self):
        return self.opened[-1][0]

    # check mode

    def test_check_json_started(self):
        result, lines = self.run_cmd(["focus", "--check", "--json"])
        self.assertEqual({k: result[k] for k in ("started", "mode", "minutes", "opened")},
                         {"started": True, "mode": "check", "minutes": 10,
                          "opened": "split pane"})
        self.assertIs(result["notify"], True)
        self.assertIsNotNone(datetime.fromisoformat(result["ends_at"]).utcoffset())
        self.assertEqual(set(result), {"started", "mode", "minutes", "ends_at",
                                       "opened", "notify"})
        self.assertEqual(lines, ["Check timer: 10 minutes. Opened in a split pane."])
        self.assertTrue(self.opened[-1][1])  # the timer does not take the keyboard

    def test_check_does_not_start_over_a_focus_run(self):
        self.run_cmd(["focus", "--minutes", "25", "--", "open the report"])
        result, lines = self.run_cmd(["focus", "--check", "--json"])
        self.assertEqual(result, {"started": False, "mode": "check", "reason": "running",
                                  "running": "focus", "minutes_left": 25})
        self.assertEqual(lines, [
            "No check timer started: a focus run is running, 25 minutes left."])
        self.assertEqual(len(self.opened), 1)

    def test_check_over_a_check(self):
        self.run_cmd(["focus", "--check"])
        result, lines = self.run_cmd(["focus", "--check"])
        self.assertEqual(result["running"], "check")
        self.assertEqual(lines, [
            "No check timer started: a check timer is running, 10 minutes left."])

    def test_not_opened_says_no_timer_and_prints_a_command(self):
        result, lines = self.run_cmd(["focus", "--check"], opens=False)
        self.assertEqual(lines[0], "Nothing opened. No timer is running.")
        self.assertEqual(lines[1], "To start it, run this in a terminal:")
        self.assertNotIn("Opened", "\n".join(lines))
        pane = runs.load(self.pane().id)
        self.assertEqual(pane.state, "abandoned")
        self.assertIsNone(runs.running_timer())
        argv = opener.pane_argv(sys.executable, self.dir.absolute(), pane.id)
        windows = platform.system() == "Windows"
        by_hand = ["  " + line for line in opener.manual_lines(argv, windows)]
        self.assertEqual(lines[2:-1], by_hand)
        self.assertEqual(lines[-1], f"Or open: {result['launcher']}")
        self.assertEqual(result, {
            "started": False, "mode": "check", "reason": "not_opened",
            "command": opener.manual_command(argv, windows),
            "launcher": result["launcher"]})
        self.assertTrue(result["launcher"].startswith("file://"))
        self.assertIn(pane.id, result["launcher"])

    def test_a_pane_that_never_reports_ready_is_not_opened(self):
        with mock.patch.object(runs, "READY_WAIT_S", 0.2), \
                mock.patch.object(runs, "claim", lambda *a: "gone"):
            result, lines = self.run_cmd(["focus", "--check"])
        self.assertEqual(result["reason"], "not_opened")
        self.assertEqual(lines[0], "Nothing opened. No timer is running.")

    def test_a_launcher_left_to_run_by_hand_clears_nothing(self):
        def never_ready(pane_id, keep_focus):
            argv = opener.pane_argv("python3", self.dir, pane_id)
            opener.write_launcher(self.dir, pane_id, argv, platform.system())
            return opener.NONE

        # Only the macOS launcher can clear: checked on every system.
        with mock.patch.object(opener, "open_pane", never_ready), \
                mock.patch.object(platform, "system", lambda: "Darwin"):
            result, _ = self.run_cmd(["focus", "--check"])
        [launcher] = self.dir.glob("pane-*.command")
        self.assertTrue(result["launcher"].endswith(launcher.name))
        self.assertNotIn("--tidy", launcher.read_text(encoding="utf-8"))

    def test_no_launcher_file_means_no_link(self):
        with mock.patch.object(opener, "open_pane", lambda *a, **k: opener.NONE):
            result, lines = self.run_cmd(["focus", "--check"])
        self.assertIsNone(result["launcher"])
        self.assertNotIn("Or open:", "\n".join(lines))

    def test_check_json_through_main_is_one_object_and_exit_0(self):
        code, out, err = self.main("focus", "--check", "--json")
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(json.loads(out)["started"])

    def test_a_data_folder_that_cannot_be_written_is_exit_1(self):
        self.dir.write_text("a file, not a folder", encoding="utf-8")
        code, out, err = self.main("focus", "--check", "--json")
        self.assertEqual((code, out), (1, ""))
        self.assertTrue(err.startswith("Not saved ("), err)
        self.assertEqual(self.opened, [])

    # focus runs

    def test_focus_started(self):
        result, lines = self.run_cmd(["focus", "--minutes", "25", "--", "open the report"])
        self.assertEqual(lines, ["Opened in a split pane.",
                                 "Focus run: 25 minutes. Then: open the report."])
        self.assertEqual((result["started"], result["mode"], result["minutes"]),
                         (True, "focus", 25))
        self.assertEqual((self.pane().kind, self.pane().then, self.pane().sound),
                         ("focus", "open the report", False))

    def test_second_focus_asks_and_replace_replaces(self):
        self.run_cmd(["focus", "--minutes", "25", "--", "first"])
        first = self.pane().id
        result, lines = self.run_cmd(["focus", "--minutes", "5", "--", "second"])
        self.assertEqual(lines, [
            "A focus run is running: 25 minutes left. Replace it, or keep it?"])
        self.assertEqual(result, {"started": False, "mode": "focus", "reason": "running",
                                  "running": "focus", "minutes_left": 25})
        self.assertIsNotNone(runs.load(first))
        result, _ = self.run_cmd(["focus", "--minutes", "5", "--replace", "--", "second"])
        self.assertTrue(result["started"])
        self.assertIsNone(runs.load(first))
        self.assertEqual(runs.running_timer().then, "second")

    def test_focus_over_a_check_asks(self):
        self.run_cmd(["focus", "--check"])
        _, lines = self.run_cmd(["focus", "--minutes", "5", "--", "x"])
        self.assertEqual(lines, [
            "A check timer is running: 10 minutes left. Replace it, or keep it?"])

    def test_focus_not_opened(self):
        result, lines = self.run_cmd(["focus", "--minutes", "5", "--", "x"], opens=False)
        self.assertEqual((result["mode"], result["reason"]), ("focus", "not_opened"))
        self.assertEqual(lines[0], "Nothing opened. No timer is running.")

    def test_check_rejects_replace_and_minutes(self):
        for extra in (["--replace"], ["--minutes", "10"], ["--", "then"], ["--", ""]):
            with self.subTest(extra=extra):
                code, out, _ = self.main("focus", "--check", *extra)
                self.assertEqual((code, out), (2, ""))
        self.assertEqual(self.opened, [])

    def test_missing_then_is_refused(self):
        for extra in ([], ["--", ""], ["--", " \n "]):
            with self.subTest(extra=extra):
                code, out, err = self.main("focus", "--minutes", "25", *extra)
                self.assertEqual((code, out, err),
                                 (1, "", "Not started: say what to open next.\n"))
        self.assertEqual(self.opened, [])

    def test_minutes_from_1_to_240(self):
        for extra in ([], ["--minutes", "0"], ["--minutes", "241"]):
            with self.subTest(extra=extra):
                code, _, err = self.main("focus", *extra, "--", "x")
                self.assertEqual((code, err),
                                 (1, "Not started: pick from 1 to 240 minutes.\n"))
        self.assertEqual(self.opened, [])
        for minutes in ("1", "240"):
            result, _ = self.run_cmd(["focus", "--minutes", minutes, "--replace",
                                      "--", "x"])
            self.assertTrue(result["started"])

    def test_no_notification_is_said_at_the_start(self):
        with mock.patch.object(notify, "can_notify", lambda: False):
            result, lines = self.run_cmd(["focus", "--check"])
            self.assertIs(result["notify"], False)
            self.assertEqual(lines[1:], [
                "No notification can be sent here. Watch the pane."])
            _, lines = self.run_cmd(["focus", "--minutes", "5", "--replace", "--", "x"])
            self.assertEqual(lines[-1],
                             "No notification can be sent here. Watch the pane.")

    def test_a_run_replaced_before_it_opens_stays_removed(self):
        real = runs.start_timer
        others = []

        def replaced_at_once(*args):
            made = real(*args)
            others.append(real("focus", 5, "other", False, True)[0])
            return made

        for argv, mode in ((["focus", "--check"], "check"),
                           (["focus", "--minutes", "25", "--replace", "--", "x"],
                            "focus")):
            with self.subTest(mode=mode), \
                    mock.patch.object(runs, "start_timer", replaced_at_once):
                for pane_file in self.dir.glob("pane-*"):
                    pane_file.unlink()
                result, lines = self.run_cmd(argv)
                self.assertEqual(result, {"started": False, "mode": mode,
                                          "reason": "replaced"})
                self.assertEqual(lines, [
                    "Not started: another command replaced this timer."])
                self.assertEqual([p.name for p in self.dir.glob("pane-*.json")],
                                 [f"pane-{others[-1].id}.json"])
        self.assertEqual(self.opened, [])

    def test_a_game_file_removed_before_it_opens_is_not_restored(self):
        real = runs.create

        def removed_at_once(*args, **kwargs):
            made = real(*args, **kwargs)
            runs.remove(made.id)
            return made

        with mock.patch.object(runs, "create", removed_at_once):
            result, lines = self.run_cmd(["cards"])
        self.assertEqual(result, {"started": False, "mode": "cards",
                                  "reason": "replaced"})
        self.assertEqual(lines, ["Nothing opened."])
        self.assertEqual(list(self.dir.glob("pane-*")), [])
        self.assertEqual(self.opened, [])

    def test_one_minute_is_singular(self):
        _, lines = self.run_cmd(["focus", "--minutes", "1", "--", "x"])
        self.assertEqual(lines[1], "Focus run: 1 minute. Then: x.")
        _, lines = self.run_cmd(["focus", "--minutes", "5", "--", "y"])
        self.assertEqual(lines, [
            "A focus run is running: 1 minute left. Replace it, or keep it?"])
        _, lines = self.run_cmd(["focus", "--check"])
        self.assertEqual(lines, [
            "No check timer started: a focus run is running, 1 minute left."])

    def test_then_ending_in_a_period_gets_no_second_one(self):
        _, lines = self.run_cmd(["focus", "--minutes", "25", "--", "Open the report."])
        self.assertEqual(lines[1], "Focus run: 25 minutes. Then: Open the report.")

    # games

    def test_wakeup_alternates_and_names_pick_one(self):
        kinds = []
        for argv in (["wakeup"], ["wakeup", "maze"], ["wakeup", "maze"], ["wakeup"],
                     ["wakeup", "dot"], ["wakeup"]):
            self.run_cmd(argv)
            kinds.append(self.pane().kind)
        self.assertEqual(kinds, ["dot", "maze", "maze", "maze", "dot", "dot"])

    def test_opened_lines_of_the_games(self):
        for argv, line in (
                (["wakeup", "dot"],
                 "A dot moves for 30 seconds. Press any key there to start."),
                (["wakeup", "maze"],
                 "A small maze. It ends at the exit, or after 2 minutes."),
                (["cards"], "Three cards. Pick one there.")):
            with self.subTest(argv=argv):
                result, lines = self.run_cmd(argv)
                self.assertEqual(lines, ["Opened in a split pane.", line])
                self.assertTrue(result["started"])
                self.assertFalse(self.opened[-1][1])  # a game takes the keyboard

    def test_new_window_is_named(self):
        self.way = opener.Way("terminal", "new window")
        _, lines = self.run_cmd(["cards"])
        self.assertEqual(lines[0], "Opened in a new window.")

    def test_game_not_opened(self):
        result, lines = self.run_cmd(["cards"], opens=False)
        self.assertEqual(lines[:2], ["Nothing opened.",
                                     "To start it, run this in a terminal:"])
        self.assertEqual((result["started"], result["reason"]), (False, "not_opened"))

    def test_still_is_stored_in_the_pane_file(self):
        for argv, still in ((["wakeup", "dot", "--still"], True), (["wakeup", "dot"], False),
                            (["cards", "--still"], True), (["cards"], False)):
            with self.subTest(argv=argv):
                self.run_cmd(argv)
                self.assertIs(self.pane().still, still)

    def test_motion_off_makes_every_game_still_until_motion_on(self):
        _, lines = self.run_cmd(["motion", "--off"])
        self.assertEqual(lines,
                         ["Motion is off: games jump slowly and cards do not flip."])
        for argv in (["wakeup", "dot"], ["wakeup", "maze"], ["cards"]):
            self.run_cmd(argv)
            self.assertIs(self.pane().still, True)
        _, lines = self.run_cmd(["motion", "--on"])
        self.assertEqual(lines, ["Motion is on."])
        self.run_cmd(["cards"])
        self.assertIs(self.pane().still, False)

    # settings, next step, sweep

    def test_focus_sound_is_saved_in_settings_and_used_by_the_next_run(self):
        _, lines = self.run_cmd(["focus-sound", "--on"])
        self.assertEqual(lines, ["Focus sound is on: three chimes at time up."])
        self.assertIs(settings.load()["focus_sound"], True)
        self.run_cmd(["focus", "--minutes", "5", "--", "x"])
        self.assertIs(self.pane().sound, True)
        _, lines = self.run_cmd(["focus-sound", "--off"])
        self.assertEqual(lines, ["Focus sound is off."])
        self.run_cmd(["focus", "--minutes", "5", "--replace", "--", "x"])
        self.assertIs(self.pane().sound, False)

    def test_no_chime_is_said(self):
        with mock.patch.object(notify, "can_chime", lambda: False):
            _, lines = self.run_cmd(["focus-sound", "--on"])
        self.assertEqual(lines, ["Focus sound is on: three chimes at time up.",
                                 "No chime can play here."])

    def test_settings_keep_only_bools(self):
        self.assertEqual(
            settings.clean_settings({"focus_sound": "yes", "motion": 0}),
            settings.DEFAULTS)
        self.assertEqual(
            (settings.DEFAULTS["focus_sound"], settings.DEFAULTS["motion"]),
            (False, True))

    def test_back_to_is_the_newest_next_step_of_the_project(self):
        self.run_cmd(["cards"])
        self.assertEqual(self.pane().back_to, "")
        project = fog.default_project()
        for text, name in (("Next step: old one", project),
                           ("Next step:  write the intro", project),
                           ("Next step: elsewhere", "another-project")):
            self.assertEqual(self.fog("idea", text, "--project", name).returncode, 0)
        for argv in (["cards"], ["wakeup"], ["focus", "--minutes", "5", "--", "x"],
                     ["focus", "--check"]):
            with self.subTest(argv=argv):
                for pane_file in self.dir.glob("pane-*"):
                    pane_file.unlink()
                self.run_cmd(argv)
                self.assertEqual(self.pane().back_to, "write the intro")

    def test_no_line_says_delivered(self):
        lines = []
        for argv, opens in ((["focus", "--check"], True), (["focus", "--check"], True),
                            (["focus", "--minutes", "5", "--", "x"], True),
                            (["focus", "--minutes", "5", "--replace", "--", "x"], False),
                            (["cards"], True), (["focus-sound", "--on"], True)):
            lines += self.run_cmd(argv, opens=opens)[1]
        self.assertNotIn("deliver", "\n".join(lines).lower())

    def test_every_command_sweeps_leftovers_first(self):
        runs.save(runs.Pane(id="dead", kind="focus", then="x", state="running",
                            pid=0, created=time.time()))
        self.assertEqual(self.fog("where").returncode, 0)
        self.assertFalse(runs.pane_path("dead").exists())

    def test_a_sweep_that_fails_does_not_stop_the_command(self):
        with mock.patch.object(runs, "sweep", side_effect=RuntimeError("broken")):
            code, _, err = self.main("where")
        self.assertEqual((code, err), (0, ""))

    def test_then_text_never_reaches_the_command_or_launcher(self):
        then = "-zebra $(touch owned) `x` \"q\"\nsecond"
        result, lines = self.run_cmd(["focus", "--minutes", "5", "--", then], opens=False)
        self.assertNotIn("zebra", "\n".join(lines) + json.dumps(result))
        launchers = [p for p in self.dir.glob("pane-*") if p.suffix != ".json"]
        self.assertTrue(launchers)
        for path in launchers:
            self.assertNotIn("zebra", path.read_text(encoding="utf-8"))
        self.assertEqual(self.pane().then, "-zebra $(touch owned) `x` \"q\" second")


if __name__ == "__main__":
    unittest.main()
