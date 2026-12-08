"""The README says only what is true about fog-study."""

from __future__ import annotations

import json
import re
import unittest

import study_base

README = (study_base.SKILL / "README.md").read_text(encoding="utf-8")
PAGE = (study_base.SKILL.parents[3] / "site" / "fog-study" /
        "index.html").read_text(encoding="utf-8")


def section(text, heading):
    """From the heading line to the next heading of the same or a higher level."""
    level = len(heading) - len(heading.lstrip("#"))
    found = re.search(rf"^{re.escape(heading)}\n(.*?)(?=^#{{1,{level}}} |\Z)",
                      text, re.M | re.S)
    assert found, f"no section {heading}"
    return found.group(1)


def section_of_page(anchor):
    return PAGE.split(f'<h2 id="{anchor}">')[1].split("<h2 ")[0]


class Claims(unittest.TestCase):
    def test_one_live_try_notice(self):
        self.assertIn("fog-study has had one live try, and much was not seen", README)
        for stale in ("untested.", "Nobody has tried", "Not tried live",
                      "Not tried in Codex", "Not yet tested in Codex"):
            self.assertNotIn(stale, README)

    def test_what_it_is_for_table_claims_no_proof(self):
        part = section(README, "## What it is for")
        self.assertIn("| Part | What you get | The idea | Proof it works |", part)
        rows = [line.strip("| ").split(" | ") for line in part.splitlines()
                if line.startswith("| ")][1:]
        self.assertEqual([row[0] for row in rows],
                         ["Small pieces", "Ticks you can see", '"That counts as done"',
                          "10-minute check", "Saved place", "Simpler"])
        self.assertRegex(rows[0][3], r"^\[Expert opinion\]\(https://www\.psychologytoday\.com/.*\), no test$")
        for row in rows[1:5]:
            self.assertEqual(row[3], "Not studied")
        self.assertTrue(rows[5][3].startswith("Not studied. [Mixed results"))
        self.assertEqual(rows[5][2], "For overload: meant to give you less to read at once")
        page = section_of_page("why")
        self.assertEqual(page.count('<th scope="row">'), 6)
        self.assertEqual(page.count("Not studied"), 5)
        self.assertIn("For overload: meant to give you less to read at once", page)

    def test_there_is_no_what_was_tried_section(self):
        for text in (README, PAGE):
            for gone in ("What was tried", 'href="#tried"', "Seen in Claude Code",
                         "Seen in Codex", "Not seen:"):
                self.assertNotIn(gone, text)
            for stale in ("fog-study is untested", "Nobody has tried"):
                self.assertNotIn(stale, text)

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

    def test_page_says_what_it_touches(self):
        for needle in ("one live try, and much was not seen",
                       "Windows, WSL, Linux and other agents are not tried",
                       "not medical advice", "model provider",
                       "<h3>Create</h3>", "<h3>Read</h3>", "<h3>Update</h3>",
                       "<h3>Delete</h3>", "<h3>Run</h3>", "asks you first", "File:",
                       "27 command forms"):
            self.assertIn(needle.lower(), PAGE.lower())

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
        for needle in ("footnotes", "headers", "comments",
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
