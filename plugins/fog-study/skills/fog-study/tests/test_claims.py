"""The README says only what is true about fog-study."""

from __future__ import annotations

import json
import re
import unittest

import study_base

README = (study_base.SKILL / "README.md").read_text(encoding="utf-8")


def section(text, heading):
    """From the heading line to the next heading of the same or a higher level."""
    level = len(heading) - len(heading.lstrip("#"))
    found = re.search(rf"^{re.escape(heading)}\n(.*?)(?=^#{{1,{level}}} |\Z)",
                      text, re.M | re.S)
    assert found, f"no section {heading}"
    return found.group(1)


class Claims(unittest.TestCase):
    def test_one_live_try_notice(self):
        self.assertIn("fog-study has had one live try, and much was not seen", README)
        for stale in ("untested.", "Nobody has tried", "Not tried live",
                      "Not tried in Codex", "Not yet tested in Codex"):
            self.assertNotIn(stale, README)

    def test_live_try_says_what_was_seen_and_what_was_not(self):
        limits = section(README, "## Known limits")
        for needle in ("**One live try,** on 2026-12-07, on one Mac, in macOS Terminal.",
                       "`--plugin-dir`", "auto mode, one Markdown file",
                       "asked how many pieces", "a list with ticks",
                       '"simpler" rewrote the current piece', '"finished" ticked.',
                       'came at 2 of 3. "Go on" showed the next piece without ticking it',
                       "A new session remembered 2 of 9",
                       "The 10-minute check opened a timer window",
                       "copied to `~/.agents/skills`, no fog-study hook",
                       "remembered the 2 of 9 saved from Claude Code",
                       'a piece, a timer window and the "simpler" line',
                       '"finished" ticked 3 of 9 and showed piece 4'):
            self.assertIn(needle, limits)
        self.assertIn("**Not seen:** the 10-minute notification, forgetting a document "
                      "and its permission prompt, Word, PDF or pasted text, whether any "
                      "hook fired, and the default permission mode.", limits)

    def test_credits_and_no_code_copied(self):
        for url in ("https://github.com/itsAalaa7/adhd-study-coach",
                    "https://github.com/PhysiologicAILab/llm-driven-interactive-mind-map"):
            self.assertIn(url, README)
        self.assertIn("No code was copied.", README)

    def test_no_claims(self):
        text = README.replace("adhd-study-coach", "")
        for pattern in (r"adhd", r"\btreat", r"improv\w* (your )?learning",
                        r"learn (better|faster)", r"\bcure"):
            self.assertNotRegex(text.lower(), pattern)

    def test_files_section_lists_everything(self):
        files = section(README, "## What it reads, writes, changes and deletes")
        for needle in ("study-<key>.json", "study-sitting.json", ".lock",
                       "fingerprint", "forget this document",
                       "BRAIN_FOG_HORN_DIR", "focus.json", "__pycache__",
                       "no network code", "model provider",
                       "The hook writes nothing."):
            self.assertIn(needle, files)
        for kind in ("Create", "Read", "Update", "Delete", "Run"):
            self.assertIn(f"| **{kind}** |", files)

    def test_page_says_what_was_tried_and_what_it_touches(self):
        page = (study_base.SKILL.parents[3] / "site" / "fog-study" /
                "index.html").read_text(encoding="utf-8")
        for needle in ("2026-12-07", "Not seen", "the 10-minute notification",
                       "default permission mode", "not medical advice", "model provider",
                       "<h3>Create</h3>", "<h3>Read</h3>", "<h3>Update</h3>",
                       "<h3>Delete</h3>", "<h3>Run</h3>", "asks you first", "File:",
                       "27 command forms"):
            self.assertIn(needle.lower(), page.lower())

    def test_pre_approved_count_matches_the_skill(self):
        skill = (study_base.SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(skill.count("  - Bash("), 27)
        self.assertIn("27 command forms are pre-approved", README)

    def test_check_ins_can_appear_during_a_sitting(self):
        self.assertIn("brain-fog-horn's check-ins can also appear during a sitting",
                      README)

    def test_idle_and_check_in_wait_are_documented(self):
        self.assertIn("stop counting after 60 idle minutes", README)
        self.assertIn("brain-fog-horn's check-in waits a full interval", README)
        self.assertIn('Answer in chat: "where am I?"', README)

    def test_simpler_is_offered_with_its_warning(self):
        self.assertIn('Too hard to get through? Say "simpler". '
                      "Check the original before you act on it.", README)
        self.assertIn("can drop details", README)

    def test_known_limits(self):
        limits = section(README, "## Known limits")
        for needle in ("One live try", "footnotes", "headers", "comments",
                       "list numbers", "Hidden", "same title", "lose one tick",
                       "Windows, WSL and Linux"):
            self.assertIn(needle, limits)

    def test_codex_hook_block_is_valid_json(self):
        part = section(README, "## Optional: the study hook in Codex")
        block = re.search(r"^```json\n(.*?)^```", part, re.M | re.S)
        hooks = json.loads(block[1])["hooks"]
        self.assertEqual(list(hooks), ["UserPromptSubmit"])
        command = hooks["UserPromptSubmit"][0]["hooks"][0]["command"]
        self.assertIn("/scripts/study_hook.py", command)
        self.assertTrue(command.endswith("; exit 0"))
        self.assertIn("not tested", part)


if __name__ == "__main__":
    unittest.main()
