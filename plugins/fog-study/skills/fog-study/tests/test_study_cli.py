from __future__ import annotations

import json
import os
import time
import unittest
from pathlib import Path

from study_base import Base

import outline
import store

NO_SITTING = "No study sitting is open."
IDLE = "The study sitting closed after 60 idle minutes. Your ticks are saved."
DONE = ("That is about 65% of the pieces planned for this sitting. "
        "That counts as done. Stop here, or go on?")
NOT_CUT = "No pieces are saved for this document. Cut it first."


class CliBase(Base):
    def write_doc(self, name: str, text: str) -> Path:
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return path

    def out(self, *args, cwd=None) -> list:
        done = self.study(*args, cwd=cwd)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return done.stdout.splitlines()

    def refused(self, *args) -> str:
        done = self.study(*args)
        self.assertEqual((done.returncode, done.stdout), (1, ""), done.stderr)
        self.assertNotIn("Traceback", done.stderr)
        lines = done.stderr.splitlines()
        self.assertEqual(len(lines), 1, done.stderr)
        return lines[0]

    def cut3(self, name: str = "notes.md") -> Path:
        doc = self.write_doc(name, "# A\nsecret words\n# B\n# C\n")
        self.out("cut", "--", doc, "A", "line 1", "B", "line 3", "C", "line 4")
        return doc

    def key(self, path: Path) -> str:
        return store.doc_key(path=path.resolve())

    def doc_files(self) -> list:
        return sorted(p.name for p in self.dir.glob("study-*.json")
                      if p.name != store.SITTING)

    def sitting(self) -> dict | None:
        return store.read(self.dir / store.SITTING)

    def edit_sitting(self, **changes) -> None:
        data = {**self.sitting(), **changes}
        (self.dir / store.SITTING).write_text(json.dumps(data), encoding="utf-8")

    def check_json(self, *args) -> dict:
        lines = self.out("check", "--json", *args)
        self.assertEqual(len(lines), 1)
        return json.loads(lines[0])


