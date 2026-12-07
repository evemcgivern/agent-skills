"""Pane files, the ready handshake and the wakeup turn."""

import ctypes
import dataclasses
import json
import os
import subprocess
import sys
import threading
import time
import types
import unittest
from unittest import mock

from pane_base import NoLaunch

import runs

DEAD = 2 ** 22 + 12345  # above the highest process id of macOS and Linux


class Files(NoLaunch):
    def test_create_writes_a_waiting_file_with_only_its_fields(self):
        pane = runs.create("focus", minutes=25, then="open the report", now=100.0)
        self.assertRegex(pane.id, r"^[0-9a-f]{8}$")
        data = json.loads(runs.pane_path(pane.id).read_text(encoding="utf-8"))
        self.assertEqual(set(data), {f.name for f in dataclasses.fields(runs.Pane)})
        self.assertEqual(data["state"], "waiting")
        self.assertEqual(runs.load(pane.id), pane)

    def test_bad_files_load_as_none(self):
        self.dir.mkdir(parents=True)
        good = dataclasses.asdict(runs.Pane(id="aa", kind="dot"))
        for content in ("{", "[]", "{}", json.dumps(dict(good, id="bb")),
                        json.dumps(dict(good, kind="other")),
                        json.dumps(dict(good, state="other")),
                        json.dumps(dict(good, pid="1")),
                        json.dumps(dict(good, ends_at=float("inf"))),
                        json.dumps(dict(good, extra=1))):
            runs.pane_path("aa").write_text(content, encoding="utf-8")
            self.assertIsNone(runs.load("aa"), content)
        self.assertIsNone(runs.load("missing"))
        self.assertIsNone(runs.load("../aa"))

    def test_remove_takes_the_launchers_too(self):
        pane = runs.create("dot")
        launchers = [self.dir / f"pane-{pane.id}{end}" for end in (".command", ".cmd", ".sh")]
        for path in launchers:
            path.write_text("x", encoding="utf-8")
        runs.remove(pane.id)
        self.assertEqual([p for p in [runs.pane_path(pane.id), *launchers] if p.exists()], [])

    def test_reading_does_not_make_the_data_folder(self):
        self.assertEqual(runs.sweep(), 0)
        self.assertIsNone(runs.running_timer())
        self.assertIsNone(runs.take_missed_time_up())
        runs.remove("deadbeef")
        self.assertFalse(self.dir.exists())

    def test_no_launch_fails_a_test_that_starts_a_program(self):
        module = types.ModuleType("starter")
        module.subprocess = subprocess

        class Starts(NoLaunch):
            def runTest(self):
                self.block(module)
                try:
                    module.subprocess.run(["true"])
                except Exception:
                    pass  # code under test that swallows errors

        result = unittest.TestResult()
        Starts().run(result)
        self.assertEqual(len(result.failures), 1)
        self.assertIs(module.subprocess, subprocess)


class Handshake(NoLaunch):
    def test_claim_then_wait_ready(self):
        pane = runs.create("dot")
        threading.Timer(0.2, runs.claim, (pane.id, os.getpid(), time.time())).start()
        self.assertTrue(runs.wait_ready(pane.id, wait=2.0))
        self.assertEqual(runs.load(pane.id).state, "running")

    def test_claim_starts_the_clock_of_a_timer_only(self):
        timer = runs.create("focus", minutes=5, then="x")
        game = runs.create("dot")
        self.assertEqual(runs.claim(timer.id, 7, 1000.0), "running")
        self.assertEqual(runs.claim(game.id, 8, 1000.0), "running")
        timer, game = runs.load(timer.id), runs.load(game.id)
        self.assertEqual((timer.pid, timer.ready_at, timer.ends_at), (7, 1000.0, 1300.0))
        self.assertEqual((game.pid, game.ends_at), (8, 0.0))

    def test_a_second_claim_does_not_take_the_pane(self):
        pane = runs.create("dot")
        runs.claim(pane.id, 7, 1000.0)
        self.assertEqual(runs.claim(pane.id, 8, 1001.0), "gone")
        self.assertEqual(runs.load(pane.id).pid, 7)

    def test_late_claim_after_give_up_is_abandoned(self):
        pane = runs.create("focus", minutes=5, then="x")
        self.assertFalse(runs.wait_ready(pane.id, wait=0.2))
        self.assertEqual(runs.claim(pane.id, os.getpid(), time.time()), "abandoned")
        self.assertEqual(runs.load(pane.id).ends_at, 0.0)   # no timer started

    def test_claim_on_a_removed_file_is_gone(self):
        self.assertEqual(runs.claim("deadbeef", 1, time.time()), "gone")
        pane = runs.create("dot")
        runs.remove(pane.id)
        self.assertEqual(runs.claim(pane.id, 1, time.time()), "gone")
        self.assertFalse(runs.pane_path(pane.id).exists())
        self.assertFalse(runs.wait_ready(pane.id, wait=0.1))


