"""The optional tips. Synthetic data only."""

import json
import re

from focus_base import Base, SKILL

import focus  # noqa: E402  (focus_base sets the import path)
import idea_hook  # noqa: E402
import tips  # noqa: E402

SKILL_TEXT = (SKILL / "SKILL.md").read_text(encoding="utf-8")
BRANDS = ("Headspace", "Calm", "brain.fm", "Glassdoor", "Sunsama", "YouTube")


class TipBoxes(Base):
    def test_each_tip_is_a_box_that_fits_with_source_evidence_and_the_notice(self):
        """Each of the nine tips shows as a TIP box at most 44 columns wide, with a Source
        line, an Evidence line and "Not medical advice."."""
        fog = focus.load_fog()
        for number in range(1, 10):
            done = self.fog("tip", str(number))
            self.assertEqual(done.returncode, 0, done.stderr)
            rows = done.stdout.splitlines()
            self.assertTrue(rows[0].startswith("══ TIP "))
            for row in rows:
                self.assertLessEqual(fog.text_width(row), 44, row)
            text = done.stdout
            self.assertIn("Source: ", text)
            self.assertIn("Evidence: ", text)
            self.assertIn("Not medical advice.", text)

    def test_the_third_tip_has_one_source_line(self):
        """Tip 3 shows one Source line, the Leroy and Glomb 2018 study, with its link."""
        text = self.fog("tip", "3").stdout
        self.assertEqual(text.count("Source:"), 1)
        self.assertIn("Source: Leroy and Glomb 2018", text)
        self.assertIn("https://doi.org/10.1287/orsc.2017.1184", text)

    def test_the_link_is_plain_text_that_can_be_read_back(self):
        """The link rows of each box join back into the full link, with no marks
        around it."""
        for number, tip in enumerate(tips.TIPS, 1):
            rows = tips.tip_lines(number)
            start = next(i for i, r in enumerate(rows) if r.startswith("Source:"))
            start += 1
            while rows[start].startswith("  "):
                start += 1
            end = next(i for i, r in enumerate(rows) if r.startswith("Evidence:"))
            self.assertEqual("".join(rows[start:end]), tip[3])

    def test_the_tip_numbers_in_the_data_match_the_list(self):
        """There are nine tips, in the fixed order of the list."""
        self.assertEqual(len(tips.TIPS), 9)
        names = [t[0] for t in tips.TIPS]
        self.assertEqual(names[0], "Start tiny")
        self.assertEqual(names[4], "Count down from 5")


class NextTip(Base):
    def test_the_counter_cycles_one_to_nine_then_back_to_one(self):
        """Asking for a tip ten times shows tips 1 to 9, then tip 1 again."""
        seen = []
        for _ in range(10):
            done = self.fog("tip", "--json")
            self.assertEqual(done.returncode, 0, done.stderr)
            seen.append(json.loads(done.stdout)["number"])
        self.assertEqual(seen, [1, 2, 3, 4, 5, 6, 7, 8, 9, 1])

    def test_the_state_file_holds_only_a_small_whole_number(self):
        """After a tip, the state file has the key "tips" with a whole number, and
        no tip text."""
        self.fog("tip")
        state = json.loads((self.dir / "focus.json").read_text(encoding="utf-8"))
        self.assertEqual(state["tips"], 1)
        self.assertNotIn("Start tiny", json.dumps(state))

    def test_a_bad_stored_value_is_dropped(self):
        """A stored value that is not a small whole number is ignored, so the next
        tip is tip 1."""
        self.dir.mkdir(parents=True)
        (self.dir / "focus.json").write_text('{"tips": "x"}', encoding="utf-8")
        self.assertEqual(json.loads(self.fog("tip", "--json").stdout)["number"], 1)

    def test_asking_for_one_tip_by_number_leaves_the_counter_alone(self):
        """"tip 4" shows tip 4 and does not move which tip comes next."""
        self.fog("tip")
        self.assertIn("hours", self.fog("tip", "4").stdout)
        self.assertEqual(json.loads(self.fog("tip", "--json").stdout)["number"], 2)

    def test_nothing_is_written_until_a_tip_is_asked_for(self):
        """The list and a tip by number write no state file."""
        self.fog("tip", "--all")
        self.fog("tip", "2")
        self.assertFalse((self.dir / "focus.json").exists())


class AllTips(Base):
    def test_the_short_list_names_all_nine_tips(self):
        """"tip --all" shows a TIPS box that lists the nine tips by number, with the
        notice."""
        done = self.fog("tip", "--all")
        self.assertEqual(done.returncode, 0, done.stderr)
        for number, tip in enumerate(tips.TIPS, 1):
            self.assertIn(f"{number}. {tip[0]}", done.stdout)
        self.assertIn("══ TIPS ", done.stdout)
        self.assertIn("Not medical advice.", done.stdout)


