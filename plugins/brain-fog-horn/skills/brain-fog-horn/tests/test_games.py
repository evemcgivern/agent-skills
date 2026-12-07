"""The dot, the maze and the cards. Pure screens: time and input are passed in."""

import random
import unittest

import pane_base

import games
from term import Key, Mouse

THIN = set("─│┌┐└┘├┤┬┴┼ ")
ARROWS = {(0, -1): "up", (0, 1): "down", (-1, 0): "left", (1, 0): "right"}


def rng(seed=1):
    return random.Random(seed)


def all_games(back_to=""):
    return (games.Dot(False, 0.0, back_to), games.Maze(0.0, rng(), back_to),
            games.Cards(False, 0.0, rng(), back_to))


def where(frame, glyph="●"):
    found = [(x, y) for y, line in enumerate(frame)
             for x, char in enumerate(line) if char == glyph]
    assert len(found) == 1, found
    return found[0]


def neighbours(cell, size):
    for dx, dy in ARROWS:
        x, y = cell[0] + dx, cell[1] + dy
        if 0 <= x < size[0] and 0 <= y < size[1]:
            yield (x, y)


def path(passages, size):
    """Cells from the top-left to the bottom-right, found breadth first."""
    came = {(0, 0): None}
    queue = [(0, 0)]
    for cell in queue:
        for other in neighbours(cell, size):
            if other not in came and frozenset((cell, other)) in passages:
                came[other] = cell
                queue.append(other)
    way = [(size[0] - 1, size[1] - 1)]
    while came[way[-1]] is not None:
        way.append(came[way[-1]])
    return way[::-1]


def arrow(a, b):
    return Key(ARROWS[(b[0] - a[0], b[1] - a[1])])


def middle(cell):
    return cell[0] * 4 + 2, cell[1] * 2 + 1


def started_maze(back_to="", now=0.0):
    maze = games.Maze(0.0, rng(), back_to)
    maze.feed([Key("x")], now)
    return maze


def solve(maze, now):
    way = path(maze.passages, maze.size)
    for a, b in zip(way, way[1:]):
        maze.feed([arrow(a, b)], now)


class Shared(pane_base.NoLaunch):
    def test_exact_values(self):
        self.assertEqual(
            (games.START_IDLE_S, games.DOT_S, games.MAZE_S, games.CARD_HOLD_S,
             games.BACK_TO_S, games.STILL_STEP_S, games.FRAME_S, games.FLIP_S),
            (60, 30, 120, 60, 10, 2.0, 0.1, 0.6))
        self.assertEqual(games.MAZE_MAX, (10, 6))
        self.assertEqual(games.TOO_SMALL, "Make this window bigger.")
        self.assertEqual(len(games.CARD_LINES), 12)

    def test_start_screen_copy(self):
        dot, maze, cards = all_games()
        self.assertEqual(dot.frame(40, 12, 0.0), [
            "A dot moves for 30 seconds.", "Space pauses. Esc or q stops.",
            "Press any key to start."])
        self.assertEqual(maze.frame(40, 14, 0.0), [
            "Find the exit: arrow keys, or drag.",
            "It ends at the exit or after 2 minutes.",
            "Esc or q stops. Press any key to start."])
        self.assertEqual(cards.frame(40, 12, 0.0)[:2], [
            "Pick a card: 1, 2 or 3, or click one.", "Esc or q stops."])

    def test_untouched_start_screen_closes_after_60_seconds(self):
        for game in all_games():
            self.assertFalse(game.done(59.9))
            self.assertTrue(game.done(60.0))

    def test_untouched_start_screen_closes_without_back_to(self):
        for game in all_games("write the test"):
            self.assertTrue(game.done(60.0))

    def test_nothing_moves_before_the_first_key(self):
        for game in all_games():
            self.assertEqual(game.frame(41, 14, 1.0), game.frame(41, 14, 50.0))

    def test_esc_and_q_end_every_game_at_once(self):
        for name in ("esc", "q"):
            for game in all_games("write the test"):
                game.feed([Key(name)], 1.0)
                self.assertTrue(game.done(1.0))
        for name in ("esc", "q"):
            dot = games.Dot(False, 0.0, "write the test")
            maze = games.Maze(0.0, rng(), "write the test")
            cards = games.Cards(False, 0.0, rng(), "write the test")
            for game, key in ((dot, "x"), (maze, "x"), (cards, "1")):
                game.feed([Key(key)], 0.0)
                game.feed([Key(name)], 1.0)
                self.assertTrue(game.done(1.0))

    def test_no_style_codes_or_bell_in_any_frame(self):
        dot, maze, cards = all_games()
        for game, key in ((dot, "x"), (maze, "x"), (cards, "2")):
            frames = [game.frame(60, 20, 0.0)]
            game.feed([Key(key)], 0.0)
            frames += [game.frame(60, 20, at) for at in (0.1, 0.3, 1.0)]
            for frame in frames:
                for line in frame:
                    self.assertTrue(line.isprintable() or not line, repr(line))

    def test_start_screen_too_small_to_read_says_so(self):
        for game in all_games():
            self.assertEqual(game.frame(20, 12, 1.0), [games.TOO_SMALL])
            self.assertTrue(game.done(60.0))


