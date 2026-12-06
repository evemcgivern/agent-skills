import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import fogfile  # noqa: E402

IDEAS = """# Ideas

## Open
- [ ] dark mode for the map · project: agent-skills · added 2026-12-05 · id: k3f9

## Done
- [x] export as CSV · project: atlas · added 2026-11-02 · done 2026-12-05 · id: p01a

## Dropped
- [x] old logo idea · project: site · added 2026-10-01 · dropped 2026-12-05 · id: z9q2
"""

BOARD = """# Board

## Waiting on you
- [ ] **agent-skills**: click Finish in Part 2 of the release form · since 2026-12-05 14:02 · session: 3f2a · id: b7c1

## Waiting on someone else
- [ ] **agent-skills**: review of PR 12 · who: Sam · since 2026-12-05 · id: c1d4

## Done
- [x] **site**: approve copy · who: Ana · since 2026-12-01 · done 2026-12-04 · id: e5f6
"""


def idea(text, project="agent-skills"):
    return fogfile.Item("idea", text, "Open",
                        {"project": project, "added": "2026-12-05"}, "", None)


def add(text, **kw):
    return lambda doc: doc.add(idea(text, **kw))


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.path = self.dir / "ideas.md"
        self.lock = self.dir / "ideas.md.lock"

    def write(self, text):
        self.path.write_bytes(text.encode("utf-8"))

    def read(self):
        return self.path.read_bytes().decode("utf-8")

    def update(self, change, kind="idea"):
        return fogfile.locked_update(self.path, change, kind)


class FormatTests(Base):
    def test_round_trip_keeps_file_byte_for_byte(self):
        for text, kind in ((IDEAS, "idea"), (BOARD, "board")):
            for sample in (text, text.replace("\n", "\r\n")):
                self.assertEqual(fogfile.render(fogfile.parse(sample, kind)), sample)

    def test_sample_lines_are_read_as_items(self):
        first = fogfile.parse(BOARD, "board").items("Waiting on you")[0]
        self.assertEqual(first.text, "click Finish in Part 2 of the release form")
        self.assertEqual(first.id, "b7c1")
        self.assertEqual(first.fields, {"topic": "agent-skills",
                                        "since": "2026-12-05 14:02",
                                        "session": "3f2a"})

    def test_changed_item_is_rewritten_in_place(self):
        doc = fogfile.parse(BOARD, "board")
        doc.items("Waiting on you")[0].text = "click Done"
        self.assertEqual(
            fogfile.render(doc),
            BOARD.replace("click Finish in Part 2 of the release form", "click Done"))

    def test_unknown_lines_survive_every_write(self):
        before = IDEAS.replace("## Open\n", "## Open\nrandom note\n") + \
            "\n## My heading\n  - indented  \n- [ ] hand typed\n"
        self.write(before)
        self.update(add("new one"))
        lines = self.read().split("\n")
        new = [line for line in lines if "new one" in line]
        self.assertEqual(len(new), 1)
        lines.remove(new[0])
        self.assertEqual("\n".join(lines), before)

    def test_round_trip_odd_text(self):
        saved = self.update(add("ünïcode 🚀 # - [ ] x\r\nsecond"))
        want = "ünïcode 🚀 # - [ ] x second"
        self.assertEqual(saved.text, want)
        self.assertEqual(fogfile.parse(self.read(), "idea").items("Open")[0].text, want)

    def test_text_that_looks_like_fields_reads_back_unchanged(self):
        for text in ("# lead", "a · who: Bob", "x · added 2026-01-01",
                     "back\\· slash · id: zzzz", "long " * 5000 + "end"):
            self.update(add(text))
            got = fogfile.parse(self.read(), "idea").items("Open")[-1]
            self.assertEqual(got.text, text)
            self.assertEqual(set(got.fields), {"project", "added"})

    def test_crlf_file_keeps_crlf(self):
        self.write(IDEAS.replace("\n", "\r\n"))
        self.update(add("new one"))
        data = self.path.read_bytes()
        self.assertIn(b"new one", data)
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))

    def test_mixed_line_endings_are_kept_and_all_items_read(self):
        mixed = IDEAS.replace("## Open\n", "## Open\r\n").replace(
            "id: p01a\n", "id: p01a\r\n")
        self.write(mixed)
        self.assertEqual([i.id for i in fogfile.parse(mixed, "idea").items()],
                         ["k3f9", "p01a", "z9q2"])
        saved = self.update(add("new one"))
        line = f"- [ ] new one · project: agent-skills · added 2026-12-05 · id: {saved.id}\n"
        self.assertEqual(self.read().replace(line, ""), mixed)

    def test_bom_is_accepted_and_not_written_back(self):
        self.path.write_bytes(b"\xef\xbb\xbf" + IDEAS.encode("utf-8"))
        self.update(add("new one"))
        self.assertTrue(self.path.read_bytes().startswith(b"# Ideas"))

    def test_missing_file_created_with_sections(self):
        self.update(lambda doc: None)
        self.assertEqual(self.read(), "# Ideas\n\n## Open\n\n## Done\n\n## Dropped\n")
        board = self.dir / "board.md"
        fogfile.locked_update(board, lambda doc: None, "board")
        self.assertEqual(
            board.read_text("utf-8"),
            "# Board\n\n## Waiting on you\n\n## Waiting on someone else\n\n## Done\n")

    def test_new_item_goes_under_its_section_with_an_id(self):
        saved = self.update(add("first"))
        self.assertRegex(saved.id, r"^[a-z0-9]{4}$")
        self.assertIn(
            "## Open\n- [ ] first · project: agent-skills · added 2026-12-05 · id: "
            + saved.id + "\n\n## Done", self.read())

    def test_missing_section_is_added_at_end(self):
        self.write(IDEAS.split("\n## Dropped")[0])
        self.update(lambda doc: doc.move(doc.items("Open")[0], "Dropped",
                                         dropped="2026-12-06"))
        self.assertTrue(self.read().endswith(
            "\n\n## Dropped\n- [x] dark mode for the map · project: agent-skills"
            " · added 2026-12-05 · dropped 2026-12-06 · id: k3f9\n"))
        self.assertEqual(self.read().count("dark mode"), 1)

    def test_move_takes_indented_notes_along(self):
        self.write(IDEAS.replace("id: k3f9\n", "id: k3f9\n  a note\n"))
        self.update(lambda doc: doc.move(doc.items("Open")[0], "Done"))
        self.assertIn("id: k3f9\n  a note\n\n## Dropped", self.read())


