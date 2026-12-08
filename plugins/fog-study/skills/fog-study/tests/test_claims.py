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
    def test_untested_notice(self):
        self.assertIn("fog-study is untested.", README)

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
        for needle in ("Not tried live", "footnotes", "headers", "comments",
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
