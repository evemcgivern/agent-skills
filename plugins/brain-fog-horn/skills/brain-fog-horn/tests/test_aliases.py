"""The $bfh and $fog skills for Codex, and the answer words after each short form."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from focus_base import SKILL
import focus

REPO = SKILL.parents[3]


class Aliases(unittest.TestCase):
    def test_each_alias_hands_over_to_the_main_skill(self):
        for name in ("bfh", "fog", "options"):
            folder = SKILL / "codex-aliases" / name
            text = (folder / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn(f"\nname: {name}\n", text)
            self.assertIn(f"`${name}`", text)
            self.assertIn("`../../SKILL.md`", text)
            self.assertTrue((folder / "../../SKILL.md").is_file())
            policy = (folder / "agents" / "openai.yaml").read_text(encoding="utf-8")
            self.assertIn("allow_implicit_invocation: false", policy)

    def test_the_codex_install_brings_the_aliases(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["bash", str(REPO / "scripts" / "install.sh"), "--target", "codex",
                            "--project", tmp, "brain-fog-horn"],
                           check=True, capture_output=True, timeout=60)
            installed = Path(tmp) / ".agents" / "skills" / "brain-fog-horn"
            for name in ("bfh", "fog", "options"):
                self.assertTrue((installed / "codex-aliases" / name / "SKILL.md").is_file())

    def test_an_answer_after_a_short_form_is_the_answer(self):
        for typed in ("/bfh yes", "/fog yes", "/brain-fog-horn:fog yes",
                      "$bfh yes", "$fog yes", "$brain-fog-horn Yes."):
            with self.subTest(typed=typed):
                self.assertEqual(focus.words(typed), "yes")


if __name__ == "__main__":
    unittest.main()
