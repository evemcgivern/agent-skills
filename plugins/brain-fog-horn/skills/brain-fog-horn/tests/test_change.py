"""Changing a saved top 3: "change" after the saved box, or `top3 --change`."""

import json
import re
import time

from focus_base import Base, SKILL

import fog  # noqa: E402  (focus_base sets the import path)
import focus  # noqa: E402

CHANGE_LINE = '("change" to update)'
KEPT = "Okay. Your saved top 3 stays."
DAY = 1440


def rows(text):
    return [line[2:-2].rstrip() for line in text.splitlines() if line.startswith("║ ")]


class Change(Base):
    def setUp(self):
        super().setUp()
        for number, minutes in ((1, 8 * DAY), (2, 4 * DAY), (3, 2 * DAY)):
            self.session(number, minutes)

    def saved_top3(self):
        """Save today's top 3 (1,2,3), then open a new session that shows it."""
        self.start()
        self.say("yes")
        return self.hook("SessionStart", session_id="two", source="startup")

    def note(self, out):
        return out["hookSpecificOutput"]["additionalContext"]

    def keys(self):
        return self.state()["top3"]["keys"]

    def test_the_saved_box_has_the_change_line_under_the_head(self):
        out = self.saved_top3()
        shown = rows(self.text(out))
        self.assertEqual(shown[:3], ["Your top 3 for today:", CHANGE_LINE, ""])
        self.assertEqual(shown[3:6], ["1. p1  (8 days)", "2. p2  (4 days)",
                                      "3. p3  (2 days)"])
        for line in self.text(out).splitlines()[1:]:
            self.assertEqual(fog.text_width(line), 48)

    def test_other_boxes_have_no_change_line(self):
        self.assertNotIn("change", self.text(self.start()))
        saved = self.text(self.say("yes"))
        self.assertTrue(saved.startswith("brain-fog-horn:"))
        self.assertNotIn("change", saved)

    def test_change_shows_new_suggestions_and_keeps_the_old_top_3(self):
        self.saved_top3()
        before = self.keys()
        out = self.say("Change.", session_id="two")
        shown = rows(self.text(out))
        self.assertEqual(shown[:3], ['Say "yes" to keep these.',
                                     "Or type an order, like 2 1 3.", 'Or "ignore".'])
        self.assertEqual(self.keys(), before)
        note = self.note(out)
        self.assertIn("already handled this message as an answer to its top 3 box", note)
        self.assertIn("The box is the whole reply. Add nothing.", note)
        self.assertIn("Do not ask what the message meant", note)

    def test_yes_or_an_order_then_replaces_the_saved_top_3(self):
        self.saved_top3()
        old = self.keys()
        self.say("change", session_id="two")
        out = self.say("3,2,1", session_id="two")
        self.assertIn("Saved. Your top 3 for today:", self.text(out))
        self.assertEqual(self.keys(), list(reversed(old)))
        again = self.hook("SessionStart", session_id="three", source="startup")
        self.assertRegex(self.text(again), r"1\. (\(board 3\) )?p3")

    def test_ignore_after_change_keeps_the_saved_top_3_and_says_so(self):
        self.saved_top3()
        old = self.keys()
        self.say("change", session_id="two")
        out = self.say("ignore", session_id="two")
        self.assertIn(KEPT, self.text(out))
        self.assertIn("The box is the whole reply. Add nothing.", self.note(out))
        self.assertEqual(self.keys(), old)
        again = self.hook("SessionStart", session_id="three", source="startup")
        self.assertIn("Your top 3 for today:", self.text(again))

    def test_change_only_counts_right_after_the_saved_box_in_that_session(self):
        self.saved_top3()
        self.assertNotIn('Say "yes"', self.text(self.say("change", session_id="other")))
        self.say("hello", session_id="two")  # any message uses up the box
        self.assertNotIn("Say", self.text(self.say("change", session_id="two")))
        self.assertEqual(len(self.keys()), 3)

    def test_change_is_not_taken_after_an_hour(self):
        self.saved_top3()
        state = self.state()
        state["suggest"]["two"]["at"] = time.time() - 3700
        self.write_state(**state)
        self.assertNotIn("Say", self.text(self.say("change", session_id="two")))

    def test_only_the_whole_word_counts_and_the_message_is_never_held_back(self):
        for message in ("change it", "please change", "changes", "change my top 3"):
            self.saved_top3()
            out = self.say(message, session_id="two")
            self.assertTrue(out is None or "Say \"yes\"" not in self.text(out), message)

    def test_nothing_waiting_leaves_the_saved_top_3(self):
        self.saved_top3()
        old = self.keys()
        for number in (1, 2, 3):
            (self.root / "claude" / "projects" / "-work" / f"sess-{number}.jsonl").unlink()
        out = self.say("change", session_id="two")
        self.assertIn("Nothing is waiting.", self.text(out))
        self.assertEqual(self.keys(), old)


