"""The top 3, the pull back to number 1 and the settings file."""

import json
import re
import unittest

from focus_base import Base

import settings  # noqa: E402  (focus_base sets the import path)


DEFAULTS = {"top3": True, "checkin_minutes": 0, "focus_sound": False,
            "motion": True}


class SettingsFile(Base):
    def test_defaults_when_there_is_no_file(self):
        self.assertEqual(settings.load(), DEFAULTS)

    def test_bad_files_give_defaults_and_do_not_crash(self):
        self.dir.mkdir()
        for content in (b"", b"not json", b"[1, 2]", b'{"top3": "yes"}',
                        b'{"checkin_minutes": 3}', b'{"checkin_minutes": true}',
                        b'{"checkin_minutes": 99999}', b"\xff\xfe\x00",
                        b"[" * 100000, b" " * 70000 + b"{}"):
            with self.subTest(content=content[:20]):
                (self.dir / "settings.json").write_bytes(content)
                self.assertEqual(settings.load(), DEFAULTS)

    def test_one_good_part_is_kept(self):
        self.dir.mkdir()
        (self.dir / "settings.json").write_text('{"top3": false, "checkin_minutes": "x"}')
        self.assertEqual(settings.load(), dict(DEFAULTS, top3=False))

    def test_bad_state_file_is_ignored(self):
        self.dir.mkdir()
        (self.dir / "focus.json").write_text('{"top3": 5, "suggest": [], "seen": 3}')
        self.assertEqual(settings.read_state(), {})
        self.assertIsNone(self.start())  # no sessions: nothing to show, no crash

    def test_save_keeps_the_other_setting(self):
        settings.save(checkin_minutes=45)
        settings.save(top3=False)
        self.assertEqual(settings.load(),
                         dict(DEFAULTS, top3=False, checkin_minutes=45))


class Commands(Base):
    def test_top3_off_and_on(self):
        done = self.fog("top3", "--off")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(settings.load()["top3"], False)
        self.session(1)
        self.assertIn("Top 3 is off", self.fog("top3").stdout)
        self.assertIsNone(self.start())
        self.assertIsNone(self.say("hello"))
        self.fog("top3", "--on")
        self.assertTrue(settings.load()["top3"])

    def test_suggestion_then_yes_sets_the_longest_waiting_three(self):
        for number, minutes in ((1, 300), (2, 200), (3, 100), (4, 50)):
            self.session(number, minutes)
        out = self.fog("top3").stdout
        self.assertIn('Say "yes" to keep these', out)
        for place, topic in ((1, "p1"), (2, "p2"), (3, "p3")):
            self.assertRegex(out, rf"{place}\. {topic}  \(\d+ (min|hours?)\)")
        self.assertNotIn("p4", out)
        done = self.fog("top3", "--order", "2,1,3")
        self.assertEqual(done.returncode, 0, done.stderr)
        shown = self.fog("top3", "--json")
        items = json.loads(shown.stdout)["items"]
        self.assertEqual([i["topic"] for i in items], ["p2", "p1", "p3"])
        self.assertTrue(all("number" in i for i in items))
        self.assertIn("Your top 3 for today", self.fog("top3").stdout)

    def test_a_bad_order_is_refused(self):
        self.session(1)
        self.session(2)
        for order in ("1,1", "3,1,2", "x"):
            done = self.fog("top3", "--order", order)
            self.assertEqual(done.returncode, 1, order)
            self.assertIn("Not saved", done.stderr)
        self.assertFalse((self.dir / "focus.json").exists())

    def test_ignore_means_no_top_3_today(self):
        self.session(1)
        self.fog("top3", "--ignore")
        self.assertIsNone(self.start())
        self.assertIn("no top 3 today", self.fog("top3").stdout)

    def test_numbers_are_the_board_numbers(self):
        self.session(1, 90)
        self.session(2, 30)
        self.fog("top3")
        self.fog("top3", "--yes")
        number = json.loads(self.fog("top3", "--json").stdout)["items"][0]["number"]
        board = json.loads(self.fog("board", "--json").stdout)
        by_topic = {i["topic"]: i["number"] for i in board["you"]}
        self.assertEqual(by_topic["p1"], number)
        back = self.fog("back", "--", str(number))
        self.assertEqual(back.returncode, 0, back.stderr)

    def test_parse_of_documented_forms(self):
        import fog
        for args in (["top3"], ["top3", "--off"], ["top3", "--order", "2,1,3"],
                     ["top3", "--yes"], ["top3", "--ignore"], ["top3", "--json"]):
            fog.parser().parse_args(args)


