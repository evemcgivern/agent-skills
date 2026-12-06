"""Fixes after the independent review, and the cat in the box. Synthetic data."""

import json
import threading
import time
import unittest

from focus_base import Base, SKILL

import settings  # noqa: E402  (focus_base sets the import path)
import focus  # noqa: E402
import focus_hook  # noqa: E402

README = (SKILL / "README.md").read_text(encoding="utf-8")
SKILL_TEXT = (SKILL / "SKILL.md").read_text(encoding="utf-8")
SECURITY = (SKILL.parent.parent.parent.parent / "SECURITY.md").read_text(encoding="utf-8")


def flat(text):
    return " ".join(text.replace("║", " ").split())


class OnlyNewSessions(Base):
    def test_no_box_for_resume_fork_clear_compact_or_no_source(self):
        for number, minutes in ((1, 90), (2, 60), (3, 30)):
            self.session(number, minutes)
        for source in ("resume", "fork", "clear", "compact", "", None):
            with self.subTest(source=source):
                fields = {} if source is None else {"source": source}
                self.assertIsNone(self.hook("SessionStart", **fields))
        self.assertIsNone(self.state_or_none())
        self.assertTrue(self.start())  # a real new session still shows it

    def state_or_none(self):
        path = self.dir / "focus.json"
        return json.loads(path.read_text()) if path.exists() else None

    def test_yes_after_a_resume_is_not_swallowed(self):
        for number, minutes in ((1, 90), (2, 60)):
            self.session(number, minutes)
        self.hook("SessionStart", source="resume")
        for message in ("yes", "2,1", "ignore"):
            self.assertIsNone(self.say(message, session_id="me2"), message)
        state = self.state_or_none() or {}
        self.assertNotIn("top3", state)


class CheckInWords(Base):
    def asked(self, sid="a"):
        settings.save(checkin_minutes=45, top3=False)
        self.write_state(checkin={"last": time.time() - 3000, "sid": "", "at": 0})
        self.assertTrue(self.say("start", session_id=sid))

    def test_other_words_and_dismissals_show_and_tell_nothing(self):
        for message in focus.DISMISS + ("ignore the warnings", "energy low", "a break",
                                        "breaking", "ok", "yes", "highly", "low on disk"):
            self.asked()
            self.assertIsNone(self.say(message, session_id="a"), message)

    def test_dismissals_are_not_energy_answers(self):
        self.assertEqual(set(focus.DISMISS), {"no", "skip", "ignore", "ignore it"})
        for message in focus.DISMISS:
            self.asked()
            self.say(message, session_id="a")
            self.assertEqual(self.state()["checkin"]["sid"], "")
            self.assertIsNone(self.say("low", session_id="a"))  # the box is closed

    def test_exactly_these_words_answer_and_the_message_is_not_held_back(self):
        for message, wanted in (("low", "A short break may help"),
                                ("Medium.", "Then carry on."), ("HIGH!", "Good energy."),
                                ("take a break", "You can still type."),
                                ("Break", "You can still type.")):
            self.asked()
            out = self.say(message, session_id="a")
            self.assertIn(wanted, flat(self.text(out)), message)
            note = out["hookSpecificOutput"]["additionalContext"]
            self.assertIn("treat it as that answer", note)
            self.assertIn("The box is the whole reply. Add nothing.", note)

    def test_accepted_words_are_the_ones_documented(self):
        self.assertEqual(focus.ENERGY, ("low", "medium", "high"))
        self.assertEqual(set(focus.BREAK), {"break", "take a break"})
        for text in (README, SKILL_TEXT):
            for word in focus.BREAK + focus.DISMISS + focus.ENERGY:
                self.assertIn(f'"{word}"', text)
            self.assertIn("low, medium or high", text)
            self.assertNotIn("energy low", text)
        self.assertNotIn("energy low", SECURITY)

    def test_the_suggested_top_3_only_takes_yes_an_order_or_ignore(self):
        for number, minutes in ((1, 90), (2, 60)):
            self.session(number, minutes)
        for message in ("ok", "y", "no", "skip", "sure", "okay", "yes please"):
            self.start()
            self.assertIsNone(self.say(message), message)
            self.assertNotIn("top3", self.state())
            state = self.state()
            state.pop("seen", None)
            self.write_state(**state)