class SittingTest(CliBase):
    def test_new_cut_sit_finished_and_the_file_holds_no_text(self):
        doc = self.write_doc("notes.md", "# A\nsecret words\n# B\n# C\n")
        self.assertEqual(self.out("check", "--", doc),
                         ["No saved progress for this document."])
        self.assertEqual(
            self.out("cut", "--", doc, "A", "line 1", "B", "line 3", "C", "line 4"),
            ["Saved 3 pieces.", "Recommended for this sitting: 3."])
        self.assertNotIn("secret", "".join(
            p.read_text() for p in self.dir.glob("study-*.json")))
        lines = self.out("sit", "--plan", "2", "--", doc)
        self.assertEqual(lines[0], "Ticked: 0 of 3")
        self.assertEqual(lines[-5:], [
            "", "Piece 1 of 3: A", "Starts: line 1",
            "Ends: where piece 2 starts (line 3)", f"File: {doc.resolve()}"])
        self.assertEqual(self.out("where"), lines)
        lines = self.out("finished")
        self.assertEqual(lines[:2], ["Ticked: A.", "Ticked: 1 of 3"])
        self.assertEqual(lines[-4], "Piece 2 of 3: B")

    def test_a_file_document_names_its_file_with_each_piece(self):
        doc = self.write_doc("notes.md", "x")
        self.out("cut", "--", doc, "A", "1", "B", "2", "C", "3", "D", "4", "E", "5")
        line = f"File: {doc.resolve()}"
        for words in (("sit", "--plan", "5", "--", doc), ("where",),
                      ("finished",), ("skip",)):
            self.assertEqual(self.out(*words)[-1], line, words)

    def test_pasted_text_has_no_file_line(self):
        self.out("cut", "--pasted", "--", "Notes", "A", "1", "B", "2")
        lines = self.out("sit", "--pasted", "--plan", "2", "--", "Notes")
        self.assertEqual(lines[-1], "Ends: where piece 2 starts (2)")

    def test_65_percent_is_said_once_and_holds_the_next_piece(self):
        doc = self.write_doc("four.md", "x")
        self.out("cut", "--", doc, "A", "1", "B", "2", "C", "3", "D", "4")
        self.out("sit", "--plan", "3", "--", doc)
        self.assertIn("Piece 2 of 4: B", self.out("finished"))
        self.assertEqual(self.out("finished"), [
            "Ticked: B.", DONE, "Ticked: 2 of 4", "  [x] 1. A", "  [x] 2. B",
            "> [ ] 3. C", "  [ ] 4. D"])
        self.assertTrue(self.sitting()["said_done"])
        self.assertIn("Piece 3 of 4: C", self.out("where"))
        lines = self.out("finished")
        self.assertNotIn(DONE, lines)
        self.assertIn("Piece 4 of 4: D", lines)

    def held_piece(self) -> Path:
        """A sitting that has just printed the 65% line: C is next, not shown."""
        doc = self.write_doc("five.md", "x")
        self.out("cut", "--", doc, *"A1B2C3D4E5")
        self.out("sit", "--plan", "3", "--", doc)
        self.out("finished")
        self.assertIn(DONE, self.out("finished"))
        return doc

    def test_a_piece_not_shown_yet_is_shown_not_ticked_or_skipped(self):
        for command in ("finished", "skip"):
            doc = self.held_piece()
            lines = self.out(command)
            self.assertEqual(lines[0], "Ticked: 2 of 5", command)
            self.assertIn("Piece 3 of 5: C", lines, command)
            self.assertEqual(self.doc_json(self.key(doc))["ticked"], [0, 1])
            self.assertEqual(self.sitting()["skipped"], [], command)
            # Now it has been shown, so the next one counts.
            self.out("finished")
            self.assertEqual(self.doc_json(self.key(doc))["ticked"], [0, 1, 2])
            self.out("forget", "--", doc)

    def test_where_clears_the_not_shown_mark(self):
        doc = self.held_piece()
        self.out("where")
        self.assertIn("Ticked: C.", self.out("finished"))
        self.assertEqual(self.doc_json(self.key(doc))["ticked"], [0, 1, 2])

    def test_a_sitting_file_without_the_mark_still_loads(self):
        doc = self.cut3()
        self.out("sit", "--plan", "2", "--", doc)
        data = self.sitting()
        del data["unshown"]
        (self.dir / store.SITTING).write_text(json.dumps(data), encoding="utf-8")
        self.assertIn("Ticked: A.", self.out("finished"))

    def test_all_ticked_closes_the_sitting(self):
        doc = self.cut3()
        self.out("sit", "--plan", "3", "--", doc)
        self.out("finished")
        self.out("finished")
        self.out("where")
        self.assertEqual(self.out("finished"),
                         ["Ticked: C.", "All 3 pieces are ticked."])
        self.assertIsNone(self.sitting())
        self.assertEqual(self.out("where"), [NO_SITTING])

    def test_skip_moves_on_without_a_tick(self):
        doc = self.cut3()
        self.out("sit", "--plan", "3", "--", doc)
        lines = self.out("skip")
        self.assertEqual(lines[:2],
                         ["Skipped: A. It stays unticked.", "Ticked: 0 of 3"])
        self.assertIn("Piece 2 of 3: B", lines)
        self.assertEqual(self.doc_json(self.key(doc))["ticked"], [])
        self.out("finished")
        # C is ticked, so only the skipped A is left: it comes round again.
        lines = self.out("finished")
        self.assertEqual(lines[:2], ["Ticked: C.", DONE])
        self.assertIn("> [ ] 1. A", lines)

    def test_skipping_the_only_piece_left_stops_without_claiming_all_ticked(self):
        doc = self.cut3()
        self.out("sit", "--plan", "3", "--", doc)
        self.out("finished")
        self.out("finished")
        self.out("where")
        self.assertEqual(self.out("skip"), [
            "Skipped: C. It stays unticked.",
            "Stopped. Ticked: 2 of 3. Your place is saved."])
        self.assertIsNone(self.sitting())
        self.assertEqual(self.out("where"), [NO_SITTING])

    def test_stop_keeps_the_ticks(self):
        doc = self.cut3()
        self.out("sit", "--plan", "2", "--", doc)
        self.out("finished")
        self.assertEqual(self.out("stop"),
                         ["Stopped. Ticked: 1 of 3. Your place is saved."])
        self.assertIsNone(self.sitting())
        self.assertEqual(self.doc_json(self.key(doc))["ticked"], [0])

    def test_progress_survives_a_new_process(self):
        doc = self.cut3()
        self.out("sit", "--plan", "2", "--", doc)
        self.out("finished")
        self.assertEqual(self.out("check", "--", doc), [
            "Saved progress: 1 of 3 ticked.", "Recommended for this sitting: 2."])

    def test_a_fully_ticked_document_is_not_planned(self):
        doc = self.cut3()
        self.out("sit", "--plan", "3", "--", doc)
        for command in ("finished", "finished", "where", "finished"):
            self.out(command)
        self.assertEqual(self.out("sit", "--plan", "1", "--", doc),
                         ["All 3 pieces are ticked."])
        self.assertIsNone(self.sitting())

    def test_a_saved_tick_is_said_when_the_sitting_cannot_be_saved(self):
        doc = self.cut3()
        self.out("sit", "--plan", "2", "--", doc)
        (self.dir / (store.SITTING + ".lock")).write_text("")
        done = self.study("finished")
        self.assertEqual((done.returncode, done.stdout), (1, "Ticked: A.\n"))
        self.assertRegex(done.stderr, r"^Not saved \(.+\): study-sitting\.json\n$")
        self.assertEqual(self.doc_json(self.key(doc))["ticked"], [0])

    def test_plan_out_of_range_is_refused(self):
        doc = self.cut3()
        for plan in ("0", "4", "-1", "two", "1.5"):
            self.assertEqual(self.refused("sit", "--plan", plan, "--", doc),
                             "Plan must be a whole number from 1 to 3.", plan)
        self.assertIsNone(self.sitting())

    def test_no_sitting_open(self):
        for command in ("finished", "skip", "where", "stop", "forget"):
            self.assertEqual(self.out(command), [NO_SITTING], command)

    def test_a_new_sit_replaces_the_open_sitting_and_keeps_ticks(self):
        first, second = self.cut3(), self.write_doc("other.md", "x")
        self.out("cut", "--", second, "Z", "top")
        self.out("sit", "--plan", "2", "--", first)
        self.out("finished")
        self.assertIn("Piece 1 of 1: Z", self.out("sit", "--plan", "1", "--", second))
        self.assertEqual(self.sitting()["doc"], self.key(second))
        self.assertEqual(self.doc_json(self.key(first))["ticked"], [0])

    def go_idle(self) -> None:
        self.edit_sitting(last_active=time.time() - outline.IDLE_S - 1)

    def test_idle_sitting_closes_and_only_finished_ticks(self):
        doc = self.cut3()
        closed = [IDLE, f"File: {doc.resolve()}"]
        for command in ("skip", "where", "stop"):
            self.out("sit", "--plan", "2", "--", doc)
            self.go_idle()
            self.assertEqual(self.out(command), closed, command)
            self.assertIsNone(self.sitting())
            self.assertEqual(self.doc_json(self.key(doc))["ticked"], [], command)
        self.out("sit", "--plan", "2", "--", doc)
        self.go_idle()
        self.assertEqual(self.out("finished"), ["Ticked: A.", *closed])
        self.assertIsNone(self.sitting())
        self.assertEqual(self.doc_json(self.key(doc))["ticked"], [0])

    def test_idle_finished_does_not_tick_a_piece_not_shown(self):
        doc = self.held_piece()
        self.go_idle()
        self.assertEqual(self.out("finished"),
                         [IDLE, f"File: {doc.resolve()}"])
        self.assertIsNone(self.sitting())
        self.assertEqual(self.doc_json(self.key(doc))["ticked"], [0, 1])

    def test_idle_pasted_text_has_no_file_line(self):
        self.out("cut", "--pasted", "--", "Notes", "A", "1", "B", "2")
        self.out("sit", "--pasted", "--plan", "2", "--", "Notes")
        self.go_idle()
        self.assertEqual(self.out("finished"), ["Ticked: A.", IDLE])

    def test_idle_file_line_is_cleaned(self):
        doc = self.cut3()
        self.out("sit", "--plan", "2", "--", doc)
        data = {**self.doc_json(self.key(doc)), "path": "/a\x1b[2J\nb.md"}
        store.write(store.doc_file(self.key(doc)), data)
        self.go_idle()
        self.assertEqual(self.out("where"), [IDLE, "File: /a [2J b.md"])

    def test_an_idle_sitting_with_no_usable_document_still_closes(self):
        doc = self.cut3()
        for changes in ({"doc": "f" * 16}, {"doc": "../../etc"}):
            self.out("sit", "--plan", "2", "--", doc)
            self.edit_sitting(**changes)
            self.go_idle()
            self.assertEqual(self.out("finished"), [IDLE])
            self.assertIsNone(self.sitting())
        self.out("sit", "--plan", "2", "--", doc)
        self.go_idle()
        store.doc_file(self.key(doc)).write_text("{")
        self.assertEqual(self.out("where"), [IDLE])
        self.assertIsNone(self.sitting())

    def test_every_sitting_command_refreshes_last_active(self):
        doc = self.write_doc("five.md", "x")
        self.out("cut", "--", doc, *"A1B2C3D4E5")
        before = time.time()
        self.out("sit", "--plan", "5", "--", doc)
        self.assertGreaterEqual(self.sitting()["last_active"], before)
        for command in ("where", "finished", "skip"):
            old = time.time() - 600
            self.edit_sitting(last_active=old)
            self.out(command)
            self.assertGreater(self.sitting()["last_active"], old + 500, command)

    def test_a_hand_edited_sitting_out_of_range_does_not_crash(self):
        doc = self.cut3()
        for command in ("where", "finished", "skip"):
            self.out("sit", "--plan", "2", "--", doc)
            self.edit_sitting(current=99, planned=[0, 99], skipped=[50])
            lines = self.out(command)
            self.assertIn("Piece 1 of 3: A", lines, command)
            self.assertEqual(self.doc_json(self.key(doc))["ticked"], [], command)
        self.edit_sitting(current=None, planned=[99])
        self.assertIn("Piece 1 of 3: A", self.out("where"))
        self.assertNotIn(DONE, self.out("finished"))
        self.assertNotIn(DONE, self.out("finished"))

    def test_a_sitting_for_a_document_that_is_gone_is_closed(self):
        doc = self.cut3()
        for key in ("f" * 16, "../../etc"):
            self.out("sit", "--plan", "2", "--", doc)
            self.edit_sitting(doc=key)
            self.assertEqual(self.out("finished"), [NO_SITTING])
            self.assertIsNone(self.sitting())

    def test_a_foreign_sitting_file_is_left_alone(self):
        doc = self.cut3()
        path = self.dir / store.SITTING
        for content in ("{", '{"format": 1}'):
            path.write_text(content)
            for command in ("finished", "skip", "where", "stop"):
                self.assertRegex(self.refused(command),
                                 r"^Not saved \(.+\): study-sitting\.json$")
            self.assertEqual(path.read_text(), content)
        path.write_text("{")
        self.refused("sit", "--plan", "1", "--", doc)
        self.assertEqual(self.out("forget", "--", doc),
                         ["Forgot the progress for notes.md."])
        self.assertEqual(path.read_text(), "{")