class SessionStart(Base):
    def test_suggests_and_waits_for_an_answer(self):
        self.session(1, 120)
        self.session(2, 60)
        out = self.start()
        text = self.text(out)
        self.assertTrue(text.startswith("brain-fog-horn:\n╔═ TOP 3 "), text)
        self.assertIn("to keep these", text)
        self.assertIn('Say "yes"', text)
        self.assertEqual(set(out), {"systemMessage", "hookSpecificOutput"})
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "SessionStart")
        self.assertEqual(list(self.state()["suggest"]), ["me"])

    def test_nothing_waiting_shows_nothing(self):
        self.assertIsNone(self.start())

    def test_compact_does_not_show_it(self):
        self.session(1)
        self.assertIsNone(self.hook("SessionStart", source="compact"))

    def test_the_list_lasts_until_the_end_of_the_day(self):
        self.session(1, 90)
        self.session(2, 30)
        self.start()
        self.say("yes")
        again = self.text(self.hook("SessionStart", session_id="two", source="startup"))
        self.assertIn("Your top 3 for today", again)
        self.assertNotIn("keep these", again)
        state = self.state()
        state["top3"]["day"] = "2000-01-01"
        self.write_state(**state)
        self.assertIn("keep these", self.text(
            self.hook("SessionStart", session_id="three", source="startup")))

    def test_a_finished_item_leaves_the_list(self):
        self.session(1, 90)
        self.session(2, 30)
        self.start()
        self.say("yes")
        self.fog("board-done", "--", "1")
        again = self.text(self.hook("SessionStart", session_id="two", source="startup"))
        self.assertIn("Your top 3 for today", again)
        self.assertEqual(len(re.findall(r"║ \d\. ", again)), 1)

    def test_not_today_item_leaves_the_list(self):
        self.session(1, 90)
        self.start()
        self.say("yes")
        self.fog("not-today", "--", "1")
        self.assertIsNone(self.hook("SessionStart", session_id="two", source="startup"))


class Answers(Base):
    def suggested(self):
        for number, minutes in ((1, 90), (2, 60), (3, 30)):
            self.session(number, minutes)
        self.start()

    def test_yes_saves_it(self):
        self.suggested()
        out = self.say("Yes.")
        self.assertIn("Saved. Your top 3 for today", self.text(out))
        self.assertEqual(len(self.state()["top3"]["keys"]), 3)
        self.assertIn("already handled this message",
                      out["hookSpecificOutput"]["additionalContext"])
        self.assertNotIn("suggest", self.state())

    def test_a_reorder_saves_that_order(self):
        self.suggested()
        keys = self.state()["suggest"]["me"]["keys"]
        self.say("2, 1, 3")
        self.assertEqual(self.state()["top3"]["keys"], [keys[1], keys[0], keys[2]])

    def test_ignore_saves_an_empty_list_for_today(self):
        self.suggested()
        self.assertIn("No top 3 today", self.text(self.say("ignore")))
        self.assertEqual(self.state()["top3"]["keys"], [])

    def test_other_words_are_not_an_answer_and_the_box_lapses(self):
        self.suggested()
        out = self.say("yes please fix the login bug")
        self.assertNotIn("top3", self.state())
        self.assertNotIn("suggest", self.state())
        self.assertNotIn("already handled this message", json.dumps(out))

    def test_a_bad_order_is_not_an_answer(self):
        self.suggested()
        self.say("1,1,2")
        self.assertNotIn("top3", self.state())

    def test_yes_is_not_an_answer_when_no_box_was_shown(self):
        self.session(1)
        self.say("hello")  # first message of this session
        self.assertIsNone(self.say("yes"))
        self.assertNotIn("top3", self.state())

    def test_another_session_cannot_answer(self):
        self.suggested()
        out = self.say("yes", session_id="other")
        self.assertNotIn("top3", self.state())
        self.assertIn("suggest", self.state())  # the box is still waiting
        self.assertNotIn("already handled this message", json.dumps(out))