class BadNumbers(Base):
    def test_numbers_outside_one_to_nine_give_a_plain_error_line(self):
        """"tip 10", "tip 0" and "tip abc" print one plain line on the error
        stream, show no box and write nothing to the screen."""
        for bad in ("10", "0", "abc", "2.5"):
            done = self.fog("tip", bad)
            self.assertEqual(done.returncode, 1, bad)
            self.assertEqual(done.stdout, "")
            self.assertEqual(done.stderr.strip(),
                             "Tip number must be a whole number from 1 to 9.")


class BreakTips(Base):
    def test_the_three_break_tips_and_their_sources(self):
        expected = {
            7: ("A short nap can help you feel more alert.",
                "https://pmc.ncbi.nlm.nih.gov/articles/PMC8507757/"),
            8: ("Bright light may help you feel a little more alert in the daytime.",
                "https://pmc.ncbi.nlm.nih.gov/articles/PMC8848614"),
            9: ("Caffeine can ease afternoon sleepiness. Skip it if it is not right for you.",
                "https://pubmed.ncbi.nlm.nih.gov/9401427/"),
        }
        for number, (text, link) in expected.items():
            self.assertEqual(tips.TIPS[number - 1][1], text)
            self.assertEqual(tips.TIPS[number - 1][3], link)
            self.assertIn("not tested in adults with ADHD", tips.TIPS[number - 1][4])
            section = (SKILL / "SOURCES.md").read_text(encoding="utf-8").split(f"## {number}. ")[1]
            self.assertIn(text, section)
            self.assertIn(link, section)

    def test_the_break_tips_name_the_article_and_state_the_limits(self):
        expected = {
            7: ("Effects of a Short Daytime Nap on the Cognitive Performance", "IJERPH 2021",
                ("small effect", "lab studies", "modest quality", "15 to 90 minutes",
                 "mean 55")),
            8: ("Alerting effects of light in healthy individuals", "Neural Regen Res 2022",
                ("self-reported only (SMD 0.22)",
                 "objective alertness showed no significant effect")),
            9: ("Suppression of sleepiness in drivers", "Psychophysiology 1997",
                ("Reyner and Horne", "driving simulator")),
        }
        for number, (title, journal, notes) in expected.items():
            _, _, source, _, evidence = tips.TIPS[number - 1]
            self.assertIn(title, source)
            self.assertIn(journal, source)
            for note in notes:
                self.assertIn(note, source + "; " + evidence)

    def test_tip_10_is_refused(self):
        done = self.fog("tip", "10")
        self.assertEqual(done.returncode, 1)


class NoBrands(Base):
    def test_no_tip_names_a_brand(self):
        """No tip text, source name or link holds a brand name from the list."""
        every = " ".join(" ".join(t) for t in tips.TIPS).lower()
        for brand in BRANDS:
            self.assertNotIn(brand.lower(), every)

    def test_tip_text_has_no_idioms_from_the_banned_list(self):
        """The tip sentences do not use "jump", "kick" or "dive"."""
        for tip in tips.TIPS:
            self.assertIsNone(re.search(r"\b(jump|kick|dive|hack)\b", tip[1], re.I))


class Routing(Base):
    def test_the_phrases_are_routed_to_the_skill(self):
        """"give me a tip" and "show all tips" are in the hook's phrase list, in the
        skill description, in the skill table and in a rule."""
        for phrase in ("give me a tip", "show all tips"):
            self.assertIn(phrase, idea_hook.PHRASES)
            description = re.search(r"^description: '(.*)'$", SKILL_TEXT, re.M)[1]
            self.assertIn(f'"{phrase}"', description)
            self.assertTrue(re.search(rf'^\| "{phrase}" \|', SKILL_TEXT, re.M))
        self.assertTrue(re.search(r"^19\. Tips are off until the user asks", SKILL_TEXT,
                                  re.M))

    def test_nothing_else_shows_a_tip_on_its_own(self):
        """The check-in, top 3 and break code never mention tips."""
        for name in ("focus.py", "focus_hook.py"):
            code = (SKILL / "scripts" / name).read_text(encoding="utf-8").lower()
            self.assertNotIn("tips", code)


class SourcesFile(Base):
    def test_the_box_names_the_source_and_points_to_the_file(self):
        for number in range(1, len(tips.TIPS) + 1):
            text = self.fog("tip", str(number)).stdout
            self.assertIn("Full source: SOURCES.md", text)
            short = tips.TIPS[number - 1][2].split(",")[0]
            self.assertIn(f"Source: {short}", text)
            self.assertNotIn('"', text.split("Source:")[1].split("\n")[0])

    def test_the_file_holds_every_tip_with_full_source_link_and_evidence(self):
        text = (SKILL / "SOURCES.md").read_text(encoding="utf-8")
        for number, (name, tip, source, link, evidence) in enumerate(tips.TIPS, 1):
            for part in (f"## {number}. {name}", tip, source, link, evidence):
                self.assertIn(part, text)
        self.assertIn("gives no medical advice", text)
