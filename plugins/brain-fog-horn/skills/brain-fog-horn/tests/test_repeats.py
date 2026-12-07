import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import fog  # noqa: E402
import sessions  # noqa: E402


def info(sid, tool="claude", needs="Ship it?", cwd="/p/map", acted=10.0, full=""):
    return sessions.SessionInfo(tool, sid, cwd, "topic", acted, "", "waiting-you",
                                needs, False, True, acted, full)


class Repeats(unittest.TestCase):
    def ids(self, found):
        return [i.session_id for i in fog.merge_repeats(found)[0]]

    def test_both_tools_in_one_folder_show_once(self):
        found = [info("a", "codex"), info("b")]
        kept, tools = fog.merge_repeats(found)
        self.assertEqual([i.session_id for i in kept], ["a"])
        self.assertIn("Claude Code and Codex",
                      fog.session_line(kept[0], tools["a"]))

    def test_anything_else_stays(self):
        found = [info("a"), info("same-tool"), info("b", "codex", cwd="/q/map"),
                 info("c", "codex", needs="Stop?"), info("d", needs=""),
                 info("e", "codex", needs="")]
        self.assertEqual(self.ids(found), [i.session_id for i in found])

    def test_unrecorded_questions_are_not_merged(self):
        found = [info("a", needs="approve the plan"),
                 info("b", "codex", needs="approve the plan")]
        self.assertEqual(self.ids(found), ["a", "b"])

    def test_one_copy_each_and_one_tool_is_never_merged(self):
        found = [info("x", "codex"), info("c1"), info("c2")]
        self.assertEqual(self.ids(found), ["x", "c2"])
        self.assertEqual(fog.pairs(found)["x"].session_id, "c1")
        self.assertNotIn("c2", fog.pairs(found))

    def test_cut_questions_are_compared_whole(self):
        def cut(sid, tool, end):
            return info(sid, tool, needs="Drop the…", full="Drop the " + end)
        self.assertEqual(self.ids([cut("a", "claude", "index?"),
                                   cut("b", "codex", "backup?")]), ["a", "b"])
        self.assertEqual(self.ids([cut("a", "claude", "index?"),
                                   cut("b", "codex", "index?")]), ["a"])


class Splitting(unittest.TestCase):
    def test_a_question_before_more_text_is_still_found(self):
        for after in ("2 files are staged.", "npm test passes.", "yes/no"):
            self.assertEqual(sessions._needs("Push it? " + after), "Push it?", after)

    def test_a_sentence_that_starts_lowercase_is_its_own(self):
        self.assertEqual(sessions._needs("All ready. git is next, push?"),
                         "git is next, push?")

    def test_an_abbreviation_does_not_end_a_sentence(self):
        for ask in ("Cap it at approx. 5 retries?", "Use Postgres vs. SQLite?",
                    "Reply to Dr. Smith?", "Fix issue no. 12?",
                    "Add tests, docs, etc. before merging?",
                    "What does 17 U.S.C. § 508 say?"):
            self.assertEqual(sessions._needs(ask), ask)

    def test_a_long_word_is_cut_inside(self):
        self.assertEqual(len(sessions._clip("See " + "a" * 200, 120)), 120)


if __name__ == "__main__":
    unittest.main()
