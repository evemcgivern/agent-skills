"""The focus timer and check mode. Pure: time and input are passed in."""

import unittest

import pane_base

import runs
import stoptime
from term import Key, Mouse

KEYS = ["g = switch now", "m = 5 more minutes", "e = close"]


def focus_timer(minutes=25, then="open the report", sound=False):
    return stoptime.Timer(runs.Pane(id="a", kind="focus", minutes=minutes,
                                    then=then, sound=sound))


def check_timer():
    return stoptime.Timer(runs.Pane(id="a", kind="check",
                                    minutes=stoptime.CHECK_MINUTES))


def time_up_timer(**fields):
    timer = focus_timer(minutes=1, **fields)
    timer.start(-60.0)
    timer.tick(0.0)
    return timer


def notices(actions):
    return [a for a in actions if a.startswith("notify:")]


class TimerTest(pane_base.NoLaunch):
    def test_start_sets_the_end_and_asks_to_save(self):
        timer = focus_timer(minutes=25)
        self.assertEqual(timer.start(10.0), ["save"])
        self.assertEqual((timer.pane.state, timer.pane.ends_at), ("running", 1510.0))

    def test_countdown_copy(self):
        timer = focus_timer()
        timer.start(0.0)
        self.assertEqual(timer.frame(48, 12, 0.0),
                         ["██████████ 25 min left", "Then: open the report", "", "e = close"])
        check = check_timer()
        check.start(0.0)
        self.assertEqual(check.frame(48, 12, 0.0),
                         ["██████████ 10 min left", "Study check", "", "e = close"])

    def test_time_up_notifies_once_and_changes_the_pane(self):
        timer = focus_timer(minutes=25, then="open the report")
        timer.start(0.0)
        self.assertEqual(timer.tick(1499.0), [])
        self.assertEqual(timer.tick(1500.0),
                         ["notify:Time is up. Next: open the report", "front", "save"])
        self.assertEqual(timer.tick(1501.0), [])
        self.assertIn("Time is up.", timer.frame(48, 12, 1501.0))
        self.assertEqual((timer.pane.state, timer.pane.timeup_at,
                          timer.pane.missed_shown), ("timeup", 1500.0, False))

    def test_chime_only_when_sound_is_on(self):
        timer = focus_timer(minutes=1, sound=True)
        timer.start(0.0)
        self.assertEqual(timer.tick(60.0),
                         ["notify:Time is up. Next: open the report", "front", "chime", "save"])
        self.assertEqual(timer.tick(61.0), [])
        quiet = focus_timer(minutes=1)
        quiet.start(0.0)
        self.assertNotIn("chime", quiet.tick(60.0))

    def test_five_more_twice_then_only_go_and_end(self):
        timer = focus_timer(minutes=1)
        timer.start(0.0)
        timer.tick(60.0)
        self.assertEqual(timer.frame(48, 12, 60.0)[-3:], KEYS)
        self.assertEqual(timer.feed([Key("m")], 61.0), ["save"])
        self.assertEqual((timer.pane.state, timer.pane.ends_at), ("running", 361.0))
        self.assertIn("██████████ 5 min left", timer.frame(48, 12, 61.0))
        timer.tick(361.0)
        timer.feed([Key("m")], 362.0)
        timer.tick(662.0)
        self.assertEqual(timer.frame(48, 12, 663.0)[-3:], ["", KEYS[0], KEYS[2]])
        self.assertEqual(timer.feed([Key("m")], 664.0), [])
        self.assertEqual(timer.pane.more_used, stoptime.MORE_MAX)

    def test_each_time_up_sends_one_notification(self):
        timer = focus_timer(minutes=1)
        timer.start(0.0)
        actions = []
        for second in range(0, 800):
            actions += timer.tick(float(second))
            actions += timer.feed([Key("m")], float(second))
        self.assertEqual(len(notices(actions)), 3)

    def test_go_shows_the_then_line_large_then_closes_and_runs_nothing(self):
        timer = time_up_timer()
        self.assertEqual(timer.feed([Key("g")], 1.0), ["save"])
        self.assertTrue(timer.pane.missed_shown)  # answered: not repeated in chat
        self.assertEqual(timer.frame(48, 12, 2.0), ["open the report"])
        self.assertEqual(timer.bold, {0})
        self.assertEqual(timer.feed([Key("e"), Key("m"), Key("g")], 2.0), [])
        self.assertEqual(timer.tick(4.9), [])
        self.assertFalse(timer.done)
        self.assertEqual(timer.tick(1.0 + stoptime.GO_SHOW_S), ["close"])
        self.assertTrue(timer.done)
        self.assertEqual(timer.tick(9.0), [])

    def test_end_at_time_up_closes_with_nothing_else(self):
        timer = time_up_timer()
        self.assertEqual(timer.feed([Key("e")], 1.0), ["close"])
        self.assertTrue(timer.done)
        self.assertEqual(timer.cancel(), [])

    def test_closing_before_time_up_sends_one_cancel(self):
        timer = focus_timer(minutes=25)
        timer.start(0.0)
        self.assertEqual(timer.cancel(), ["notify:Focus run cancelled.", "close"])
        self.assertTrue(timer.done)
        self.assertEqual(timer.cancel(), [])

    def test_closing_at_time_up_sends_nothing(self):
        self.assertEqual(time_up_timer().cancel(), ["close"])

    def test_other_keys_are_ignored(self):
        timer = time_up_timer()
        for key in ("enter", "esc", "q", "space", "5", "x"):
            self.assertEqual(timer.feed([Key(key)], 1.0), [])
        running = focus_timer()
        running.start(0.0)
        for key in ("enter", "esc", "q", "g", "m"):
            self.assertEqual(running.feed([Key(key)], 1.0), [])
        self.assertFalse(timer.done or running.done)

    def test_e_before_time_up_ends_without_a_notification(self):
        timer = focus_timer(minutes=25)
        timer.start(0.0)
        self.assertEqual(timer.feed([Key("e")], 5.0), ["close"])
        self.assertEqual(timer.tick(1500.0), [])

    def test_a_press_on_a_label_works_like_its_key(self):
        timer = time_up_timer()
        row = timer.frame(48, 12, 1.0).index(KEYS[0])
        for event in (Mouse("press", len(KEYS[0]), row), Mouse("press", 0, row - 1),
                      Mouse("drag", 0, row), Mouse("release", 0, row),
                      Mouse("press", 0, row + 3), Mouse("press", 40, row + 1)):
            self.assertEqual(timer.feed([event], 1.0), [], event)
        self.assertEqual(timer.feed([Mouse("press", 4, row + 1)], 1.0), ["save"])
        self.assertEqual(timer.pane.more_used, 1)
        # The old rows are gone until the next frame is drawn.
        self.assertEqual(timer.feed([Mouse("press", 0, row)], 1.0), [])
        row = timer.frame(48, 12, 2.0).index("e = close")
        self.assertEqual(timer.feed([Mouse("press", 0, row)], 2.0), ["close"])

    def test_the_bar_empties_with_the_minutes(self):
        for timer in (focus_timer(minutes=10), check_timer()):
            timer.start(0.0)
            self.assertEqual(timer.frame(48, 12, 240.0)[0], "██████░░░░ 6 min left")
            self.assertEqual(timer.frame(48, 12, 599.0)[0], "█░░░░░░░░░ 1 min left")

    def test_five_more_starts_the_bar_again(self):
        timer = time_up_timer()
        timer.feed([Key("m")], 1.0)
        self.assertEqual(timer.frame(48, 12, 1.0)[0], "██████████ 5 min left")
        self.assertEqual(timer.frame(48, 12, 181.0)[0], "████░░░░░░ 2 min left")

    def test_after_a_raise_keys_count_only_after_3_quiet_seconds(self):
        timer = focus_timer(minutes=1)
        timer.start(0.0)
        timer.tick(60.0)
        timer.raised(True)
        every = [Key("g"), Key("m"), Key("e")]
        self.assertEqual(timer.feed(every, 60.0), [])  # typed before the change
        timer.tick(65.0)  # a slow system: the 3 seconds count from here
        # Still typing: each dropped key or click starts the 3 seconds again.
        for second in (65.0, 67.9, 70.8, 73.7):
            timer.tick(second)
            self.assertEqual(timer.feed(every, second), [], second)
        row = timer.frame(48, 12, 74.0).index(KEYS[2])
        self.assertEqual(timer.feed([Mouse("press", 0, row)], 76.6), [])
        self.assertEqual(timer.feed([], 79.0), [])  # no input restarts nothing
        self.assertEqual(timer.feed([Key("x")], 79.0), [])  # any key does
        self.assertEqual(timer.feed([Key("e")], 81.9), [])
        self.assertEqual(timer.feed([Key("e")], 85.0), ["close"])

    def test_keys_work_at_once_where_the_window_stays_put(self):
        timer = time_up_timer()
        timer.raised(False)
        self.assertEqual(timer.feed([Key("e")], 0.0), ["close"])

    def test_redraws_once_a_minute(self):
        timer = focus_timer(minutes=25)
        timer.start(0.0)
        self.assertEqual(timer.frame(48, 12, 61.0), timer.frame(48, 12, 119.0))

    def test_time_up_is_in_words(self):
        timer = time_up_timer()
        frame = timer.frame(48, 12, 1.0)
        self.assertEqual(frame, ["Time is up.", "Next: open the report", "", *KEYS])
        self.assertNotIn("\x1b", "".join(frame))
        self.assertEqual(timer.bold, set())

    def test_the_pane_says_if_the_notification_was_sent(self):
        timer = time_up_timer()
        timer.notified(True)
        self.assertIn("Notification sent.", timer.frame(48, 12, 1.0))
        timer.notified(False)
        self.assertIn("The notification could not be sent.", timer.frame(48, 12, 1.0))
        timer.feed([Key("m")], 1.0)
        timer.tick(301.0)
        self.assertEqual(timer.frame(48, 12, 301.0),
                         ["Time is up.", "Next: open the report", "", *KEYS])

    def test_check_mode_offers_only_end_and_its_fixed_text(self):
        timer = check_timer()
        timer.start(0.0)
        timer.tick(600.0)
        self.assertEqual(timer.feed([Key("m")], 601.0), [])
        self.assertEqual(timer.feed([Key("g")], 601.0), [])
        self.assertEqual(timer.feed([Key("e")], 602.0), ["close"])

    def test_check_time_up_holds_the_check_in_and_points_to_chat(self):
        timer = check_timer()
        timer.start(0.0)
        self.assertEqual(timer.tick(600.0),
                         ["notify:10 minutes in. Where are you?", "front", "save",
                          "hold_checkin"])
        self.assertEqual(timer.tick(601.0), [])
        self.assertEqual(timer.frame(48, 12, 601.0),
                         [stoptime.CHECK_TEXT, 'Answer in chat: "where am I?"', "",
                          "e = close"])

    def test_focus_time_up_does_not_hold_the_check_in(self):
        timer = focus_timer(minutes=1)
        timer.start(0.0)
        self.assertNotIn("hold_checkin", timer.tick(60.0))

    def test_time_up_after_a_long_gap_notifies_once(self):
        timer = focus_timer(minutes=1)
        timer.start(0.0)
        self.assertEqual(len(notices(timer.tick(9999.0))), 1)
        self.assertEqual(timer.tick(10000.0), [])

    def test_then_text_is_shown_without_control_characters(self):
        timer = time_up_timer(then="\x1b[31mred\x1b[0m\nline\x07 $(x)")
        self.assertIn("Next: red line $(x)", timer.frame(48, 12, 1.0))
        timer.feed([Key("g")], 1.0)
        self.assertEqual(timer.frame(48, 12, 1.0), ["red line $(x)"])

    def test_long_then_text_wraps_and_stays_whole(self):
        then = "open the quarterly report and read the second section " + "報" * 30
        timer = time_up_timer(then=then)
        timer.feed([Key("g")], 1.0)
        frame = timer.frame(30, 12, 1.0)
        self.assertEqual("".join(frame).replace(" ", ""), then.replace(" ", ""))
        self.assertTrue(all(stoptime.term._fit(line, 30) == line for line in frame))
        self.assertEqual(timer.bold, set(range(len(frame))))

    def test_a_very_long_then_is_cut_and_time_up_stays(self):
        timer = focus_timer(minutes=1, then="read the next part " * 60)
        timer.start(0.0)
        running = timer.frame(48, 14, 0.0)
        self.assertEqual((running[0], running[-1]), ("██████████ 1 min left", "e = close"))
        self.assertTrue(running[-3].endswith("..."))
        timer.tick(60.0)
        timer.notified(True)
        frame = timer.frame(48, 14, 60.0)
        self.assertEqual(len(frame), 14)
        self.assertEqual((frame[0], frame[-3:]), ("Time is up.", KEYS))
        self.assertIn("Notification sent.", frame)
        self.assertTrue(frame[-6].endswith("..."))
        self.assertTrue(all(stoptime.term._fit(line, 48) == line for line in frame))
        timer.feed([Key("g")], 61.0)
        large = timer.frame(48, 14, 61.0)
        self.assertEqual(len(large), 14)
        self.assertTrue(large[-1].endswith("..."))
        self.assertEqual(timer.bold, set(range(14)))

    def test_a_small_window_says_so_and_still_times_up(self):
        timer = focus_timer(minutes=1)
        timer.start(0.0)
        self.assertEqual(timer.frame(5, 12, 0.0), [stoptime.TOO_SMALL])
        self.assertEqual(timer.frame(48, 2, 0.0), [stoptime.TOO_SMALL])
        self.assertEqual(len(notices(timer.tick(60.0))), 1)
        self.assertEqual(timer.frame(17, 12, 60.0), [stoptime.TOO_SMALL])


if __name__ == "__main__":
    unittest.main()