class DuplicateTests(Base):
    def test_same_open_idea_is_not_saved_twice(self):
        first = self.update(add("dark mode"))
        before = self.read()
        again = self.update(add("  dark mode\n"))
        self.assertEqual(again.id, first.id)
        self.assertEqual(self.read(), before)

    def test_same_text_in_another_project_is_saved(self):
        self.update(add("dark mode"))
        self.update(add("dark mode", project="atlas"))
        self.assertEqual(self.read().count("dark mode"), 2)

    def test_open_idea_with_no_project_is_not_saved_twice(self):
        first = self.update(add("dark mode", project=""))
        again = self.update(add("dark mode", project=""))
        self.assertEqual(again.id, first.id)
        self.assertEqual(self.read().count("dark mode"), 1)

    def test_closed_idea_can_be_saved_again(self):
        self.write(IDEAS)
        self.update(add("export as CSV", project="atlas"))
        self.assertEqual(self.read().count("export as CSV"), 2)


class LockTests(Base):
    def age(self, path, seconds):
        path.write_text("someone else")
        then = time.time() - seconds
        os.utime(path, (then, then))

    def test_stale_lock_is_taken_over(self):
        self.age(self.lock, 31)
        self.update(add("after crash"))
        self.assertIn("after crash", self.read())
        self.assertEqual(os.listdir(self.dir), ["ideas.md"])

    def test_fresh_lock_times_out_with_text(self):
        self.age(self.lock, 0)
        with mock.patch.object(fogfile, "LOCK_WAIT_S", 0.2):
            with self.assertRaises(fogfile.SaveError) as caught:
                self.update(add("keep my words"))
        self.assertIn("keep my words", str(caught.exception))
        self.assertEqual(self.lock.read_text(), "someone else")
        self.assertFalse(self.path.exists())

    def test_replace_retries_then_reports_text(self):
        self.write(IDEAS)
        with mock.patch.object(fogfile, "REPLACE_RETRY_S", 0.2), \
                mock.patch.object(fogfile.os, "replace",
                                  side_effect=PermissionError("held")) as replace:
            with self.assertRaises(fogfile.SaveError) as caught:
                self.update(add("keep my words"))
        self.assertGreater(replace.call_count, 1)
        self.assertIn("keep my words", str(caught.exception))
        self.assertEqual(self.read(), IDEAS)
        self.assertEqual(os.listdir(self.dir), ["ideas.md"])

    def test_hand_edit_during_retry_is_not_overwritten(self):
        self.write(IDEAS)

        def editor_saves(*_):
            self.write(IDEAS + "typed meanwhile\n")
            raise PermissionError("held")

        with mock.patch.object(fogfile.os, "replace", side_effect=editor_saves):
            with self.assertRaises(fogfile.SaveError):
                self.update(add("keep my words"))
        self.assertEqual(self.read(), IDEAS + "typed meanwhile\n")

    def test_unreadable_file_reports_text_and_is_left_alone(self):
        self.path.write_bytes(b"caf\xe9\n")
        with self.assertRaises(fogfile.SaveError) as caught:
            self.update(add("keep my words"))
        self.assertIn("keep my words", str(caught.exception))
        self.assertEqual(self.path.read_bytes(), b"caf\xe9\n")

    def test_error_from_change_writes_nothing_and_frees_lock(self):
        with self.assertRaises(KeyError):
            self.update(lambda doc: {}["nope"])
        self.assertEqual(os.listdir(self.dir), [])

    @unittest.skipIf(os.name == "nt", "symlinks need extra rights on Windows")
    def test_symlinked_file_stays_a_link(self):
        target = self.dir / "vault.md"
        target.write_text(IDEAS, "utf-8")
        self.path.symlink_to(target)
        self.update(add("through the link"))
        self.assertTrue(self.path.is_symlink())
        self.assertIn("through the link", target.read_text("utf-8"))


class HelperTests(Base):
    def test_annotations_are_not_evaluated(self):
        # Python 3.9 cannot evaluate "str | None" and would fail to import.
        self.assertIsInstance(fogfile.Item.__annotations__["raw"], str)

    def test_ids_unique(self):
        seen = set()
        for _ in range(500):
            new = fogfile.new_id(seen)
            self.assertRegex(new, r"^[a-z0-9]{4}$")
            self.assertNotIn(new, seen)
            seen.add(new)

    def test_data_dir_uses_variable_and_creates_it(self):
        want = self.dir / "a" / "b"
        with mock.patch.dict(os.environ, {"BRAIN_FOG_HORN_DIR": str(want)}):
            self.assertEqual(fogfile.data_dir(), want)
        self.assertTrue(want.is_dir())

    def test_data_dir_defaults_to_home(self):
        with mock.patch.dict(os.environ, {"BRAIN_FOG_HORN_DIR": ""}), \
                mock.patch.object(fogfile.Path, "home", return_value=self.dir):
            self.assertEqual(fogfile.data_dir(), self.dir / "brain-fog-horn")


if __name__ == "__main__":
    unittest.main()
