"""The CHECK-IN box: one box, one setting. Off until the user sets minutes."""

import json
import time

from focus_base import Base

import settings  # noqa: E402  (focus_base sets the import path)

WORDS = ("diagnos", "disorder", "burnout", "anxiety", "depress", "medical",
         "symptom", "adhd", "treat", "cure", "health", "therapy")


class Setting(Base):
    def test_off_until_minutes_are_set(self):
        self.assertEqual(settings.load()["checkin_minutes"], 0)
        self.assertIn("off", self.fog("checkin").stdout)
        self.write_state(checkin={"last": time.time() - 99999, "sid": "", "at": 0})
        self.assertIsNone(self.say("hello", session_id="a"))
        self.assertIsNone(self.say("hello again", session_id="a"))

    def test_set_and_stop(self):
        done = self.fog("checkin", "--minutes", "45")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("every 45 minutes", done.stdout)
        self.assertEqual(settings.load()["checkin_minutes"], 45)
        self.assertIn("every 45 minutes", self.fog("checkin").stdout)
        self.assertIn("off", self.fog("checkin", "--off").stdout)
        self.assertEqual(settings.load()["checkin_minutes"], 0)

    def test_minutes_outside_the_range_are_refused(self):
        for minutes in ("0", "4", "601", "-5"):
            done = self.fog("checkin", "--minutes", minutes)
            self.assertEqual(done.returncode, 1, minutes)
            self.assertEqual(done.stderr.strip(),
                             "Not saved: pick from 5 to 600 minutes.", minutes)
        self.assertFalse((self.dir / "settings.json").exists())

    def test_not_a_number_is_a_usage_error(self):
        done = self.fog("checkin", "--minutes", "soon")
        self.assertEqual(done.returncode, 2)
        self.assertIn("Not saved", done.stderr)

    def test_setting_starts_the_clock(self):
        self.fog("checkin", "--minutes", "45")
        self.assertLess(time.time() - self.state()["checkin"]["last"], 30)
        self.assertIsNone(self.say("hello", session_id="a"))


class Box(Base):
    def on(self, minutes=45, ago_minutes=50):
        settings.save(checkin_minutes=minutes, top3=False)
        self.write_state(checkin={"last": time.time() - ago_minutes * 60,
                                  "sid": "", "at": 0})

    def test_appears_on_the_next_message_after_the_minutes(self):
        self.on()
        out = self.say("fix the login bug", session_id="a")
        text = self.text(out)
        self.assertIn("╔═ CHECK-IN ", text)
        self.assertIn("low, medium or high", " ".join(text.replace("║", " ").split()))
        self.assertIn("break", text)
        note = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Carry on with the user's message", note)
        self.assertEqual(set(out), {"systemMessage", "hookSpecificOutput"})

    def test_not_before_the_minutes_are_up(self):
        self.on(ago_minutes=10)
        self.assertIsNone(self.say("hello", session_id="a"))

    def test_not_repeated_until_the_next_interval(self):
        self.on()
        self.assertTrue(self.say("one", session_id="a"))
        self.assertIsNone(self.say("two", session_id="a"))
        self.assertIsNone(self.say("three", session_id="b"))

    def test_the_clock_starts_at_the_first_message_if_there_is_none(self):
        settings.save(checkin_minutes=45, top3=False)
        self.assertIsNone(self.say("hello", session_id="a"))
        self.assertTrue(self.state()["checkin"]["last"])

    def test_it_never_holds_or_changes_the_message(self):
        self.on()
        out = self.say("hello", session_id="a")
        for word in ("decision", "block", "continue", "updatedInput"):
            self.assertNotIn(word, out)

    def test_two_sessions_at_once_show_one_box(self):
        import threading
        self.on()
        shown = []

        def go(sid):
            shown.append(self.say("hi", session_id=sid))

        threads = [threading.Thread(target=go, args=(f"s{n}",)) for n in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len([s for s in shown if s]), 1)


