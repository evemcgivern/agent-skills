"""The home folder is "Home", never the name of the user's account."""

import json
import subprocess
import sys

from focus_base import Base, FOG, SCRIPTS

IDEA_HOOK = SCRIPTS / "idea_hook.py"
HOME = "/work/alex"


class HomeLabel(Base):
    def setUp(self):
        super().setUp()
        self.env["HOME"] = HOME
        import os
        os.environ["HOME"] = HOME

    def say_to_hook(self, prompt, cwd=HOME):
        data = json.dumps({"hook_event_name": "UserPromptSubmit", "session_id": "s1",
                           "cwd": cwd, "prompt": prompt}).encode()
        done = subprocess.run([sys.executable, "-I", str(IDEA_HOOK)], input=data,
                              env=self.env, cwd=self.root, capture_output=True, timeout=60)
        self.assertEqual((done.returncode, done.stderr), (0, b""))
        return json.loads(done.stdout)["systemMessage"]

    def test_an_idea_saved_in_the_home_folder_says_home(self):
        self.assertEqual(self.say_to_hook("idea: try it"),
                         "brain-fog-horn: IDEA SAVED: try it (Home).")
        self.assertIn("project: Home", (self.dir / "ideas.md").read_text(encoding="utf-8"))

    def test_another_folder_keeps_its_name(self):
        self.assertIn("(alex-app)", self.say_to_hook(
            "idea: try it", cwd=HOME + "-app"))

    def test_a_next_step_from_home_is_marked_and_says_home(self):
        self.assertEqual(
            self.say_to_hook("next: open the form"),
            "brain-fog-horn: NEXT STEP SAVED: open the form (Home).")

    def test_old_files_are_shown_as_home_and_not_rewritten(self):
        self.dir.mkdir(parents=True)
        ideas = "## Open\n- [ ] old idea · project: alex · added 2026-01-01\n"
        (self.dir / "ideas.md").write_text(ideas, encoding="utf-8")
        shown = self.fog("ideas").stdout
        self.assertIn("Home: old idea", shown)
        self.assertNotIn("alex", shown)
        self.assertEqual((self.dir / "ideas.md").read_text(encoding="utf-8"), ideas)

    def test_a_board_line_saved_under_the_account_name_shows_home(self):
        self.dir.mkdir(parents=True)
        (self.dir / "board.md").write_text(
            "# Board\n\n## Waiting on you\n\n- [ ] **alex**: pick a color"
            " · since 2020-01-01 10:00 · id: abcd\n", encoding="utf-8")
        shown = self.fog("board").stdout
        self.assertIn("Home: pick a color", shown)
        self.assertNotIn("alex", shown)

    def test_a_next_step_from_home_shows_under_the_home_row(self):
        self.session(1, 8 * 60, folder_name="alex", title="Plan the harbor map")
        self.say_to_hook("next: open the intake form")
        text = self.text(self.start())
        rows = [line[2:-2].rstrip() for line in text.splitlines() if line.startswith("║ ")]
        at = next(i for i, r in enumerate(rows) if r.startswith("1. Home"))
        self.assertEqual(rows[at + 1], "   Next step: open the intake form")

    def test_a_next_step_saved_under_the_account_name_also_matches(self):
        self.session(1, 8 * 60, folder_name="alex", title="Plan the harbor map")
        subprocess.run([sys.executable, "-I", str(FOG), "idea", "--project", "alex",
                        "--", "Next step: old step"], env=self.env, cwd=self.root,
                       capture_output=True, check=True, timeout=60)
        text = self.text(self.start())
        self.assertIn("   Next step: old step", text)

    def test_the_pull_back_box_shows_the_home_next_step(self):
        self.session(1, 8 * 60, folder_name="alex", title="Plan the harbor map")
        self.say_to_hook("next: open the intake form")
        self.write_state(top3={"day": __import__("focus").today(), "keys": [
            self.key_of_first()]})
        out = self.say("hello", session_id="other")
        text = self.text(out)
        self.assertIn("Your #1 is:", text)
        self.assertIn("1. Home", text)
        self.assertIn("Next step: open the intake form", text)

    def key_of_first(self):
        import focus
        return focus.pending()[0].key
