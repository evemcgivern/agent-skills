"""Unit tests for scripts/build_phrases.py (the phrase search page builder)."""
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("build_phrases", REPO / "scripts" / "build_phrases.py")
bp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bp)

HEAD = "## What you can say\n\nIntro.\n\n| **Area** | **Command** | **What it does** | **Technique** |\n|---|---|---|---|\n"


def table(rows, count=None):
    body = "".join(rows)
    return HEAD + body + "\nAfter text.\n\n## Next\n"


def fake_rows(n):
    return [f"| Area{i} | `cmd {i}` | does {i} | tech {i} |\n" for i in range(n)]


class ParseTableTest(unittest.TestCase):
    def setUp(self):
        self.min = bp.MIN_ROWS

    def test_backticks_and_escaped_pipe(self):
        rows = fake_rows(30) + ["| Save | `a \\| b` | Shows `X` now | No research behind it |\n"]
        parsed = bp.parse_table(table(rows))
        self.assertEqual(len(parsed), 31)
        self.assertEqual(parsed[0]["cmd"], "cmd 0")
        self.assertEqual(parsed[-1], {"area": "Save", "cmd": "a | b", "what": "Shows X now", "tech": "No research behind it"})

    def test_wrong_cell_count_raises(self):
        rows = fake_rows(30) + ["| only | three | cells |\n"]
        with self.assertRaisesRegex(bp.PhraseError, "has 3 cells"):
            bp.parse_table(table(rows))

    def test_too_few_rows_raises(self):
        with self.assertRaisesRegex(bp.PhraseError, "Found 5 rows"):
            bp.parse_table(table(fake_rows(5)))

    def test_missing_heading_raises(self):
        with self.assertRaisesRegex(bp.PhraseError, "No .* heading"):
            bp.parse_table("# Title\n\n| a | b | c | d |\n")

    def test_missing_table_raises(self):
        with self.assertRaisesRegex(bp.PhraseError, "No table"):
            bp.parse_table("## What you can say\n\nJust prose.\n")


class EmbedJsonTest(unittest.TestCase):
    def test_script_close_cannot_appear(self):
        text = bp.embed_json([{"area": "a", "cmd": "</script><b>&", "what": "w", "tech": "t"}])
        self.assertNotIn("<", text)
        self.assertNotIn(">", text)
        self.assertNotIn("&", text)
        self.assertEqual(json.loads(text)["items"][0]["cmd"], "</script><b>&")


class RealReadmeTest(unittest.TestCase):
    def test_page_has_every_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, "-I", str(REPO / "scripts" / "build_phrases.py"), tmp],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            html = (Path(tmp) / "phrases.html").read_text(encoding="utf-8")
        data = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S).group(1)
        items = json.loads(data)["items"]
        readme_rows = bp.parse_table(bp.README.read_text(encoding="utf-8"))
        self.assertEqual(len(items), len(readme_rows))
        self.assertEqual(items, readme_rows)
        for row in readme_rows:
            self.assertTrue(row["cmd"])
            self.assertIn(row["cmd"], [i["cmd"] for i in items])


if __name__ == "__main__":
    unittest.main()
