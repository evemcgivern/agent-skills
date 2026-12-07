"""The "where was I?" choices name an item by its project, as the TOP 3 rows do."""

import json
import re
from datetime import datetime, timedelta

from focus_base import Base

HOUR = 60
SENTENCE = "We have a search page in progress and need a review"


class ChoiceLabels(Base):
    def choices(self):
        return json.loads(self.fog("board", "--json").stdout)["choices"]

    def test_a_choice_names_the_project_not_the_sentence(self):
        self.session(1, 8 * HOUR, folder_name="trail-map", title=SENTENCE)
        self.session(2, 4 * HOUR, folder_name="photo-sort", title="Ok, sorting from kitchen")
        got = self.choices()
        self.assertRegex(got[0], r"^trail-map - search page progress review: .* - suggested, waiting 8 hours \(board \d+\)$")
        self.assertRegex(got[1], r"^photo-sort - sorting kitchen: ")
        self.assertEqual(got[-1], "Something else")
        for words in ("We have", "Ok", "progress and"):
            self.assertNotIn(words, " ".join(got))

    def test_two_choices_of_one_project_get_a_short_topic_word(self):
        self.session(1, 8 * HOUR, folder_name="trail-map", title=SENTENCE)
        self.session(2, 4 * HOUR, folder_name="trail-map",
                     title="Sort the vacation photos for gifts")
        got = self.choices()
        self.assertRegex(got[0], r"^trail-map - search page progress review: ")
        self.assertRegex(got[1], r"^trail-map - Sort vacation photos gifts: ")

    def test_a_permission_line_uses_its_sessions_folder(self):
        self.session(1, 8 * HOUR, folder_name="trail-map", title=SENTENCE)
        since = (datetime.now() - timedelta(days=10)).strftime("%Y-%m-%d %H:%M")
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "board.md").write_text(
            "# Board\n\n## Waiting on you\n\n- [ ] **" + SENTENCE + "**: needs your OK."
            " · tool: Bash · session: sess-1 · since " + since + " · id: abcd\n",
            encoding="utf-8")
        got = self.choices()
        self.assertRegex(got[0], r"^trail-map[ :]")
        self.assertNotIn("agent in", " ".join(got))

    def test_a_line_with_no_known_folder_uses_its_topic(self):
        self.fog("wait-you", "atlas", "pick a color")
        self.assertRegex(self.choices()[0], r"^atlas: needs you to do something")

    def test_the_same_names_as_the_top_3_rows(self):
        self.session(1, 8 * HOUR, folder_name="trail-map", title=SENTENCE)
        self.session(2, 4 * HOUR, folder_name="photo-sort", title="Ok, sorting")
        self.session(3, 2 * HOUR, folder_name="atlas", title="Anything at all here")
        names = [re.sub(r": .*$", "", c) for c in self.choices()[:3]]
        rows = [re.sub(r"^\d+\. (\(board \d+\) )?|  \(.*$", "", line[2:-2].rstrip())
                for line in self.fog("top3").stdout.splitlines()
                if re.match(r"║ \d\. ", line)]
        self.assertEqual([n.split(" - ")[0] for n in names], ["trail-map", "photo-sort", "atlas"])
        for name, row in zip(names, rows):
            self.assertTrue(name.startswith(row), (name, row))

    def test_the_shape_is_unchanged_and_the_names_are_safe(self):
        for n in range(1, 6):
            self.session(n, n * HOUR, folder_name=f"proj{n}", title="a `rm $(x)` b")
        got = self.choices()
        self.assertEqual(len(got), 4)
        self.assertEqual(got[-1], "Something else")
        self.assertIn(" - suggested, waiting ", got[0])
        self.assertTrue(all(" - suggested" not in c for c in got[1:]))
        for bad in "`$(":
            self.assertNotIn(bad, re.sub(r" \(board \d+\)", "", " ".join(got)))