class ChangeCommand(Base):
    def setUp(self):
        super().setUp()
        for number, minutes in ((1, 8 * DAY), (2, 4 * DAY), (3, 2 * DAY)):
            self.session(number, minutes)
        self.fog("top3")
        self.fog("top3", "--yes")

    def keys(self):
        return self.state()["top3"]["keys"]

    def test_the_saved_command_box_has_the_change_line(self):
        self.assertEqual(rows(self.fog("top3").stdout)[:2],
                         ["Your top 3 for today:", CHANGE_LINE])

    def test_change_shows_suggestions_then_yes_replaces(self):
        old = self.keys()
        shown = self.fog("top3", "--change").stdout
        self.assertEqual(rows(shown)[:3], ['Say "yes" to keep these.',
                                           "Or type an order, like 2 1 3.", 'Or "ignore".'])
        self.assertEqual(self.keys(), old)
        self.fog("top3", "--order", "3,2,1")
        self.assertEqual(self.keys(), list(reversed(old)))

    def test_ignore_after_change_keeps_the_saved_top_3(self):
        old = self.keys()
        self.fog("top3", "--change")
        out = self.fog("top3", "--ignore").stdout
        self.assertIn(KEPT, out)
        self.assertEqual(self.keys(), old)

    def test_ignore_without_a_change_still_means_no_top_3_today(self):
        self.fog("top3", "--ignore")
        self.assertEqual(self.keys(), [])

    def test_change_with_top_3_off_is_refused_in_plain_words(self):
        self.fog("top3", "--off")
        out = self.fog("top3", "--change").stdout
        self.assertIn("Top 3 is off", out)

    def test_the_json_says_it_is_a_suggestion(self):
        data = json.loads(self.fog("top3", "--change", "--json").stdout)
        self.assertTrue(data["suggested"])
        self.assertEqual(len(data["items"]), 3)


class Documented(Base):
    def test_docs_and_routing(self):
        readme = (SKILL / "README.md").read_text(encoding="utf-8")
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn('"change"', readme)
        self.assertIn(CHANGE_LINE, readme)
        self.assertIn('"change my top 3"', skill.splitlines()[2])
        self.assertIn("`top3 --change`", skill)
        self.assertTrue(re.search(r'^\| "change my top 3"', skill, re.M))
        import idea_hook
        self.assertIn("change my top 3", idea_hook.PHRASES)