class NumbersBoundary(Base):
    def fill(self, last):
        self.dir.mkdir(parents=True, exist_ok=True)
        now = int(time.time())
        (self.dir / "numbers.json").write_text(json.dumps(
            {str(n): [f"line:{n:016x}", now] for n in range(1, last + 1)}))

    def keys(self):
        return [int(k) for k in json.loads((self.dir / "numbers.json").read_text())]

    def test_never_past_999_and_the_board_keeps_working(self):
        self.fill(999)
        self.session(1, 30)
        for _ in range(2):
            done = self.fog("board")
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(done.stderr, "")
            self.assertIn("p1", done.stdout)
        self.assertLessEqual(max(self.keys()), 999)
        self.assertEqual(len(self.keys()), 999)

    def test_a_number_is_given_up_to_999(self):
        self.fill(998)
        self.session(1, 30)
        self.assertEqual(self.fog("board").returncode, 0)
        self.assertEqual(max(self.keys()), 999)

    def test_a_file_that_already_went_past_999_is_repaired(self):
        self.fill(999)
        data = json.loads((self.dir / "numbers.json").read_text())
        data["1000"] = ["line:ffff", int(time.time())]
        (self.dir / "numbers.json").write_text(json.dumps(data))
        self.session(1, 30)
        done = self.fog("board")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertLessEqual(max(self.keys()), 999)


class TwoSessionStarts(Base):
    def setUp(self):
        super().setUp()
        for number, minutes in ((1, 90), (2, 60), (3, 30)):
            self.session(number, minutes)

    def test_each_session_keeps_its_own_suggestion(self):
        self.assertTrue(self.start(session_id="A"))
        self.assertTrue(self.start(session_id="B"))
        self.assertEqual(set(self.state()["suggest"]), {"A", "B"})
        out = self.say("yes", session_id="A")
        self.assertIn("Saved. Your top 3 for today", self.text(out))
        self.assertEqual(set(self.state()["suggest"]), {"B"})
        self.assertIn("Saved.", self.text(self.say("1,2,3", session_id="B")))

    def test_the_slots_are_bounded_and_old_ones_go(self):
        now = time.time()
        old = {f"old{n}": {"at": now - 99999, "keys": ["k"]} for n in range(3)}
        self.write_state(suggest=old)
        for n in range(15):
            self.start(session_id=f"s{n}")
        slots = self.state()["suggest"]
        self.assertLessEqual(len(slots), settings.SUGGEST_MAX)
        self.assertNotIn("old0", slots)
        self.assertIn("s14", slots)  # the newest stays


class Silent(Base):
    def test_a_bad_numbers_file_writes_nothing_to_stderr(self):
        self.session(1, 90)
        self.session(2, 30)
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "numbers.json").write_text('{"1": ["x"]}')
        out = self.start()  # self.hook() asserts that stderr is empty
        self.assertTrue(out)
        self.assertNotIn("(board", self.text(out))  # no number that is not on file
        self.say("yes")
        self.assertTrue(self.hook("UserPromptSubmit", session_id="other",
                                  prompt="hi"))


class ShownList(Base):
    def test_yes_and_order_save_the_list_that_was_shown(self):
        for number, minutes in ((1, 300), (2, 200), (3, 100)):
            self.session(number, minutes)
        self.fog("top3")
        self.session(4, 900)  # waited longest, but was never shown
        done = self.fog("top3", "--order", "2,1,3")
        self.assertEqual(done.returncode, 0, done.stderr)
        items = json.loads(self.fog("top3", "--json").stdout)["items"]
        self.assertEqual([i["topic"] for i in items], ["p2", "p1", "p3"])

    def test_yes_needs_a_list_that_was_shown(self):
        self.session(1)
        for args in (["--yes"], ["--order", "1"]):
            done = self.fog("top3", *args)
            self.assertEqual(done.returncode, 1, args)
            self.assertIn("Not saved", done.stderr)
            self.assertIn("show my top 3", done.stderr)
        self.assertFalse((self.dir / "focus.json").exists())