class BackTo(pane_base.NoLaunch):
    def test_back_to_screen_is_still_and_ends(self):
        dot = games.Dot(False, 0.0, "write the test")
        dot.feed([Key("x")], 0.0)
        self.assertFalse(dot.done(30.0))
        first = dot.frame(40, 12, 30.0)
        self.assertEqual(first, ["Back to: write the test"])
        self.assertEqual(dot.frame(40, 12, 35.0), first)
        self.assertFalse(dot.done(39.9))
        self.assertTrue(dot.done(40.0))

    def test_any_key_closes_the_back_to_screen(self):
        dot = games.Dot(False, 0.0, "write the test")
        dot.feed([Key("x")], 0.0)
        dot.frame(40, 12, 30.0)
        dot.feed([Mouse("press", 1, 1)], 31.0)
        self.assertFalse(dot.done(31.0))
        dot.feed([Key("a")], 32.0)
        self.assertTrue(dot.done(32.0))

    def test_empty_back_to_skips_the_screen(self):
        for back_to in ("", " \n‮ "):
            dot = games.Dot(False, 0.0, back_to)
            dot.feed([Key("x")], 0.0)
            self.assertTrue(dot.done(30.0))

    def test_back_to_is_cleaned_and_cut_to_the_width(self):
        dot = games.Dot(False, 0.0, "-a\x1b[31m‮b c\n\a$(d)")
        dot.feed([Key("x")], 0.0)
        self.assertEqual(dot.frame(80, 12, 30.0), ["Back to: -ab c $(d)"])
        self.assertEqual(dot.frame(12, 12, 30.0), ["Back to: -ab"])

    def test_keys_that_arrive_with_the_ending_do_not_dismiss_it(self):
        maze = started_maze("write the test")
        way = path(maze.passages, maze.size)
        keys = [arrow(a, b) for a, b in zip(way, way[1:])]
        maze.feed(keys + [Key("up"), Key("up")], 1.0)
        self.assertFalse(maze.done(1.0))
        self.assertEqual(maze.frame(60, 20, 1.0), ["Back to: write the test"])


class Dot(pane_base.NoLaunch):
    def dot(self, still=False):
        dot = games.Dot(still, 0.0)
        dot.feed([Key("x")], 0.0)
        return dot

    def test_dot_ends_30_seconds_after_the_first_key(self):
        dot = games.Dot(False, 0.0)
        dot.feed([Key("x")], 5.0)
        self.assertFalse(dot.done(34.9))
        self.assertTrue(dot.done(35.0))

    def test_pause_does_not_extend_30_seconds(self):
        dot = self.dot()
        dot.feed([Key("space")], 1.0)
        self.assertTrue(dot.done(30.0))

    def test_pause_freezes_the_dot_and_resume_goes_on_from_there(self):
        dot = self.dot()
        dot.feed([Key("space")], 3.0)
        held = dot.frame(40, 12, 3.0)
        self.assertEqual(dot.frame(40, 12, 9.0), held)
        dot.feed([Key("space")], 10.0)
        self.assertEqual(dot.frame(40, 12, 10.0), held)
        self.assertNotEqual(dot.frame(40, 12, 12.0), held)

    def test_dot_moves_at_most_one_cell_per_frame(self):
        for cols, rows in ((40, 12), (300, 90), (5, 3)):
            dot = self.dot()
            seen = [where(dot.frame(cols, rows, n * games.FRAME_S))
                    for n in range(299)]
            for a, b in zip(seen, seen[1:]):
                self.assertLessEqual(abs(a[0] - b[0]), 1)
                self.assertLessEqual(abs(a[1] - b[1]), 1)
            self.assertGreater(len(set(seen)), 2)
            self.assertTrue(all(x < cols and y < rows for x, y in seen))

    def test_still_dot_jumps_only_every_2_seconds(self):
        dot = self.dot(still=True)
        windows = [{where(dot.frame(40, 12, 2 * n + part / 10))
                    for part in range(20)} for n in range(4)]
        self.assertTrue(all(len(window) == 1 for window in windows))
        for a, b in zip(windows, windows[1:]):
            self.assertNotEqual(a, b)

    def test_one_plain_dot_only(self):
        dot = self.dot()
        for at in (0.0, 1.3, 7.7, 29.9):
            self.assertEqual("".join(dot.frame(40, 12, at)).replace(" ", ""), "●")

    def test_tiny_pane_says_so(self):
        self.assertEqual(self.dot().frame(4, 2, 1.0), [games.TOO_SMALL])