class WhatYouCanSay(Base):
    PHRASES = ("idea: TEXT", "save that idea", "show my ideas", "show every idea",
               "where was I?", "what was I doing?", "what's waiting on me?",
               "show the board", "show the whole board", "show the older questions",
               "show my top 3", "stop showing my top 3", "turn on my top 3",
               "change my top 3", '"change"', '"yes"', "2,1,3", '"ignore"', "go back",
               "check in every 45 minutes", "stop check-ins", '"low"', '"medium"',
               '"high"', '"break"', '"take a break"', '"no"', '"skip"', '"ignore it"',
               "done 2", "not today 2", "that one's done", "drop idea",
               "waiting on NAME for THING", "list my sessions",
               "list the last two weeks of sessions", "list every session", "--project",
               "give me a tip", "show all tips", "I'm lost", "what next?", "refresher", "catch me up",
               "sort me out", "where did I get to?", "where am I up to?",
               "I've lost the plot", "I've lost my thread", "I'm all over the place",
               "I'm all over the shop", "I'm in a muddle", "bring me up to speed",
               "give me the gist", "fill me in", "/brain-fog-horn:bfh summarize", "next: TEXT",
               "show me the plan", "show the plan as you go", "stop showing the plan",
               "simpler", "explain like I'm 10",
               "top of mind: launch, taxes", "show top of mind", "clear top of mind")

    def section(self):
        readme = (SKILL / "README.md").read_text(encoding="utf-8")
        start = readme.index("## What you can say")
        return readme, readme[start:readme.index("\n## ", start + 5)]

    def test_the_section_is_near_the_top_with_every_phrase(self):
        readme, text = self.section()
        self.assertLess(readme.index("**Start here:**"), readme.index("## What you can say"))
        self.assertLess(readme.index("## What you can say"), readme.index("## FAQ"))
        for phrase in self.PHRASES:
            self.assertIn(phrase, text)
        lines = text.splitlines()
        self.assertEqual(lines.count("| **Area** | **Command** | **What it does** | **Technique** |"), 1)
        self.assertNotIn("\n### ", text)
        rows = [x for x in lines if x.startswith("| ") and not x.startswith("| **Area**")]
        self.assertEqual(len(rows), 51)
        self.assertTrue(all(len(x.split(" | ")) == 4 for x in rows))
        for area in ("Save ideas", "See ideas", "Board", "Top 3", "Check-ins",
                     "Close things", "Sessions", "Tips", "Breaks", "Focus", "Cleanup"):
            self.assertTrue(any(x.startswith("| " + area + " | ") for x in rows), area)
        technique = [x.split(" | ")[3].rstrip(" |") for x in rows]
        self.assertTrue(all(t and t != "-" for t in technique))
        by_command = {x.split(" | ")[1]: t for x, t in zip(rows, technique)}

        def technique_of(start):
            found = [t for c, t in by_command.items() if c.startswith(start)]
            self.assertEqual(len(found), 1, start)
            return found[0]

        for start in ('"show my ideas"', '"show every idea"', '"show the whole board"',
                      '"show the older questions"', '"yes"', '"2,1,3"', '"ignore" (',
                      '"change" (', '"change my top 3"', '"go back"',
                      '"stop showing my top 3"', '"turn on my top 3"',
                      '"stop check-ins"', '"no", "skip"', '"list my sessions"',
                      '"list the last two weeks', '"list every session"'):
            self.assertTrue(technique_of(start).startswith("(controls) "), start)
        self.assertEqual(technique_of('"not today 2"'), "No research behind it")
        self.assertEqual(technique_of('"/brain-fog-horn:bfh summarize 1"'), "No research behind it")
        self.assertEqual(technique_of('"drop idea"'),
                         "Discarding. No source listed")
        for brand in ("Headspace", "Calm", "brain.fm", "Glassdoor", "Sunsama", "YouTube"):
            self.assertNotIn(brand.lower(), " ".join(
                x.split(" | ")[3] for x in rows).lower())

    def test_it_says_the_tool_only_notes_and_which_words_need_a_box(self):
        _, text = self.section()
        self.assertIn("only notes", text)
        self.assertIn("whole message", text)

    def test_the_footer_is_still_last(self):
        readme = (SKILL / "README.md").read_text(encoding="utf-8").rstrip()
        self.assertIn("Take symptoms or sleep changes to a clinician.", readme.splitlines()[-1])
