"""The top 3 box for "show my top 3" and "change my top 3" is drawn by the message
hook, so the agent runs no command and no permission prompt appears."""

import json
import subprocess
import sys
import unittest

from focus_base import Base, FOG, SCRIPTS, SKILL

IDEA_HOOK = SCRIPTS / "idea_hook.py"
DAY = 1440
TEXT = (SKILL / "SKILL.md").read_text(encoding="utf-8")


class HookTop3(Base):
    def setUp(self):
        super().setUp()
        for number, minutes in ((1, 8 * DAY), (2, 4 * DAY), (3, 2 * DAY)):
            self.session(number, minutes)

    def idea_hook(self, prompt):
        data = json.dumps({"hook_event_name": "UserPromptSubmit", "session_id": "s1",
                           "cwd": str(self.root), "prompt": prompt}).encode()
        done = subprocess.run([sys.executable, "-I", str(IDEA_HOOK)], input=data,
                              env=self.env, cwd=self.root, capture_output=True, timeout=60)
        self.assertEqual((done.returncode, done.stderr), (0, b""))
        out = json.loads(done.stdout)
        return out.get("systemMessage", ""), out["hookSpecificOutput"]["additionalContext"]

    def keys_of(self, shown):
        return [line.split("  (")[0][5:] for line in shown.splitlines() if line.startswith("║ ") and line[2].isdigit()]

    def test_show_my_top_3_draws_the_box_and_says_run_nothing(self):
        seen, told = self.idea_hook("Show my top 3")
        self.assertTrue(seen.startswith("brain-fog-horn top 3:\n╔═ TOP 3 "), seen)
        self.assertIn('Say "yes" to keep these', seen)
        for words in ("already on screen", "Do not repeat", "Do not run any command",
                      "Skill tool", "top3 --yes", "Add nothing."):
            self.assertIn(words, told)

    def test_the_box_is_the_same_as_the_command_box(self):
        seen, _ = self.idea_hook("show my top 3")
        again = self.fog("top3").stdout
        self.assertEqual(seen.split("\n", 1)[1].strip(), again.strip())

    def test_yes_after_the_hook_box_keeps_what_the_box_showed(self):
        seen, _ = self.idea_hook("show my top 3")
        shown = self.keys_of(seen)
        self.assertEqual(len(shown), 3)
        self.assertEqual(self.fog("top3", "--yes").returncode, 0)
        self.assertEqual(len(self.state()["top3"]["keys"]), 3)
        self.assertNotIn("command", self.state().get("suggest", {}))

    def test_the_hook_leaves_the_same_state_as_the_command(self):
        self.idea_hook("show my top 3")
        hooked = self.state()["suggest"]["command"]
        other = self.root / "other"
        other.mkdir()
        env = dict(self.env, BRAIN_FOG_HORN_DIR=str(other))
        subprocess.run([sys.executable, "-I", str(FOG), "top3"], env=env,
                       cwd=self.root, capture_output=True, timeout=60, check=True)
        command = json.loads((other / "focus.json").read_text())["suggest"]["command"]
        self.assertEqual(hooked["keys"], command["keys"])
        self.assertEqual(hooked.get("mode"), command.get("mode"))

    def test_change_my_top_3_suggests_and_ignore_keeps_the_saved_list(self):
        self.fog("top3")
        self.fog("top3", "--yes")
        saved = self.state()["top3"]["keys"]
        seen, told = self.idea_hook("change my top 3")
        self.assertIn('Say "yes" to keep these', seen)
        self.assertEqual(self.state()["suggest"]["command"]["mode"], "change")
        self.assertIn("Do not run any command", told)
        done = self.fog("top3", "--ignore")
        self.assertIn("Your saved top 3 stays.", done.stdout)
        self.assertEqual(self.state()["top3"]["keys"], saved)

    def test_first_message_for_the_top_3_gets_no_pull_back_box(self):
        self.fog("top3")
        self.fog("top3", "--yes")
        for number, phrase in enumerate(("Show my top 3.", "change my top 3",
                                         "/bfh show my top 3")):
            sid = f"new-{number}"
            self.assertIsNone(self.say(phrase, session_id=sid), phrase)
            self.assertIsNone(self.say("hello", session_id=sid), phrase)

    def test_the_hook_never_writes_the_settings_file(self):
        self.idea_hook("show my top 3")
        self.idea_hook("change my top 3")
        self.assertFalse((self.dir / "settings.json").exists())

    def test_top_3_off_is_said_in_the_box(self):
        self.fog("top3", "--off")
        seen, _ = self.idea_hook("show my top 3")
        self.assertIn("Top 3 is off.", seen)

    def test_phrases_that_write_settings_only_get_the_skill_note(self):
        for phrase in ("stop showing my top 3", "turn on my top 3",
                       "check in every 5 minutes", "stop check-ins"):
            with self.subTest(phrase=phrase):
                data = json.dumps({"hook_event_name": "UserPromptSubmit", "session_id": "s1",
                                   "cwd": str(self.root), "prompt": phrase}).encode()
                done = subprocess.run([sys.executable, "-I", str(IDEA_HOOK)], input=data,
                                      env=self.env, cwd=self.root, capture_output=True,
                                      timeout=60)
                out = json.loads(done.stdout)
                self.assertEqual(set(out), {"hookSpecificOutput"})
                note = out["hookSpecificOutput"]["additionalContext"]
                self.assertIn("Skill tool", note)
                self.assertIn("before you run any command", note)
                self.assertFalse((self.dir / "settings.json").exists())

    def test_bare_change_is_left_to_the_box_hook(self):
        import idea_hook
        self.assertNotIn("change", idea_hook.PHRASES)
        self.assertIsNone(idea_hook.route("change"))


class SkillWords(unittest.TestCase):
    def rule(self, number):
        return next(l for l in TEXT.splitlines() if l.startswith(f"{number}. "))

    def test_the_skill_is_loaded_before_a_command(self):
        self.assertIn("Load this skill with the Skill tool before you run any command", TEXT)
        command = (SKILL.parent / "bfh" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("load the brain-fog-horn:brain-fog-horn skill with the Skill tool", command)
        self.assertIn("before you run any command", command)

    def test_summarize_runs_recent_directly(self):
        rule = self.rule(20)
        for words in ("`recent -- 'TARGET'` directly", "such as a board command with --about",
                      "at most 90 words", "exactly three short parts", '"the assistant", never "I"',
                      "add no other line"):
            self.assertIn(words, rule)

    def test_take_a_break_without_a_box_runs_nothing(self):
        rule = self.rule(17)
        self.assertIn('"take a break"', rule)
        self.assertIn("do not run `checkin` or anything else", rule)

    def test_the_out_of_date_note_is_said_only_by_the_board_box(self):
        self.assertIn("Do not add that note to any other reply", self.rule(10))
        part = TEXT.split("## Show the board\n")[1].split("\n## ")[0]
        self.assertNotIn("(rule 10), on one short line", part)


if __name__ == "__main__":
    unittest.main()