class AfterTop3(Base):
    """A TOP 3 box asks a question, so the check-in waits a full interval."""

    def on(self):
        settings.save(checkin_minutes=45, top3=True)
        self.write_state(checkin={"last": time.time() - 50 * 60, "sid": "", "at": 0})
        self.session(1)

    def test_no_check_in_right_after_the_start_box(self):
        self.on()
        self.assertIn("TOP 3", self.text(self.hook("SessionStart", source="startup",
                                                   session_id="a")))
        self.assertIsNone(self.say("fix the login bug", session_id="a"))
        self.assertLess(time.time() - self.state()["checkin"]["last"], 30)

    def test_no_check_in_beside_the_first_message_box(self):
        self.on()
        self.fog("top3")
        self.fog("top3", "--yes")
        self.due()  # the commands above restarted the interval
        out = self.text(self.say("hello", session_id="a"))
        self.assertIn("TOP 3", out)
        self.assertNotIn("CHECK-IN", out)
        self.assertEqual(self.state()["checkin"]["sid"], "")  # nothing was asked
        self.assertLess(time.time() - self.state()["checkin"]["last"], 30)

    def due(self):
        self.write_state(**dict(self.state(), checkin={
            "last": time.time() - 50 * 60, "sid": "", "at": 0}))

    def saved(self):
        self.on()
        self.fog("top3")
        self.fog("top3", "--yes")
        self.due()

    def test_a_check_in_shows_when_the_saved_items_are_all_done(self):
        self.saved()
        (self.root / "claude" / "projects" / "-work" / "sess-1.jsonl").unlink()
        out = self.text(self.say("hello", session_id="a"))
        self.assertNotIn("TOP 3", out)
        self.assertIn("CHECK-IN", out)

    def test_a_check_in_shows_when_number_1_is_this_session(self):
        self.saved()
        out = self.text(self.say("hello", session_id="sess-1"))
        self.assertNotIn("TOP 3", out)
        self.assertIn("CHECK-IN", out)