class CutOff(Base):
    def leftovers(self):
        return sorted(p.name for p in self.dir.iterdir()
                      if p.name.endswith((".lock", ".tmp")))

    def test_a_slow_worker_is_stopped_before_it_writes(self):
        self.dir.mkdir()
        wrote = []

        def slow():
            time.sleep(0.5)
            settings.update_state(lambda state: wrote.append(1))

        focus_hook.within(0.1, slow, grace=1.0)
        self.assertEqual(wrote, [])
        self.assertEqual(self.leftovers(), [])

    def test_a_cut_off_write_is_dropped_and_leaves_no_lock_or_temp_file(self):
        self.dir.mkdir()

        def busy():
            settings.update_state(lambda state: time.sleep(0.4) or state.update(
                seen={"x": time.time()}))

        focus_hook.within(0.1, busy, grace=2.0)
        self.assertEqual(self.leftovers(), [])
        self.assertNotIn("seen", settings.read_state())

    def test_the_wait_and_the_grace_fit_in_the_hook_limit(self):
        self.assertLess(focus_hook.WAIT_S + focus_hook.GRACE_S + 1, 8)  # hooks.json


class Cats(Base):
    def test_all_boxes_have_equal_width_and_the_double_frame(self):
        for title, lines in (("CHECK-IN", focus.CAT_ONE), ("CHECK-IN", focus.CAT_THREE),
                             ("BREAK TIME", focus.CAT_BREAK)):
            rows = focus.frame(title, lines)
            self.assertEqual(len({len(r) for r in rows}), 1, title)
            self.assertEqual(len(rows[0]), focus.INNER + 4)
            self.assertTrue(rows[0].startswith(f"╔═ {title} ═"))
            self.assertTrue(rows[0].endswith("╗") and rows[-1].startswith("╚"))
            for row in rows[1:-1]:
                self.assertTrue(row.startswith("║ ") and row.endswith(" ║"))
            for line in lines:
                self.assertLessEqual(len(line), focus.INNER, line)

    def test_the_art_is_as_specified(self):
        self.assertIn(r" /\_/\ ".rstrip(), focus.CAT_ONE[0])
        self.assertIn("( -.- )  Time for a break?", focus.CAT_ONE[1])
        self.assertIn(" > ^ <   How is your energy?", focus.CAT_ONE[2])
        self.assertIn(" =^.^=  Energy check.", focus.CAT_THREE[0])
        self.assertEqual(focus.CAT_BREAK[0].strip(), r"/\_/\ ".strip())
        self.assertIn("( -.- )  zzz", focus.CAT_BREAK[1])
        self.assertIn(".-(  >o<  )-.", focus.CAT_BREAK[2])
        self.assertIn("(___________)", focus.CAT_BREAK[3])
        self.assertIn("A short break. This seat stays warm.", focus.CAT_BREAK[5])
        self.assertIn("You can still type.", focus.CAT_BREAK[6])

    def test_the_pictures_are_even_and_fit_the_box(self):
        for name, rows in (("clock", focus.CLOCK), ("cat bed", focus.CAT_BREAK[:4])):
            self.assertEqual(len({len(r) for r in rows}), 1, name)  # one width
        for name, picture in (("clock", focus.CLOCK), ("sun", focus.SUN),
                              ("break cat", focus.CAT_BREAK), ("cat one", focus.CAT_ONE),
                              ("cat three", focus.CAT_THREE)):
            for row in picture:
                self.assertLessEqual(len(row), focus.INNER, (name, row))

    def test_the_clock_is_round_and_reads_three_oclock(self):
        rows = focus.CLOCK
        centre = next(r for r in rows if "+" in r)
        hub = centre.index("+")
        # 9 and 3 sit on the hub's row, the same distance from the hub, and the
        # walls are the same distance from them.
        self.assertEqual(hub - centre.index("9"), centre.index("3") - hub)
        self.assertEqual(centre.index("9") - centre.index("|"),
                         centre.rindex("|") - centre.index("3"))
        self.assertTrue(centre[hub + 1:].lstrip().startswith("--"))  # the hand to 3
        top = next(r for r in rows if "12" in r)
        low = next(r for r in rows if "6" in r)
        self.assertEqual(top.index("12") + 1, hub)
        self.assertEqual(low.index("6"), hub)
        # Every row is centred on the hub, and the top half mirrors the bottom half.
        for row in rows:
            self.assertEqual(len(row.rstrip()) - 1 + (len(row) - len(row.lstrip())),
                             2 * hub, row)
        for above, below in zip(rows, reversed(rows)):
            self.assertEqual(len(above) - len(above.lstrip()),
                             len(below) - len(below.lstrip()))

    def test_the_bed_lines_up_on_the_right(self):
        body, bed = focus.CAT_BREAK[2].rstrip(), focus.CAT_BREAK[3].rstrip()
        self.assertEqual(len(body), len(bed))
        self.assertTrue(body.endswith("."))
        self.assertTrue(bed.endswith(")"))
        self.assertEqual(body.index("("), bed.index("(") + 2)

    def test_the_art_only_names_the_words_that_work(self):
        for lines in (focus.CAT_ONE, focus.CAT_THREE):
            self.assertIn("Say low, medium or high.", flat(" ".join(lines)))
        self.assertIn('"take a break"', flat(" ".join(focus.CAT_THREE)))
        self.assertIn("ignore", " ".join(focus.CAT_ONE))

    def test_no_timer_is_claimed(self):
        text = " ".join(focus.CAT_BREAK).lower()
        for word in ("5 minutes", "minutes", "timer", "ticking"):
            self.assertNotIn(word, text)

    def due(self):
        settings.save(checkin_minutes=45, top3=False)
        self.write_state(**dict(self.state_or_empty(), checkin={
            "last": time.time() - 3000, "sid": "", "at": 0}))

    def state_or_empty(self):
        path = self.dir / "focus.json"
        return json.loads(path.read_text()) if path.exists() else {}

    def test_cat_one_and_cat_three_take_turns(self):
        shown = []
        for n in range(4):
            self.due()
            text = self.text(self.say("hello", session_id=f"s{n}"))
            self.assertIn("╔═ CHECK-IN ", text)
            shown.append("Time for a break?" in text)
            self.assertEqual(not shown[-1], "Energy check." in text)
        self.assertEqual(shown, [True, False, True, False])

    def test_only_a_counter_is_stored(self):
        self.due()
        self.say("hello", session_id="a")
        self.due()
        self.say("hello", session_id="b")
        self.assertEqual(self.state()["cats"], 2)
        self.assertNotIn("Energy check", (self.dir / "focus.json").read_text())

    def test_take_a_break_shows_the_break_time_cat(self):
        self.due()
        self.say("hello", session_id="a")
        out = self.say("take a break", session_id="a")
        text = self.text(out)
        self.assertIn("╔═ BREAK TIME ", text)
        self.assertIn("zzz", text)
        self.assertIn("You can still type.", flat(text))
        self.assertNotIn("CHECK-IN", text)
        self.assertIn("already handled this message",
                      out["hookSpecificOutput"]["additionalContext"])

    def test_the_break_box_does_not_move_the_alternation(self):
        self.due()
        self.say("hello", session_id="a")
        before = self.state()["cats"]
        self.say("take a break", session_id="a")
        self.assertEqual(self.state()["cats"], before)

    def test_the_cat_boxes_never_block(self):
        self.due()
        out = self.say("hello", session_id="a")
        self.assertEqual(set(out), {"systemMessage", "hookSpecificOutput"})
        self.assertNotIn("decision", out)


if __name__ == "__main__":
    unittest.main()