class Maze(pane_base.NoLaunch):
    def test_maze_is_perfect_and_solvable(self):
        for seed in range(50):
            passages = games.make_maze(10, 6, random.Random(seed))
            self.assertEqual(len(passages), 10 * 6 - 1)  # a spanning tree
            for passage in passages:
                (ax, ay), (bx, by) = passage
                self.assertEqual(abs(ax - bx) + abs(ay - by), 1)
            self.assertEqual(path(passages, (10, 6))[-1], (9, 5))

    def test_maze_ends_at_the_exit_or_after_2_minutes(self):
        maze = started_maze(now=5.0)
        self.assertFalse(maze.done(124.9))
        self.assertTrue(maze.done(125.0))
        maze = started_maze()
        solve(maze, 1.0)
        self.assertTrue(maze.done(1.0))

    def test_the_first_arrow_only_starts(self):
        maze = games.Maze(0.0, rng())
        maze.feed([Key("right")], 0.0)
        self.assertEqual(maze.at, (0, 0))

    def test_arrows_do_not_pass_walls(self):
        for step, name in ARROWS.items():
            maze = started_maze()
            maze.feed([Key(name)], 1.0)
            open_way = frozenset(((0, 0), step)) in maze.passages
            self.assertEqual(maze.at, step if open_way else (0, 0))

    def test_drag_moves_one_open_neighbour_at_a_time(self):
        maze = started_maze()
        way = path(maze.passages, maze.size)
        maze.feed([Mouse("drag", *middle(way[2]))], 1.0)  # 2 cells away
        self.assertEqual(maze.at, (0, 0))
        walled = [cell for cell in neighbours((0, 0), maze.size)
                  if frozenset(((0, 0), cell)) not in maze.passages]
        for cell in walled:
            maze.feed([Mouse("drag", *middle(cell))], 1.0)
        maze.feed([Mouse("press", *middle(way[1])),
                   Mouse("drag", 4, 1)], 1.0)  # a click, then a wall line
        self.assertEqual(maze.at, (0, 0))
        maze.feed([Mouse("drag", *middle(way[1]))], 1.0)
        self.assertEqual(maze.at, way[1])
        maze.feed([Mouse("drag", *middle(way[2]))], 1.0)
        self.assertEqual(maze.at, way[2])

    def test_maze_uses_only_thin_line_characters(self):
        for seed in range(20):
            maze = games.Maze(0.0, random.Random(seed))
            maze.feed([Key("x")], 0.0)
            frame = maze.frame(80, 30, 1.0)
            self.assertEqual((len(frame), len(frame[0])), (13, 41))
            self.assertEqual(where(frame), middle((0, 0)))
            self.assertLessEqual(set("".join(frame)) - {"●"}, THIN)
            self.assertEqual(frame[11][40], " ")  # the way out
            self.assertEqual(frame[1][0], "│")

    def test_walls_drawn_match_the_passages(self):
        maze = started_maze()
        frame = maze.frame(80, 30, 1.0)
        for y in range(6):
            for x in range(10):
                if x < 9:
                    open_way = frozenset(((x, y), (x + 1, y))) in maze.passages
                    self.assertEqual(frame[2 * y + 1][4 * x + 4] == " ", open_way)
                if y < 5:
                    open_way = frozenset(((x, y), (x, y + 1))) in maze.passages
                    self.assertEqual(frame[2 * y + 2][4 * x + 2] == " ", open_way)

    def test_maze_shrinks_to_fit_the_pane(self):
        maze = started_maze()
        frame = maze.frame(21, 7, 1.0)
        self.assertEqual(maze.size, (5, 3))
        self.assertEqual((len(frame), len(frame[0])), (7, 21))
        maze = started_maze()
        maze.frame(13, 5, 1.0)
        self.assertEqual(maze.size, (3, 2))

    def test_a_moved_maze_is_not_rebuilt_when_the_pane_grows(self):
        maze = started_maze()
        maze.frame(21, 7, 1.0)
        way = path(maze.passages, maze.size)
        maze.feed([arrow(way[0], way[1])], 1.0)
        passages = maze.passages
        maze.frame(80, 30, 1.0)
        self.assertEqual((maze.at, maze.passages), (way[1], passages))

    def test_too_small_still_ends_by_itself(self):
        maze = games.Maze(0.0, rng())
        maze.feed([Key("x")], 0.0)
        self.assertIn(games.TOO_SMALL, maze.frame(10, 3, 1.0))
        way = path(maze.passages, maze.size)
        maze.feed([arrow(way[0], way[1])], 1.0)  # not seen, so not moved
        self.assertEqual(maze.at, (0, 0))
        self.assertTrue(maze.done(120.0))