class Answers(Base):
    def asked(self, sid="a"):
        settings.save(checkin_minutes=45, top3=False)
        self.write_state(checkin={"last": time.time() - 3000, "sid": "", "at": 0})
        self.assertTrue(self.say("start", session_id=sid))

    def test_medium_and_high_get_their_own_reply(self):
        for answer, wanted in (("medium", "Look away from the screen for 15 to 30 seconds."),
                               ("High.", "Good energy.")):
            self.asked()
            out = self.say(answer, session_id="a")
            text = " ".join(self.text(out).replace("║", " ").split())
            self.assertIn(wanted, text)
            self.assertIn("already handled this message",
                          out["hookSpecificOutput"]["additionalContext"])
            self.write_state(checkin={"last": time.time() - 3000, "sid": "", "at": 0})

    def test_low_suggests_a_waiting_permission_prompt_first(self):
        self.session(1, 20, reply="Short?")
        self.fog("wait-you", "atlas", "click Finish")
        self.dir.joinpath("board.md").write_text(
            "# Board\n\n## Waiting on you\n\n- [ ] needs your OK. Only noted, nothing"
            " approved or blocked. Answer in that session. · tool: Bash · "
            "session: ps1 · since 2020-01-01 10:00 · id: abcd\n", encoding="utf-8")
        self.asked()
        text = " ".join(self.text(self.say("low", session_id="a")).split())
        self.assertIn("One small thing is waiting", text)
        self.assertRegex(text, r"Board \d+: needs your OK")
        self.assertIn('A short break may help. Say "take a break".', text)
        self.assertNotIn("Short?", text)

    def test_low_else_the_newest_short_question(self):
        self.session(1, 90, reply="A short one?")
        self.session(2, 20, reply="Newest short?")
        self.session(3, 5, reply="This question is far too long to count as a small"
                                 " thing to answer quickly, so it is left out? ok")
        self.asked()
        text = " ".join(self.text(self.say("low", session_id="a")).split())
        self.assertIn("Newest short?", text)
        self.assertNotIn("p2:", text)
        self.assertNotIn("p3", text)

    def test_low_with_nothing_small_offers_a_break(self):
        self.asked()
        text = " ".join(self.text(self.say("low", session_id="a")).split())
        self.assertNotIn("One small thing", text)
        self.assertIn('A short break may help. Say "take a break".', text)

    def test_take_a_break(self):
        self.asked()
        text = " ".join(self.text(self.say("Take a break", session_id="a")).split())
        self.assertIn("╔═ BREAK TIME", text)
        self.assertIn("You can still type.", " ".join(text.replace("║", " ").split()))

    def test_ignore_shows_nothing_and_tells_the_agent_nothing(self):
        self.asked()
        self.assertIsNone(self.say("ignore", session_id="a"))

    def test_dismiss_records_the_closed_box(self):
        import focus
        for word in focus.DISMISS:
            with self.subTest(word=word):
                self.asked("s1")
                at = time.time()
                out = focus.on_prompt({"session_id": "s1", "prompt": word}, now=at)
                self.assertIsNone(out)  # no box and no note
                check = self.state()["checkin"]
                self.assertEqual((check["sid"], check["closed"], check["closed_at"]),
                                 ("", "s1", at))

    def test_a_late_dismiss_records_no_closed_box(self):
        self.asked("s1")
        state = self.state()
        state["checkin"]["at"] -= 3600
        self.write_state(**state)
        self.assertIsNone(self.say("no", session_id="s1"))
        check = self.state()["checkin"]
        self.assertEqual(check["sid"], "")  # the old box is still closed
        self.assertNotIn("closed", check)

    def test_energy_answer_records_no_closed_box(self):
        self.asked("s1")
        self.say("medium", session_id="s1")
        self.assertNotIn("closed", self.state()["checkin"])

    def test_clean_state_keeps_closed_only_as_text_and_time(self):
        state = settings.clean_state({"checkin": {"last": 1.0, "sid": "", "at": 0.0,
                                                  "closed": "s1", "closed_at": 5.0}})
        self.assertEqual(state["checkin"]["closed"], "s1")
        self.assertEqual(state["checkin"]["closed_at"], 5.0)
        state = settings.clean_state({"checkin": {"closed": 3, "closed_at": "x"}})
        self.assertNotIn("closed", state["checkin"])

    def test_low_is_ordinary_talk_unless_a_box_was_just_shown(self):
        settings.save(checkin_minutes=45, top3=False)
        self.write_state(checkin={"last": time.time(), "sid": "", "at": 0})
        for word in ("low", "medium", "high", "break", "ignore"):
            self.assertIsNone(self.say(word, session_id="a"), word)

    def test_only_the_next_message_counts(self):
        self.asked()
        self.say("let me finish this first", session_id="a")
        self.assertIsNone(self.say("low", session_id="a"))

    def test_another_session_cannot_answer(self):
        self.asked("a")
        self.assertIsNone(self.say("low", session_id="b"))

    def test_an_old_box_is_not_answered(self):
        self.asked()
        state = self.state()
        state["checkin"]["at"] -= 3600
        self.write_state(**state)
        out = self.say("low", session_id="a")
        self.assertIsNone(out)

    def test_the_answer_is_not_stored(self):
        self.session(1, 20, reply="Short?")
        for answer in ("low", "medium", "high", "break"):
            self.asked()
            self.say(answer, session_id="a")
            for name in ("focus.json", "settings.json"):
                path = self.dir / name
                if path.exists():
                    content = path.read_text().lower()
                    for word in ("low", "medium", "high", "break", "energy"):
                        self.assertNotIn(word, content, (name, answer))
            self.write_state(checkin={"last": time.time() - 3000, "sid": "", "at": 0})
        self.assertEqual(set(self.state()["checkin"]), {"last", "sid", "at"})

    def test_no_health_words_in_any_box(self):
        self.session(1, 20, reply="Short?")
        boxes = []
        for answer in ("low", "medium", "high", "break"):
            self.asked()
            boxes.append(self.text(self.say(answer, session_id="a")))
        self.asked()
        import focus
        boxes += [" ".join(focus.CAT_ONE), " ".join(focus.CAT_THREE)]
        for text in boxes:
            for word in WORDS:
                self.assertNotIn(word, text.lower())


class WithTheTop3(Base):
    def test_the_check_in_waits_after_the_top_3_box(self):
        self.session(1, 90)
        self.session(2, 30)
        self.start()
        self.say("yes")
        settings.save(checkin_minutes=45)
        state = self.state()
        state["checkin"] = {"last": time.time() - 3000, "sid": "", "at": 0.0}
        self.write_state(**state)
        text = self.text(self.say("hello", session_id="elsewhere"))
        self.assertIn("Your #1 is", text)
        self.assertNotIn("CHECK-IN", text)

    def test_checkin_commands_are_documented_forms(self):
        import fog
        for args in (["checkin"], ["checkin", "--off"], ["checkin", "--minutes", "45"],
                     ["checkin", "--json"]):
            fog.parser().parse_args(args)
        self.assertEqual(json.loads(self.fog("checkin", "--json").stdout),
                         {"checkin_minutes": 0})