class DocumentTest(CliBase):
    def test_changed_file_is_reported_and_keep_or_recut(self):
        doc = self.cut3()
        self.out("sit", "--plan", "2", "--", doc)
        self.out("finished")
        doc.write_text("# A\nother words\n")
        self.assertEqual(self.out("check", "--", doc),
                         ["This file has changed since it was cut into pieces."])
        self.assertEqual(self.check_json("--", doc)["status"], "changed")
        self.assertEqual(self.out("keep", "--", doc), ["Kept the old pieces."])
        self.assertEqual(self.check_json("--", doc)["status"], "same")
        doc.write_text("# A\n# New\n")
        self.assertEqual(
            self.out("cut", "--", doc, "New", "line 2", "A", "line 1"),
            ["Saved 2 pieces.", "Recommended for this sitting: 1."])
        self.assertEqual(self.doc_json(self.key(doc))["ticked"], [1])
        self.assertEqual(self.check_json("--", doc)["status"], "same")

    def test_a_recut_closes_the_sitting_on_that_document_only(self):
        doc, other = self.cut3(), self.write_doc("other.md", "x")
        self.out("sit", "--plan", "2", "--", doc)
        self.out("cut", "--", other, "Z", "top")
        self.assertIsNotNone(self.sitting())
        self.out("cut", "--", doc, "Q", "top")
        self.assertIsNone(self.sitting())

    def test_moved_file_keeps_its_progress(self):
        doc = self.cut3()
        self.out("sit", "--plan", "2", "--", doc)
        self.out("finished")
        old, new = doc.resolve(), self.dir / "renamed.md"
        doc.rename(new)
        self.assertEqual(self.out("check", "--", new), [
            f"Found your progress from {old}.", "Saved progress: 1 of 3 ticked.",
            "Recommended for this sitting: 2."])
        self.assertEqual(self.doc_files(), [f"study-{self.key(new)}.json"])
        saved = self.doc_json(self.key(new))
        self.assertEqual((saved["path"], saved["title"], saved["ticked"]),
                         (str(new.resolve()), "renamed.md", [0]))
        # The open sitting moves with it.
        self.assertIn("Piece 2 of 3: B", self.out("where"))
        new.rename(doc)
        self.assertEqual(self.check_json("--", doc), {
            "status": "moved", "ticked": 1, "total": 3, "recommended": 2,
            "moved_from": str(new.resolve())})

    def test_a_copy_starts_fresh_and_the_original_keeps_its_progress(self):
        doc = self.cut3()
        self.out("sit", "--plan", "2", "--", doc)
        self.out("finished")
        copy = self.write_doc("copy.md", doc.read_text())
        self.assertEqual(self.check_json("--", copy)["status"], "new")
        self.assertEqual(self.refused("sit", "--plan", "1", "--", copy), NOT_CUT)
        self.out("cut", "--", copy, "A", "line 1", "B", "line 3", "C", "line 4")
        self.assertEqual(self.doc_json(self.key(copy))["ticked"], [])
        self.assertEqual(self.doc_json(self.key(doc))["ticked"], [0])

    def test_every_match_is_looked_at_for_the_moved_one(self):
        doc = self.cut3()
        self.out("sit", "--plan", "2", "--", doc)
        self.out("finished")
        saved = self.doc_json(self.key(doc))
        # Sorts before the real one, and its file is still there.
        still_there = self.write_doc("still.md", doc.read_text())
        store.write(store.doc_file("0" * 16),
                    {**saved, "path": str(still_there), "ticked": []})
        new = self.dir / "renamed.md"
        doc.rename(new)
        self.assertEqual(self.check_json("--", new)["ticked"], 1)
        self.assertIn(f"study-{'0' * 16}.json", self.doc_files())

    def link_in_place_of(self, doc: Path, target: Path) -> None:
        doc.unlink()
        try:
            doc.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("links cannot be made here")

    def test_a_link_to_another_file_does_not_take_the_progress(self):
        doc = self.cut3()
        key = self.key(doc)
        other = self.write_doc("other.md", "something else\n")
        self.link_in_place_of(doc, other)
        self.assertEqual(self.check_json("--", other)["status"], "new")
        self.assertEqual(self.doc_files(), [f"study-{key}.json"])

    def test_a_link_left_by_a_move_does_not_lose_the_progress(self):
        doc = self.cut3()
        new = self.write_doc("renamed.md", doc.read_text())
        self.link_in_place_of(doc, new)
        self.assertEqual(self.check_json("--", new)["status"], "moved")
        self.assertEqual(self.doc_files(), [f"study-{self.key(new)}.json"])

    def test_a_folder_turned_into_a_link_does_not_take_the_progress(self):
        folder, other = self.dir / "course", self.dir / "elsewhere"
        folder.mkdir()
        other.mkdir()
        doc = self.cut3("course/notes.md")
        key = self.key(doc)
        target = self.write_doc("elsewhere/notes.md", "something else\n")
        doc.unlink()
        folder.rmdir()
        try:
            folder.symlink_to(other, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("links cannot be made here")
        self.assertEqual(self.check_json("--", target)["status"], "new")
        self.assertEqual(self.doc_files(), [f"study-{key}.json"])

    def test_another_letter_case_of_the_same_file_keeps_the_ticks(self):
        if not self.write_doc("Probe", "x").with_name("probe").exists():
            self.skipTest("letter case matters here")
        doc = self.cut3("Notes.md")
        self.out("sit", "--plan", "2", "--", doc)
        self.out("finished")
        lower = doc.with_name("notes.md")
        self.assertEqual(self.out("sit", "--plan", "1", "--", lower)[0],
                         "Ticked: 1 of 3")
        self.assertEqual(self.check_json("--", doc)["ticked"], 1)
        self.assertEqual(len(self.doc_files()), 1)

    def test_a_recased_and_edited_file_is_changed_not_new(self):
        if not self.write_doc("Probe", "x").with_name("probe").exists():
            self.skipTest("letter case matters here")
        doc = self.cut3("Notes.md")
        self.out("sit", "--plan", "2", "--", doc)
        self.out("finished")
        doc.write_text("edited")
        lower, upper = doc.with_name("notes.md"), doc.with_name("NOTES.md")
        self.assertEqual(self.out("check", "--", lower),
                         ["This file has changed since it was cut into pieces."])
        # keep and forget find it under yet another spelling.
        self.assertEqual(self.out("keep", "--", upper), ["Kept the old pieces."])
        self.assertEqual(self.check_json("--", upper)["ticked"], 1)
        doc.write_text("edited again")
        self.assertEqual(self.out("forget", "--", lower),
                         ["Forgot the progress for notes.md."])
        self.assertEqual(self.doc_files(), [])

    def test_a_recut_of_a_renamed_file_carries_the_ticks(self):
        doc = self.cut3()
        self.out("sit", "--plan", "2", "--", doc)
        self.out("finished")
        new = self.dir / "renamed.md"
        doc.rename(new)
        self.out("cut", "--", new, "A", "line 1", "Z", "line 3")
        self.assertEqual(self.doc_json(self.key(new))["ticked"], [0])
        self.assertEqual(self.doc_files(), [f"study-{self.key(new)}.json"])

    def test_an_empty_pasted_title_is_refused(self):
        for title in ("", "  \n\x1b "):
            self.assertEqual(
                self.refused("cut", "--pasted", "--", title, "A", "1"),
                "The title is empty.")
        self.assertEqual(self.doc_files(), [])

    def test_a_data_folder_for_an_unknown_user_is_one_plain_line(self):
        doc = self.write_doc("d.md", "x")
        os.environ["BRAIN_FOG_HORN_DIR"] = "~no-such-user-fog/x"
        for args in (("check", "--", doc), ("cut", "--", doc, "A", "1"),
                     ("where",), ("forget",)):
            self.assertRegex(self.refused(*args), r"^Not saved \(.+\): x$")

    def test_pasted_text_is_kept_under_a_title_and_never_checked(self):
        self.assertEqual(
            self.out("cut", "--pasted", "--", "Chapter 2 notes", "Intro",
                     "first paragraph")[0], "Saved 1 pieces.")
        saved = self.doc_json(store.doc_key(title="chapter 2 NOTES"))
        self.assertEqual(
            (saved["kind"], saved["title"], saved["path"], saved["fingerprint"]),
            ("pasted", "Chapter 2 notes", None, None))
        self.assertEqual(
            self.check_json("--pasted", "--", "chapter 2 NOTES")["status"], "same")
        self.assertIn("Piece 1 of 1: Intro", self.out(
            "sit", "--plan", "1", "--pasted", "--", "Chapter 2 notes"))
        self.assertEqual(
            self.out("forget", "--pasted", "--", "Chapter 2 notes"),
            ["Forgot the progress for Chapter 2 notes."])
        self.assertEqual(self.doc_files(), [])

    def test_odd_words_are_data(self):
        marker = self.dir / "ran"
        words = ("-x", "--pasted", "--", f"$(touch {marker})", "it's `y`", "🙂")
        for number, heading in enumerate(words):
            doc = self.write_doc(f"odd{number}.md", "x")
            self.out("cut", "--", doc, heading, heading)
            lines = self.out("sit", "--plan", "1", "--", doc)
            self.assertIn(f"Piece 1 of 1: {outline.clean(heading, 120)}", lines)
            self.assertIn(f"Starts: {outline.clean(heading, 80)}", lines)
        self.assertFalse(marker.exists())
        self.assertEqual(
            self.out("cut", "--pasted", "--", "-t", "-h", "-s")[0],
            "Saved 1 pieces.")
        self.assertEqual(self.out("forget", "--pasted", "--", "-t"),
                         ["Forgot the progress for -t."])

    def test_cut_cleans_what_it_stores(self):
        self.out("cut", "--pasted", "--", "T\x1b[2J\nx" + "t" * 200,
                 "H‮\nz" + "h" * 200, "s\r\t" + "s" * 200)
        saved = self.doc_json(self.doc_files()[0][len("study-"):-len(".json")])
        piece = saved["pieces"][0]
        for text, limit in ((saved["title"], 120), (piece["heading"], 120),
                            (piece["start"], 80)):
            self.assertEqual(len(text), limit)
            self.assertEqual(text, outline.clean(text, limit))

    def test_cut_wants_whole_pairs(self):
        doc = self.write_doc("d.md", "x")
        for words in ((), ("A",), ("A", "1", "B"), ("A", "1") * 201):
            done = self.study("cut", "--", doc, *words)
            self.assertEqual(done.returncode, 2, len(words))
        self.assertEqual(self.doc_files(), [])
        self.assertEqual(self.out("cut", "--", doc, *("A", "1") * 200)[0],
                         "Saved 200 pieces.")

    def test_relative_path_is_resolved_from_the_current_folder(self):
        doc = self.write_doc("rel.md", "x")
        self.out("cut", "--", "rel.md", "A", "1", cwd=self.dir)
        self.assertEqual(self.doc_json(self.key(doc))["path"], str(doc.resolve()))

    def test_forget_removes_only_that_document_and_its_sitting(self):
        doc, other = self.cut3(), self.cut3("other.md")
        self.out("sit", "--plan", "1", "--", doc)
        self.assertEqual(self.out("forget", "--", other),
                         ["Forgot the progress for other.md."])
        self.assertIsNotNone(self.sitting())
        self.assertEqual(self.out("forget"), ["Forgot the progress for notes.md."])
        self.assertIsNone(self.sitting())
        self.assertEqual(self.doc_files(), [])
        self.assertEqual(self.refused("forget", "--", doc), NOT_CUT)

    def test_check_json_shape(self):
        doc = self.write_doc("j.md", "x")
        self.assertEqual(self.check_json("--", doc), {
            "status": "new", "ticked": 0, "total": 0, "recommended": 0,
            "moved_from": None})
        self.out("cut", "--", doc, "A", "1")
        self.assertEqual(self.check_json("--", doc), {
            "status": "same", "ticked": 0, "total": 1, "recommended": 1,
            "moved_from": None})

    def test_not_cut_not_found_and_not_a_file(self):
        doc = self.write_doc("d.md", "x")
        for args in (("sit", "--plan", "1"), ("keep",), ("forget",)):
            self.assertEqual(self.refused(*args, "--", doc), NOT_CUT)
        gone = self.dir.resolve() / "gone.md"
        self.assertEqual(self.refused("check", "--", gone), f"Not found: {gone}")
        self.assertEqual(self.refused("cut", "--", gone, "A", "1"),
                         f"Not found: {gone}")
        self.assertEqual(self.refused("check", "--", self.dir),
                         f"Not a regular file: {self.dir.resolve()}")
        self.assertEqual(self.doc_files(), [])

    @unittest.skipUnless(hasattr(os, "geteuid") and os.geteuid() != 0,
                         "needs a file that cannot be read")
    def test_a_file_that_cannot_be_read_is_one_plain_line(self):
        doc = self.write_doc("locked.md", "x")
        doc.chmod(0)
        self.addCleanup(doc.chmod, 0o600)
        for args in (("check",), ("cut",)):
            tail = ("A", "1") if args == ("cut",) else ()
            self.assertEqual(self.refused(*args, "--", doc, *tail),
                             f"Cannot read: {doc.resolve()}")

    def test_control_characters_in_a_path_are_not_printed(self):
        line = self.refused("check", "--", str(self.dir / "a\x1b[2J\nb"))
        self.assertNotIn("\x1b", line)
        doc = self.cut3()
        saved = self.doc_json(self.key(doc))
        saved["path"] = "/old\x1b]0;x\x07/notes.md"
        store.doc_file(self.key(doc)).unlink()
        store.write(store.doc_file("e" * 16), saved)
        self.assertEqual(self.out("check", "--", doc)[0],
                         "Found your progress from /old ]0;x /notes.md.")

    def test_a_damaged_progress_file_is_not_written_over_or_removed(self):
        doc = self.cut3()
        path = store.doc_file(self.key(doc))
        for content in ("{", '{"format": 1}'):
            path.write_text(content)
            for args in (("check",), ("sit", "--plan", "1"), ("keep",), ("forget",)):
                self.assertRegex(self.refused(*args, "--", doc),
                                 r"^Not saved \(.+\): study-[0-9a-f]{16}\.json$")
            self.refused("cut", "--", doc, "A", "1")
            self.assertEqual(path.read_text(), content)


if __name__ == "__main__":
    unittest.main()
