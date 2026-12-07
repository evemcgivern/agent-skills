"""The README and SECURITY.md say only what is true about breaks and focus."""

import ast
import re
import unittest

import focus_base

SKILL = focus_base.SKILL
README = (SKILL / "README.md").read_text(encoding="utf-8")
SKILL_TEXT = (SKILL / "SKILL.md").read_text(encoding="utf-8")
SECURITY = (SKILL.parents[3] / "SECURITY.md").read_text(encoding="utf-8")


def section(text, heading):
    """From the heading line to the next heading of the same or a higher level."""
    level = len(heading) - len(heading.lstrip("#"))
    found = re.search(rf"^{re.escape(heading)}\n(.*?)(?=^#{{1,{level}}} |\Z)",
                      text, re.M | re.S)
    assert found, f"no section {heading}"
    return found.group(1)


def pane_copy():
    """Every string in the scripts that draw a pane or answer for one."""
    strings = []
    for name in ("games", "stoptime", "pane", "breaks"):
        tree = ast.parse((SKILL / "scripts" / f"{name}.py").read_text(encoding="utf-8"))
        strings += [node.value for node in ast.walk(tree)
                    if isinstance(node, ast.Constant) and isinstance(node.value, str)]
    return "\n".join(strings)


class Claims(unittest.TestCase):
    def test_untested_notice_and_research(self):
        self.assertIn("These tools are untested.", README)
        self.assertIn("https://pubmed.ncbi.nlm.nih.gov/31101139/", README)

    def test_no_link_leaves_the_plugin_for_the_specs(self):
        # An installed copy has no docs/superpowers folder.
        self.assertNotRegex(README, r"\]\((\.\./)+docs/")

    def test_no_claim_that_it_wakes_treats_or_helps_adhd(self):
        new = section(README, "## Breaks") + section(README, "## Focus")
        for pattern in (r"wakes? you", r"treats?\b", r"helps? (with )?adhd", r"cures?\b"):
            self.assertNotRegex(new.lower(), pattern)

    def test_wake_appears_only_as_the_command_name(self):
        for text in (README, SKILL_TEXT, pane_copy()):
            # \b: "awake" in the sleep research is not about this tool.
            for match in re.finditer(r"\bwake\w*", text, re.I):
                self.assertEqual(match.group(0), "wakeup")
                before = text[:match.start()].rsplit("\n", 1)[-1]
                self.assertTrue(
                    before.count("`") % 2 or before.count('"') % 2
                    or before.endswith(("/fog ", "$fog ")), before + match.group(0))

    def test_every_new_file_is_listed_with_what_removes_it(self):
        files = section(README, "## What it reads, writes, changes and deletes")
        for name in ("pane-", "wakeup.json", "tiny.json", "focus_sound", "motion"):
            self.assertIn(name, files)

    def test_what_it_touches_is_one_table_by_kind(self):
        files = section(README, "## What it reads, writes, changes and deletes")
        kinds = [row.split(" | ")[0].strip("| *") for row in files.splitlines()
                 if row.startswith("| **")]
        self.assertEqual(sorted(set(kinds)), ["Create", "Delete", "Read", "Run", "Update"])

    def test_what_it_touches_names_every_file_the_scripts_write(self):
        import fog
        import runs
        import settings
        import tiny
        files = section(README, "## What it reads, writes, changes and deletes")
        for name in (*fog.FILES.values(), fog.HIDDEN, fog.NUMBERS, fog.NOT_TODAY,
                     settings.SETTINGS, settings.STATE, runs.TURN, tiny.TINY,
                     ".lock", ".tmp", "focus.json.damaged", "__pycache__",
                     "BRAIN_FOG_HORN_DIR"):
            self.assertIn(name, files)

    def test_what_it_touches_names_every_program_it_starts(self):
        files = section(README, "## What it reads, writes, changes and deletes")
        for program in ("tmux", "osascript", "`open", "wezterm", "kitty", "wt.exe",
                        "cmd.exe", "wsl.exe", "gnome-terminal", "konsole",
                        "x-terminal-emulator", "xterm", "afplay", "powershell.exe",
                        "notify-send", "gdbus", "canberra-gtk-play", "paplay",
                        "pane.py", "xdg-open", "`start", "gh issue view"):
            self.assertIn(program, files)

    def test_what_it_touches_says_where_logs_are_and_what_leaves(self):
        files = section(README, "## What it reads, writes, changes and deletes")
        for words in ("~/.claude/projects", "CLAUDE_CONFIG_DIR", "~/.codex/sessions",
                      "CODEX_HOME", "The scripts send nothing over the network",
                      "model provider", "`gh` uses the network", "new empty file",
                      "clears the window", "notification list"):
            self.assertIn(words, files)

    def test_the_linux_blank_file_has_a_named_place(self):
        line = next(l for l in SKILL_TEXT.splitlines() if "`xdg-open` (Linux)" in l)
        for words in ("`~/Documents`", "home folder", "a name that does not exist yet",
                      "Never in the current folder"):
            self.assertIn(words, line)
        files = section(README, "## What it reads, writes, changes and deletes")
        for text in (files, section(README, "### Tiny steps"), SECURITY):
            self.assertIn("`~/Documents`", text)
            self.assertIn("home folder", text)

    def test_the_site_access_list_matches_the_readme(self):
        site = (SKILL.parents[3] / "site/brain-fog-horn/index.html").read_text(
            encoding="utf-8")
        part = site.split('<h2 id="files">')[1].split('<h2 id="how">')[0]
        part = part.replace("<code>", "`").replace("</code>", "`").replace("&lt;", "<")
        part = part.replace("&gt;", ">")
        for kind in ("Create", "Read", "Update", "Delete", "Run"):
            self.assertIn(f"<h3>{kind}</h3>", part)
        for words in ("ideas.md", "board.md", "settings.json", "focus.json", "numbers.json",
                      "hidden.json", "not_today.json", "wakeup.json", "tiny.json",
                      ".lock", ".tmp", "focus.json.damaged", "__pycache__",
                      "BRAIN_FOG_HORN_DIR", "~/.claude/projects", "~/.codex/sessions",
                      "The scripts send nothing over the network", "model provider",
                      "`gh` uses the network", "clears the window", "notification list",
                      "`~/Documents`", "tmux", "osascript", "wezterm", "kitty", "wt.exe",
                      "cmd.exe", "wsl.exe", "gnome-terminal", "konsole",
                      "x-terminal-emulator", "xterm", "afplay", "powershell.exe",
                      "notify-send", "gdbus", "canberra-gtk-play", "paplay", "pane.py",
                      "xdg-open", "gh issue view", "14 days", "3 days", "1 hour"):
            self.assertIn(words, part)

    def test_codex_and_tries_are_stated_as_the_trial_shows(self):
        repo = SKILL.parents[3]
        self.assertNotIn("Not yet tested in Codex", README)
        self.assertNotRegex(README, r"\| Untested\.|\. Untested\.|Untested\. No")
        self.assertNotIn("are untested.", section(README, "## FAQ"))
        spec = (repo / "docs/superpowers/specs/2026-12-07-fog-breaks-design.md").read_text(
            encoding="utf-8")
        self.assertNotIn("\n- Not yet tried.\n", spec)
        trial = (repo / "docs/superpowers/trials/2026-12-07-macos-pane-trial.md").read_text(
            encoding="utf-8")
        self.assertNotRegex(trial, r"\b[0-9a-f]{7}\b")
        self.assertIn("`/fog simpler`, with no text", trial)
        for name in ("architecture.svg", "architecture.html"):
            self.assertIn('plan*, "simpler"', (SKILL / "docs" / name).read_text(encoding="utf-8"))
        third = (repo / "THIRD-PARTY.md").read_text(encoding="utf-8").split("## i-have-adhd")[1]
        self.assertIn("brain-fog-horn", third.split("\n## ")[0])
        site = (repo / "site/brain-fog-horn/index.html").read_text(encoding="utf-8")
        features = site.split("<ul>", 1)[1].split("</ul>")[0]
        self.assertIn("simpler", features)
        for path in [*(SKILL / "docs").glob("*.*"), SKILL / "README.md",
                     repo / "site/brain-fog-horn/index.html"]:
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"\bbehavior")

    def test_non_mac_platforms_are_marked_not_tried(self):
        table = section(README, "### Where it opens")
        for row in ("Windows Terminal", "Older Windows console", "WSL", "GNOME",
                    "Konsole", "WezTerm", "kitty"):
            self.assertRegex(table, rf"{row}.*not tried")

    def test_notifications_are_sent_not_delivered(self):
        self.assertNotIn("delivered", README.lower())

    def test_no_text_says_it_starts_no_other_program(self):
        self.assertNotIn("It starts no other program", README + SECURITY)


if __name__ == "__main__":
    unittest.main()
