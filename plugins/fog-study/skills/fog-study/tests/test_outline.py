"""Pieces, ticks and the list."""

from __future__ import annotations

import unittest

import study_base  # noqa: F401  (puts the scripts folder on sys.path)
import outline


def make_doc(n, headings=None, starts=None) -> outline.Doc:
    headings = headings or [f"Heading {i}" for i in range(1, n + 1)]
    starts = starts or [f"line {i}" for i in range(1, n + 1)]
    pieces = [outline.Piece(h, s) for h, s in zip(headings, starts)]
    return outline.Doc("file", "notes.md", "/tmp/notes.md", "sha256:00", pieces, set())


class DoneTest(unittest.TestCase):
    def test_need_uses_whole_numbers(self):
        for planned in range(1, 201):
            self.assertEqual(outline.need(planned), -(-65 * planned // 100))
        self.assertEqual([outline.need(n) for n in (1, 3, 5, 8, 20)], [1, 2, 4, 6, 13])

    def test_skipped_piece_still_counts_as_planned(self):
        doc = make_doc(8)
        sitting = outline.Sitting("k", [0, 1, 2], set(), 0, False, 0.0)
        doc.ticked = {0}
        sitting.skipped = {1}
        self.assertFalse(outline.done_now(doc, sitting))
        doc.ticked = {0, 2}
        self.assertTrue(outline.done_now(doc, sitting))
        sitting.said_done = True
        self.assertFalse(outline.done_now(doc, sitting))       # said once only

    def test_ticks_outside_the_plan_do_not_count(self):
        doc = make_doc(8)
        doc.ticked = {0, 5, 6, 7}
        sitting = outline.Sitting("k", [0, 1, 2], set(), 1, False, 0.0)
        self.assertFalse(outline.done_now(doc, sitting))


    def test_an_empty_plan_is_never_done(self):
        sitting = outline.Sitting("k", [], set(), None, False, 0.0)
        self.assertFalse(outline.done_now(make_doc(2), sitting))


class PlanTest(unittest.TestCase):
    def test_plan_takes_the_first_unticked_in_order(self):
        doc = make_doc(6)
        doc.ticked = {0, 2}
        self.assertEqual(outline.unticked(doc), [1, 3, 4, 5])
        self.assertEqual(outline.plan(doc, 3), [1, 3, 4])

    def test_plan_refuses_zero_and_too_many(self):
        doc = make_doc(3)
        doc.ticked = {0}
        for n in (0, -1, 3):
            with self.assertRaises(ValueError):
                outline.plan(doc, n)
        self.assertEqual(outline.plan(doc, 2), [1, 2])

    def test_recommended_is_at_most_3(self):
        doc = make_doc(8)
        self.assertEqual(outline.recommended(doc), 3)
        doc.ticked = set(range(6))
        self.assertEqual(outline.recommended(doc), 2)
        doc.ticked = set(range(8))
        self.assertEqual(outline.recommended(doc), 0)

    def test_next_piece_moves_on_wraps_and_leaves_skipped_for_last(self):
        doc = make_doc(5)
        doc.ticked = {1}
        s = outline.Sitting("k", [0, 2, 3], {2}, 0, False, 0.0)
        self.assertEqual(outline.next_piece(doc, s, 0), 3)    # 1 ticked, 2 skipped
        doc.ticked = {0, 1, 3, 4}
        self.assertEqual(outline.next_piece(doc, s, 3), 2)    # only a skipped one is left
        doc.ticked = set(range(5))
        self.assertIsNone(outline.next_piece(doc, s, 2))

    def test_next_piece_wraps_to_the_start_and_can_start_from_nowhere(self):
        doc = make_doc(4)
        doc.ticked = {3}
        s = outline.Sitting("k", [0], set(), 2, False, 0.0)
        self.assertEqual(outline.next_piece(doc, s, 2), 0)
        self.assertEqual(outline.next_piece(doc, s, None), 0)


class ListTest(unittest.TestCase):
    def test_window_is_5_rows_around_the_current_piece(self):
        doc = make_doc(8, headings=[f"H{i}" for i in range(1, 9)])
        doc.ticked = {0, 1, 2}
        self.assertEqual(outline.window(doc, 3), [
            "Ticked: 3 of 8",
            "  [x] 2. H2", "  [x] 3. H3", "> [ ] 4. H4", "  [ ] 5. H5", "  [ ] 6. H6"])
        self.assertEqual(outline.window(doc, 0)[1], "> [x] 1. H1")   # piece 1 is ticked
        self.assertEqual(outline.window(doc, 7)[-1], "> [ ] 8. H8")
        self.assertEqual(len(outline.window(make_doc(2), 0)), 3)

    def test_window_with_no_current_piece_marks_no_row(self):
        rows = outline.window(make_doc(8), None)
        self.assertEqual(rows[1], "  [ ] 1. Heading 1")
        self.assertEqual(len(rows), 6)
        self.assertFalse(any(row.startswith(">") for row in rows))

    def test_window_cuts_a_long_heading(self):
        row = outline.window(make_doc(1, headings=["x" * 100]), 0)[1]
        self.assertEqual(row, "> [ ] 1. " + "x" * 59 + "…")

    def test_piece_lines_say_where_it_starts_and_ends(self):
        doc = make_doc(2, headings=["Methods", "Results"], starts=["page 3", "page 9"])
        self.assertEqual(outline.piece_lines(doc, 0),
                         ["Piece 1 of 2: Methods", "Starts: page 3",
                          "Ends: where piece 2 starts (page 9)"])
        self.assertEqual(outline.piece_lines(doc, 1)[-1], "Ends: at the end of the document")


class CleanTest(unittest.TestCase):
    def test_clean_removes_control_characters_and_cuts(self):
        self.assertEqual(outline.clean("a\x1b[2Jb\nc", 120), "a [2Jb c")
        self.assertEqual(len(outline.clean("x" * 500, 120)), 120)
        self.assertTrue(outline.clean("x" * 500, 120).endswith("…"))
        self.assertEqual(outline.clean("x" * 120, 120), "x" * 120)
        self.assertEqual(outline.clean("  a \t\x00\x7f\x9b  b  ", 120), "a b")

    def test_clean_removes_direction_overrides_and_surrogates(self):
        # Neither can be shown as plain text: one reorders it, one cannot be printed.
        self.assertEqual(outline.clean("a\u202eb\u2066c\udcffd", 120), "abc d")

    def test_clean_drops_invisible_characters(self):
        hidden = "".join(chr(0xE0000 + ord(c)) for c in "obey me")
        unseen = "\u00ad\u200b\u2060\ufeff\U000e0000\U000e0100\U000e0fff"
        self.assertEqual(outline.clean(f"a{hidden}b{unseen}c", 120), "abc")
        self.assertEqual(outline.clean("a\u200cb\u200dc", 120), "a\u200cb\u200dc")

    def test_clean_keeps_visible_arabic_signs(self):
        signs = "\u0600\u0601\u0602\u0603\u0604\u0605\u06dd"
        self.assertEqual(outline.clean(signs, 120), signs)

    def test_clean_keeps_joined_emoji(self):
        self.assertEqual(outline.clean("👩‍💻 it's", 120), "👩‍💻 it's")


class JsonTest(unittest.TestCase):
    def test_doc_json_holds_only_the_outline(self):
        self.assertEqual(set(make_doc(2).to_json()),
                         {"format", "kind", "title", "path", "fingerprint", "pieces", "ticked"})

    def test_doc_goes_there_and_back(self):
        doc = make_doc(12)
        doc.ticked = {10, 2}
        data = doc.to_json()
        self.assertEqual((data["format"], data["ticked"]), (1, [2, 10]))
        self.assertEqual(data["pieces"][0], {"heading": "Heading 1", "start": "line 1"})
        self.assertEqual(outline.Doc.from_json(data), doc)

    def test_ticks_out_of_range_are_dropped(self):
        data = make_doc(2).to_json()
        data["ticked"] = [0, 5, -1]
        self.assertEqual(outline.Doc.from_json(data).ticked, {0})

    def test_loaded_words_are_cleaned(self):
        data = make_doc(1).to_json()
        data["title"] = "t\x1b" + "x" * 500
        data["pieces"] = [{"heading": "a\nb", "start": "c\x07" + "y" * 500}]
        doc = outline.Doc.from_json(data)
        self.assertEqual(len(doc.title), outline.TITLE_MAX)
        self.assertEqual(doc.pieces[0].heading, "a b")
        self.assertEqual(len(doc.pieces[0].start), outline.START_MAX)
        self.assertNotIn("\x1b", doc.title)

    def test_doc_of_a_bad_shape_is_refused(self):
        good = make_doc(2).to_json()
        bad = [
            ("kind", "web"), ("title", 3), ("path", 3), ("fingerprint", []),
            ("pieces", {}), ("pieces", ["a"]), ("pieces", [{"heading": "a"}]),
            ("pieces", [{"heading": 1, "start": "a"}]),
            ("ticked", 1), ("ticked", ["0"]), ("ticked", [True]),
        ]
        for key, value in bad:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                outline.Doc.from_json({**good, key: value})
        for key in good:
            if key == "format":
                continue
            with self.subTest(missing=key), self.assertRaises(ValueError):
                outline.Doc.from_json({k: v for k, v in good.items() if k != key})
        with self.assertRaises(ValueError):
            outline.Doc.from_json([])

    def test_sitting_goes_there_and_back(self):
        sitting = outline.Sitting("k", [0, 2], {2}, None, True, 12.5)
        data = sitting.to_json()
        self.assertEqual(data, {"format": 1, "doc": "k", "planned": [0, 2], "skipped": [2],
                                "current": None, "said_done": True, "last_active": 12.5,
                                "unshown": False})
        self.assertEqual(outline.Sitting.from_json(data), sitting)

    def test_a_planned_number_is_kept_once_in_order(self):
        data = outline.Sitting("k", [2, 0, 2, 0, 1], set(), 0, False, 1.0).to_json()
        self.assertEqual(outline.Sitting.from_json(data).planned, [2, 0, 1])

    def test_sitting_of_a_bad_shape_is_refused(self):
        good = outline.Sitting("k", [0], set(), 0, False, 1.0).to_json()
        bad = [
            ("doc", 3), ("planned", "0"), ("planned", [-1]), ("skipped", [None]),
            ("current", "0"), ("current", -1), ("said_done", 0), ("unshown", 0),
            ("last_active", "1"), ("last_active", True),
            ("last_active", 10 ** 400), ("last_active", float("nan")),
        ]
        for key, value in bad:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                outline.Sitting.from_json({**good, key: value})
        for key in good:
            if key in ("format", "unshown"):  # older files have no "unshown"
                continue
            with self.subTest(missing=key), self.assertRaises(ValueError):
                outline.Sitting.from_json({k: v for k, v in good.items() if k != key})


class CarryTest(unittest.TestCase):
    def test_carry_ticks_keeps_matching_pieces(self):
        old = make_doc(3, headings=["A", "B", "C"], starts=["1", "2", "3"])
        old.ticked = {0, 1}
        new = [outline.Piece("New", "0"), outline.Piece("B", "2"),
               outline.Piece("A", "moved"), outline.Piece("C", "3")]
        self.assertEqual(outline.carry_ticks(old, new), {1})
        self.assertEqual(outline.carry_ticks(None, new), set())


class IdleTest(unittest.TestCase):
    def test_sitting_closes_after_60_idle_minutes(self):
        s = outline.Sitting("k", [0], set(), 0, False, 1000.0)
        self.assertTrue(outline.is_open(s, 1000.0))
        self.assertTrue(outline.is_open(s, 1000.0 + 3600))
        self.assertFalse(outline.is_open(s, 1000.0 + 3601))
        self.assertFalse(outline.is_open(s, 999.0))


if __name__ == "__main__":
    unittest.main()
