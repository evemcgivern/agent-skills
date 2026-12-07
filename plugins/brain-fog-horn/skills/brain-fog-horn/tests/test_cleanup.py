"""The cleanup listing: what is open and what is switched on. It only reads.
Synthetic data only."""

import json
import os
import re
import unittest
from datetime import date, timedelta

import focus_base
import pane_base

NAMES = ["top3", "checkin_minutes", "focus_sound", "motion", "plugin_hooks",
         "codex_hooks", "setup_a_claude", "setup_a_codex", "setup_b"]


def ago(days):
    return (date.today() - timedelta(days=days)).isoformat()


class Cleanup(pane_base.NoLaunch):
    def write(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def board(self, you=(), others=()):
        text = "## Waiting on you\n\n" + "".join(you)
        text += "\n## Waiting on someone else\n\n" + "".join(others)
        self.write(self.dir / "board.md", text)

    def waits(self, ident, days, topic, text, tick=" "):
        return f"- [{tick}] **{topic}**: {text} · since {ago(days)} · id: {ident}\n"

    def ideas(self, *lines):
        self.write(self.dir / "ideas.md", "## Open\n\n" + "".join(lines))

    def idea(self, ident, days, text, tick=" "):
        return f"- [{tick}] {text} · project: demo · added {ago(days)} · id: {ident}\n"

    def run_cleanup(self, *args):
        done = self.fog("cleanup", *args)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return done.stdout

    def cleanup_json(self):
        return json.loads(self.run_cleanup("--json"))

    def values(self):
        return {s["name"]: s["value"] for s in self.cleanup_json()["switched_on"]}

    def files(self, folder):
        return {str(p.relative_to(folder)): (p.stat().st_mtime_ns,
                                             p.read_bytes() if p.is_file() else None)
                for p in folder.rglob("*")}

    def test_board_and_ideas_oldest_first(self):
        self.board(you=[self.waits("aaaa", 2, "forms", "check the draft"),
                        self.waits("bbbb", 30, "forms", "ticked", tick="x")],
                   others=[self.waits("cccc", 9, "maps", "reply from Sam")])
        self.ideas(self.idea("dddd", 3, "newer idea"),
                   self.idea("eeee", 40, "older idea"),
                   self.idea("ffff", 50, "ticked idea", tick="x"),
                   self.idea("gggg", 10, "Next step: open the form"))
        found = self.cleanup_json()
        self.assertEqual(found["board"], [
            {"id": "cccc", "topic": "maps", "text": "reply from Sam",
             "waiting": "waiting 9 days"},
            {"id": "aaaa", "topic": "forms", "text": "check the draft",
             "waiting": "waiting 2 days"}])
        self.assertEqual([i["id"] for i in found["ideas"]], ["eeee", "gggg", "dddd"])
        self.assertEqual(found["ideas"][1], {
            "id": "gggg", "project": "demo", "text": "Next step: open the form",
            "next_step": True, "added": ago(10)})
        self.assertFalse(found["ideas"][0]["next_step"])

    def test_a_line_with_no_date_comes_last(self):
        self.board(you=["- [ ] **forms**: typed by hand\n",
                        self.waits("aaaa", 2, "forms", "dated")])
        self.ideas("- [ ] typed by hand\n", self.idea("dddd", 3, "dated"))
        found = self.cleanup_json()
        self.assertEqual([b["text"] for b in found["board"]], ["dated", "typed by hand"])
        self.assertEqual(found["board"][1]["waiting"], "")
        self.assertEqual([i["text"] for i in found["ideas"]], ["dated", "typed by hand"])

    def test_a_400_day_old_next_step_is_still_listed(self):
        self.ideas(self.idea("aaaa", 400, "Next step: x"))
        self.assertEqual(self.cleanup_json()["ideas"], [
            {"id": "aaaa", "project": "demo", "text": "Next step: x",
             "next_step": True, "added": ago(400)}])

    def test_like_next_steps_are_told_apart_by_project(self):
        self.ideas(
            f"- [ ] Next step: open the form · project: maps · added {ago(2)}\n",
            f"- [ ] Next step: open the form · project: forms · added {ago(1)}\n",
            "- [ ] typed by hand\n")
        self.assertEqual([i["project"] for i in self.cleanup_json()["ideas"]],
                         ["maps", "forms", ""])
        lines = self.run_cleanup().splitlines()
        self.assertIn(f"- maps: Next step: open the form (added {ago(2)})", lines)
        self.assertIn(f"- forms: Next step: open the form (added {ago(1)})", lines)

    def test_a_setup_a_hook_in_codex_hooks_json_counts(self):
        # The README: with hooks already in hooks.json, add Setup A there instead.
        codex = self.root / "codex"
        self.write(codex / "config.toml", 'model = "x"\n')
        self.write(codex / "hooks.json", json.dumps(
            {"command": "echo 'brain-fog-horn is installed. When ...'"}))
        found = self.values()
        self.assertEqual((found["setup_a_codex"], found["codex_hooks"]), ("on", "off"))

    def test_switched_on_lists_every_setting_and_how_to_change_it(self):
        result = self.cleanup_json()
        self.assertEqual([s["name"] for s in result["switched_on"]], NAMES)
        self.assertTrue(all(s["change"] for s in result["switched_on"]))
        self.assertEqual(self.values(), {
            "top3": "on", "checkin_minutes": "off", "focus_sound": "off",
            "motion": "on", "plugin_hooks": "on", "codex_hooks": "off",
            "setup_a_claude": "off", "setup_a_codex": "off", "setup_b": "off"})
        self.assertEqual(result["switched_on"][0]["change"],
                         'say "stop showing my top 3"')

    def test_the_phrases_follow_the_saved_settings(self):
        self.write(self.dir / "settings.json", json.dumps(
            {"top3": False, "checkin_minutes": 45, "focus_sound": True,
             "motion": False}))
        found = self.cleanup_json()["switched_on"][:4]
        self.assertEqual([(s["value"], s["change"]) for s in found], [
            ("off", 'say "turn on my top 3"'),
            ("every 45 minutes", 'say "stop check-ins"'),
            ("on", 'say "focus sound off"'),
            ("off", 'say "motion on"')])

    def test_every_readme_section_named_exists(self):
        readme = (focus_base.SKILL / "README.md").read_text(encoding="utf-8")
        headings = set(re.findall(r"^#{2,3} (.+)$", readme, re.M))
        for setting in self.cleanup_json()["switched_on"]:
            if setting["change"].startswith("see "):
                for title in re.findall(r'"([^"]+)"', setting["change"]):
                    self.assertIn(title, headings)

    def test_detects_optional_setups_read_only(self):
        claude, codex = self.root / "claude", self.root / "codex"
        marker = "echo 'brain-fog-horn is installed. When ...'"
        self.write(claude / "settings.json", json.dumps({"hooks": marker}))
        self.write(codex / "config.toml", f'command = "{marker}"\n')
        self.write(codex / "hooks.json", '{"command": "x/focus_hook.py"}')
        self.write(claude / "CLAUDE.md", "# Mine\n\n## brain-fog-horn\n")
        before = self.files(claude), self.files(codex)
        found = self.values()
        for name in NAMES[5:]:
            self.assertEqual(found[name], "on", name)
        self.assertEqual((self.files(claude), self.files(codex)), before)

    def test_each_other_file_that_counts(self):
        codex = self.root / "codex"
        self.write(codex / "hooks.json", '{"command": "x/permission_hook.py"}')
        for name in ("AGENTS.md", "AGENTS.override.md"):
            path = self.write(codex / name, "## brain-fog-horn\n")
            found = self.values()
            self.assertEqual((found["codex_hooks"], found["setup_b"]), ("on", "on"), name)
            path.unlink()
        self.assertEqual(self.values()["setup_b"], "off")

    def test_a_file_that_cannot_be_read_is_unknown(self):
        claude, codex = self.root / "claude", self.root / "codex"
        # A folder where a file should be cannot be read, on every system.
        for path in (claude / "settings.json", claude / "CLAUDE.md",
                     codex / "config.toml", codex / "hooks.json"):
            path.mkdir(parents=True)
        found = self.values()
        for name in NAMES[5:]:
            self.assertEqual(found[name], "unknown", name)
        # One readable file that holds the heading is enough to say "on".
        self.write(codex / "AGENTS.md", "## brain-fog-horn\n")
        self.assertEqual(self.values()["setup_b"], "on")

    def test_a_file_over_one_mib_is_unknown(self):
        claude = self.root / "claude"
        marks = "brain-fog-horn is installed\n## brain-fog-horn\n"
        full = marks + "x" * (1024 * 1024 - len(marks))
        for name in ("settings.json", "CLAUDE.md"):
            self.write(claude / name, full)
        found = self.values()
        self.assertEqual((found["setup_a_claude"], found["setup_b"]), ("on", "on"))
        for name in ("settings.json", "CLAUDE.md"):
            self.write(claude / name, full + "x")
        found = self.values()
        self.assertEqual((found["setup_a_claude"], found["setup_b"]),
                         ("unknown", "unknown"))

    @unittest.skipUnless(hasattr(os, "mkfifo"), "no named pipes on this system")
    def test_a_named_pipe_is_unknown_and_does_not_block(self):
        codex = self.root / "codex"
        codex.mkdir(parents=True)
        for name in ("config.toml", "hooks.json", "AGENTS.md"):
            os.mkfifo(codex / name)  # a plain open would wait for a writer
        found = self.values()
        for name in ("codex_hooks", "setup_a_codex", "setup_b"):
            self.assertEqual(found[name], "unknown", name)

    def test_cleanup_writes_nothing(self):
        self.run_cleanup()
        self.assertFalse(self.dir.exists())
        self.board(you=[self.waits("aaaa", 2, "forms", "check the draft")])
        self.ideas(self.idea("dddd", 3, "an idea"))
        before = self.files(self.dir)
        self.run_cleanup()
        self.run_cleanup("--json")
        self.assertEqual(self.files(self.dir), before)

    def test_plain_text_shows_five_rows_and_counts_the_rest(self):
        self.board(you=[self.waits(f"aa0{n}", n, "forms", f"item {n}")
                        for n in range(1, 8)])
        lines = self.run_cleanup().splitlines()
        self.assertEqual(lines[0], "1. Board")
        self.assertEqual(lines[1], "- forms: item 7 (waiting 7 days)")
        self.assertEqual(lines[6], '2 more left (say "show the whole board")')
        rest = lines[lines.index("2. Ideas and next steps"):]
        self.assertEqual(rest[1:3], ["Nothing open.", "3. What is switched on"])
        self.assertEqual(rest[3], '- top3: on (say "stop showing my top 3")')
        self.assertEqual(rest[8:], ["4 more left"])

    def test_a_board_that_cannot_be_read_says_so(self):
        (self.dir / "board.md").mkdir(parents=True)
        done = self.fog("cleanup")
        self.assertEqual(done.returncode, 1)
        self.assertTrue(done.stderr.startswith("Could not read board.md"), done.stderr)


if __name__ == "__main__":
    unittest.main()