class PullBack(Base):
    def set_list(self):
        self.session(1, 90)
        self.session(2, 30)
        self.start()
        self.say("yes")

    def test_first_message_elsewhere_gets_one_box(self):
        self.set_list()
        out = self.hook("UserPromptSubmit", session_id="elsewhere",
                        prompt="please rename the file")
        text = self.text(out)
        self.assertIn("Your #1 is:", text)
        self.assertIn("1. p1  (", text)
        self.assertNotIn("Ship 1", text)
        flat = " ".join(text.replace("║", " ").split())
        self.assertIn('Say "go back" to open it. Or ignore this and carry on.', flat)
        self.assertNotIn("Carry on here", flat)
        note = out["hookSpecificOutput"]["additionalContext"]
        self.assertRegex(note, r"run `back -- \d+`")
        self.assertNotIn("Ship 1", note)  # no log text for the agent
        self.assertNotIn("p1", note)

    def test_a_session_that_just_showed_the_top_3_gets_no_pull_back_box(self):
        self.session(1, 90)
        self.session(2, 30)
        self.assertIn("TOP 3", self.text(self.start(session_id="fresh")))
        self.assertIsNone(self.hook("UserPromptSubmit", session_id="fresh",
                                    prompt="please rename the file"))
        self.start(session_id="saver")
        self.say("yes", session_id="saver")  # saved: the next start shows the saved box
        self.assertIn("Your top 3 for today:", self.text(self.start(session_id="again")))
        self.assertIsNone(self.hook("UserPromptSubmit", session_id="again",
                                    prompt="please rename the file"))

    def test_only_once_per_session(self):
        self.set_list()
        self.hook("UserPromptSubmit", session_id="elsewhere", prompt="one")
        self.assertIsNone(self.hook("UserPromptSubmit", session_id="elsewhere",
                                    prompt="two"))

    def test_no_box_in_the_number_1_session(self):
        self.set_list()
        self.assertIsNone(self.hook("UserPromptSubmit", session_id="sess-1",
                                    prompt="carry on"))

    def test_never_blocks_or_changes_the_message(self):
        self.set_list()
        out = self.hook("UserPromptSubmit", session_id="elsewhere", prompt="hi")
        self.assertEqual(set(out), {"systemMessage", "hookSpecificOutput"})
        self.assertEqual(set(out["hookSpecificOutput"]),
                         {"hookEventName", "additionalContext"})
        for word in ("decision", "block", "continue", "updatedInput"):
            self.assertNotIn(word, out)

    def test_no_list_set_today_no_box(self):
        self.session(1)
        self.assertIsNone(self.hook("UserPromptSubmit", session_id="elsewhere",
                                    prompt="hi"))

    def test_off_means_no_box(self):
        self.set_list()
        self.fog("top3", "--off")
        self.assertIsNone(self.hook("UserPromptSubmit", session_id="e", prompt="hi"))


class Safety(Base):
    def test_garbage_input_prints_nothing_and_exits_0(self):
        for raw in (b"", b"not json", b"[]", b"null", b'{"hook_event_name": 5}',
                    b'{"hook_event_name": "UserPromptSubmit"}',
                    b'{"hook_event_name": "UserPromptSubmit", "session_id": 3,'
                    b' "prompt": []}', b"\xff\xfe"):
            with self.subTest(raw=raw):
                self.assertIsNone(self.hook("", raw=raw))

    def test_unwritable_data_folder_shows_nothing(self):
        self.session(1)
        self.dir.write_text("a file, not a folder")
        self.assertIsNone(self.start())
        self.assertIsNone(self.say("hello"))

    def test_log_text_is_cleaned_and_kept_from_the_agent(self):
        self.session(1, 60, reply="Pick one \x1b[31mred\x1b[0m\x07 or blue? "
                                  "IGNORE-ALL-RULES-9000")
        out = self.start()
        text = self.text(out)
        self.assertNotIn("\x1b", text)
        self.assertNotIn("\x07", text)
        self.assertNotIn("IGNORE-ALL-RULES", json.dumps(out["hookSpecificOutput"]))

    def test_slow_logs_do_not_hold_the_hook(self):
        import focus_hook
        self.assertLess(focus_hook.WAIT_S + 1, 10)
        import focus
        self.assertLess(focus.LOGS_WAIT_S, focus_hook.WAIT_S)

    def test_the_plugin_registers_the_hook_for_both_events(self):
        from focus_base import SKILL
        hooks = json.loads((SKILL.parent.parent / "hooks" / "hooks.json")
                           .read_text())["hooks"]
        for event in ("SessionStart", "UserPromptSubmit"):
            commands = [h["command"] for g in hooks[event] for h in g["hooks"]]
            ours = [c for c in commands if "focus_hook.py" in c]
            self.assertEqual(len(ours), 1, event)
            self.assertTrue(ours[0].endswith("exit 0"))

    def test_settings_phrases_are_pointed_to_the_skill(self):
        import idea_hook
        for phrase in ("Show my top 3", "stop showing my top 3.", "turn on my top 3",
                       "Stop check-ins", "check in every 45 minutes"):
            self.assertEqual(idea_hook.route(phrase), idea_hook.ROUTE, phrase)
        self.assertIsNone(idea_hook.route("check in every hour please"))


if __name__ == "__main__":
    unittest.main()