class OneTimer(NoLaunch):
    def test_one_timer_at_a_time(self):
        first, _ = runs.start_timer("focus", 25, "a", False, replace=False)
        runs.claim(first.id, os.getpid(), time.time())
        new, running = runs.start_timer("check", 10, "", False, replace=False)
        self.assertIsNone(new)
        self.assertEqual(running.id, first.id)
        new, _ = runs.start_timer("focus", 5, "b", False, replace=True)
        self.assertIsNone(runs.load(first.id))
        self.assertEqual(new.then, "b")

    def test_two_threads_start_one_timer(self):   # both claim at once
        gate = threading.Barrier(2)
        results = []

        def go():
            gate.wait()
            new, running = runs.start_timer("focus", 5, "x", False, replace=False)
            if new:
                runs.claim(new.id, os.getpid(), time.time())
            results.append((new, running))

        threads = [threading.Thread(target=go) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(10)
        self.assertEqual(len(list(self.dir.glob("pane-*.json"))), 1)
        self.assertEqual(sorted(new is None for new, _ in results), [False, True])

    def test_a_start_that_was_given_up_does_not_block(self):
        pane = runs.create("focus", minutes=5, then="x", now=1000.0)
        new, waiting = runs.start_timer("focus", 5, "y", False, False, now=1001.0)
        self.assertEqual((new, waiting.id), (None, pane.id))
        self.assertEqual(runs.minutes_left(waiting, 1001.0), 5)
        new, _ = runs.start_timer("focus", 5, "y", False, False, now=1007.0)
        self.assertIsNotNone(new)

    def test_running_timer_ignores_games_and_waiting_files(self):
        game = runs.create("dot")
        runs.claim(game.id, os.getpid(), time.time())
        runs.create("focus", minutes=5, then="x")
        dead = runs.create("focus", minutes=5, then="x")
        runs.claim(dead.id, DEAD, time.time())
        self.assertIsNone(runs.running_timer())
        live = runs.create("check", minutes=10)
        runs.claim(live.id, os.getpid(), time.time())
        self.assertEqual(runs.running_timer().id, live.id)

    def test_minutes_left_rounds_up(self):
        pane = runs.Pane(id="a", kind="focus", ends_at=1000.0)
        self.assertEqual(runs.minutes_left(pane, 1000.0 - 61), 2)
        self.assertEqual(runs.minutes_left(pane, 999.0), 1)
        self.assertEqual(runs.minutes_left(pane, 2000.0), 1)


class Leftovers(NoLaunch):
    def running(self, pid):
        pane = runs.create("focus", minutes=5, then="x")
        runs.claim(pane.id, pid, time.time())
        return pane

    def test_sweep_removes_dead_and_stale_panes(self):
        now = time.time()
        dead, alive = self.running(DEAD), self.running(os.getpid())
        launcher = self.dir / f"pane-{dead.id}.command"
        launcher.write_text("x", encoding="utf-8")
        stale = runs.create("dot", now=now - 601)
        fresh = runs.create("dot", now=now - 10)
        broken, new_broken = self.dir / "pane-x.json", self.dir / "pane-y.json"
        for path in (broken, new_broken):
            path.write_text("{", encoding="utf-8")
        os.utime(broken, (now - 601, now - 601))
        self.assertEqual(runs.sweep(now), 3)
        for gone in (runs.pane_path(dead.id), launcher, runs.pane_path(stale.id), broken):
            self.assertFalse(gone.exists(), gone.name)
        for kept in (runs.pane_path(alive.id), runs.pane_path(fresh.id), new_broken):
            self.assertTrue(kept.exists(), kept.name)

    def test_sweep_removes_old_json_that_is_not_a_pane(self):
        now = time.time()
        self.dir.mkdir(parents=True)
        fields = dataclasses.asdict(runs.Pane(id="aa", kind="focus", then="typed text"))
        contents = {"aa": json.dumps(dict(fields, extra=1)), "bb": "[1]",
                    "cc": "[" * 100000}
        for pane_id, content in contents.items():
            runs.pane_path(pane_id).write_text(content, encoding="utf-8")
        self.assertEqual(runs.sweep(now), 0)  # still new
        for pane_id in contents:
            os.utime(runs.pane_path(pane_id), (now - 601, now - 601))
        self.assertEqual(runs.sweep(now), 3)
        self.assertEqual(list(self.dir.glob("pane-*.json")), [])

    def test_sweep_leaves_a_folder_with_a_pane_name(self):
        folder = self.dir / "pane-dd.json"
        folder.mkdir(parents=True)
        os.utime(folder, (0, 0))
        self.assertEqual(runs.sweep(), 0)
        self.assertTrue(folder.is_dir())

    def test_a_huge_pid_in_a_file_is_a_dead_pane(self):
        pane = self.running(2 ** 40)
        self.assertIsNone(runs.running_timer())
        self.assertEqual(runs.sweep(), 1)
        self.assertFalse(runs.pane_path(pane.id).exists())

    def test_missed_time_up_is_taken_once(self):
        pane = runs.create("focus", minutes=1, then="x"); runs.claim(pane.id, os.getpid(), 0.0)
        pane = runs.load(pane.id); pane.state, pane.timeup_at = "timeup", 60.0; runs.save(pane)
        self.assertEqual(runs.take_missed_time_up(61.0).id, pane.id)
        self.assertIsNone(runs.take_missed_time_up(62.0))

    def test_missed_time_up_needs_a_live_pane(self):
        pane = self.running(DEAD)
        pane = runs.load(pane.id)
        pane.state = "timeup"
        runs.save(pane)
        self.assertIsNone(runs.take_missed_time_up())

    def test_pid_alive(self):
        self.assertTrue(runs.pid_alive(os.getpid()))
        for pid in (0, -1, DEAD, 2 ** 80):
            self.assertFalse(runs.pid_alive(pid), pid)

    def test_pid_alive_never_asks_windows_about_an_impossible_pid(self):
        kernel = mock.Mock()
        kernel.OpenProcess.side_effect = ctypes.ArgumentError("int too long to convert")
        with mock.patch.object(sys, "platform", "win32"), mock.patch(
                "ctypes.windll", types.SimpleNamespace(kernel32=kernel), create=True):
            for pid in (0, -1, 2 ** 31, 2 ** 32, 2 ** 80):
                self.assertFalse(runs.pid_alive(pid), pid)
        kernel.OpenProcess.assert_not_called()

    def test_pid_alive_on_windows_reads_the_exit_code(self):
        for handle, code, expected in ((5, 259, True), (5, 0, False), (0, 259, False)):
            kernel = mock.Mock()
            kernel.OpenProcess.return_value = handle

            def exit_code(_handle, out, code=code):
                out._obj.value = code
                return 1

            kernel.GetExitCodeProcess.side_effect = exit_code
            with mock.patch.object(sys, "platform", "win32"), mock.patch(
                    "ctypes.windll", types.SimpleNamespace(kernel32=kernel), create=True):
                self.assertEqual(runs.pid_alive(42), expected)
            kernel.OpenProcess.assert_called_once_with(0x1000, False, 42)
            self.assertEqual(kernel.CloseHandle.call_count, 1 if handle else 0)


class WakeupTurn(NoLaunch):
    def test_wakeup_turn_alternates_and_holds_only_next(self):
        self.assertEqual([runs.next_game() for _ in range(3)], ["dot", "maze", "dot"])
        self.assertEqual(json.loads((self.dir / "wakeup.json").read_text()), {"next": "maze"})

    def test_a_bad_turn_file_reads_as_dot(self):
        self.dir.mkdir(parents=True)
        for content in ("{", "[1]", '{"next": "cards"}'):
            (self.dir / "wakeup.json").write_text(content, encoding="utf-8")
            self.assertEqual(runs.next_game(), "dot", content)

    def test_another_programs_turn_file_is_left_alone(self):
        self.dir.mkdir(parents=True)
        (self.dir / "wakeup.json").write_text('{"alarm": "07:00"}', encoding="utf-8")
        self.assertEqual(runs.next_game(), "dot")
        self.assertEqual((self.dir / "wakeup.json").read_text(), '{"alarm": "07:00"}')


if __name__ == "__main__":
    unittest.main()