class Cards(pane_base.NoLaunch):
    def cards(self, still=False, back_to=""):
        return games.Cards(still, 0.0, rng(), back_to)

    def shown(self, game, now):
        text = "\n".join(game.frame(44, 12, now))
        return [line for line in games.CARD_LINES if line in text]

    def test_three_plain_face_down_cards(self):
        frame = self.cards().frame(44, 12, 0.0)
        self.assertEqual(frame[3:8], [
            "┌───────┐  ┌───────┐  ┌───────┐",
            "│       │  │       │  │       │",
            "│   ?   │  │   ?   │  │   ?   │",
            "│       │  │       │  │       │",
            "└───────┘  └───────┘  └───────┘"])

    def test_keys_and_clicks_pick_a_card(self):
        for number, name in enumerate("123"):
            game = self.cards(still=True)
            game.feed([Key(name)], 1.0)
            self.assertEqual(game.frame(44, 12, 1.0)[5].count("?"), 2)
            self.assertEqual(game.picked, number)
        for x, y, number in ((0, 3, 0), (15, 5, 1), (30, 7, 2)):
            game = self.cards(still=True)
            game.feed([Mouse("press", x, y)], 1.0)
            self.assertEqual(game.picked, number)

    def test_other_input_picks_nothing(self):
        game = self.cards()
        game.feed([Key("x"), Key("4"), Mouse("press", 9, 5), Mouse("press", 4, 8),
                   Mouse("press", 33, 5), Mouse("drag", 2, 5)], 1.0)
        self.assertIsNone(game.picked)
        self.assertEqual(self.shown(game, 2.0), [])

    def test_flip_narrows_the_card_then_shows_the_line(self):
        game = self.cards()
        game.feed([Key("2")], 0.0)
        widths = []
        for step in range(5):
            at = (step + 0.5) * games.FLIP_S / 5
            row = game.frame(44, 12, at)[5]
            widths.append(len(row[11:20].strip()))
            self.assertEqual(self.shown(game, at), [])
            self.assertEqual(row[:9], "│   ?   │")
        self.assertEqual(widths, [9, 5, 1, 5, 9])
        self.assertEqual(len(self.shown(game, 0.6)), 1)

    def test_a_key_during_the_flip_does_not_skip_the_line(self):
        game = self.cards()
        game.feed([Key("1")], 0.0)
        game.feed([Key("1")], 0.1)
        self.assertFalse(game.done(0.1))
        self.assertEqual(len(self.shown(game, 1.0)), 1)

    def test_flipped_card_stays_until_a_key(self):
        game = self.cards()
        game.feed([Key("1")], 0.0)
        line = self.shown(game, 1.0)
        self.assertEqual(self.shown(game, 59.0 + games.FLIP_S), line)
        self.assertFalse(game.done(59.0 + games.FLIP_S))
        game.feed([Key("x")], 59.7)
        self.assertTrue(game.done(59.7))

    def test_a_key_after_the_line_leads_to_back_to(self):
        game = self.cards(still=True, back_to="write the test")
        game.feed([Key("1")], 0.0)
        game.feed([Key("x")], 2.0)
        self.assertEqual(game.frame(44, 12, 2.0), ["Back to: write the test"])
        self.assertTrue(game.done(12.0))

    def test_flipped_card_closes_after_60_seconds_without_a_key(self):
        game = self.cards(still=True)
        game.feed([Key("1")], 1.0)
        self.assertFalse(game.done(60.9))
        self.assertTrue(game.done(61.0))

    def test_cards_close_60_seconds_after_start_without_a_pick(self):
        game = self.cards()
        game.feed([Key("x")], 50.0)
        self.assertFalse(game.done(59.9))
        self.assertTrue(game.done(60.0))

    def test_still_cards_flip_without_animation(self):
        game = self.cards(still=True)
        game.feed([Key("3")], 1.0)
        self.assertEqual(len(self.shown(game, 1.0)), 1)

    def test_card_lines_are_short_unattributed_and_claim_nothing(self):
        for line in games.CARD_LINES:
            self.assertLessEqual(len(line), 44)
            self.assertNotRegex(line, r'["“”—]| - ')
            self.assertNotRegex(
                line.lower(),
                r"wake|alert|sleep|tired|adhd|treat|cure|brain|medical|energy|focus")

    def test_small_pane_ignores_clicks_and_says_so(self):
        game = self.cards()
        self.assertEqual(game.frame(30, 12, 0.0), [games.TOO_SMALL])
        game.feed([Mouse("press", 2, 5)], 1.0)
        self.assertIsNone(game.picked)
        self.assertEqual(game.frame(44, 8, 1.0), [games.TOO_SMALL])


if __name__ == "__main__":
    unittest.main()
