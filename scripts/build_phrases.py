#!/usr/bin/env python3
"""Build the brain-fog-horn "what you can say" search page from the README.

Usage: python3 -I scripts/build_phrases.py [output-folder]

Reads the table under "## What you can say" in the brain-fog-horn README,
fills scripts/phrases_template.html and writes phrases.html. The default
output folder is site/brain-fog-horn. Standard library only.
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
README = REPO / "plugins" / "brain-fog-horn" / "skills" / "brain-fog-horn" / "README.md"
TEMPLATE = REPO / "scripts" / "phrases_template.html"
DEFAULT_OUT = REPO / "site" / "brain-fog-horn"
HEADING = "## What you can say"
PLACEHOLDER = "__PHRASES_JSON__"
KEYS = ("area", "cmd", "what", "tech")
MIN_ROWS = 30


class PhraseError(Exception):
    pass


def split_row(line):
    """Split one pipe-table line into cells. Honors escaped pipes and backtick spans."""
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|") and not text.endswith("\\|"):
        text = text[:-1]
    cells, cur, i = [], [], 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text) and text[i + 1] == "|":
            cur.append("|")
            i += 2
            continue
        if ch == "|":
            cells.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
        i += 1
    cells.append("".join(cur))
    return [c.strip() for c in cells]


def clean(cell):
    """Remove backticks and bold markers; keep every word."""
    return cell.replace("`", "").replace("**", "")


def parse_table(markdown):
    lines = markdown.splitlines()
    try:
        start = next(i for i, l in enumerate(lines) if l.strip() == HEADING)
    except StopIteration:
        raise PhraseError(f'No "{HEADING}" heading found in the README.')
    table = []
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        if line.lstrip().startswith("|"):
            table.append(line)
        elif table:
            break
    if len(table) < 3:
        raise PhraseError(f'No table found under "{HEADING}" in the README.')
    header = split_row(table[0])
    if len(header) != len(KEYS):
        raise PhraseError(f"The table header has {len(header)} cells, expected {len(KEYS)}.")
    rows = []
    for n, line in enumerate(table[2:], start=1):
        cells = split_row(line)
        if len(cells) != len(KEYS):
            raise PhraseError(f"Table row {n} has {len(cells)} cells, expected {len(KEYS)}: {line[:80]}")
        rows.append(dict(zip(KEYS, (clean(c) for c in cells))))
    if len(rows) < MIN_ROWS:
        raise PhraseError(f"Found {len(rows)} rows, expected at least {MIN_ROWS}.")
    return rows


def embed_json(rows):
    """JSON safe inside a script tag: < > & become unicode escapes."""
    text = json.dumps({"items": rows}, ensure_ascii=False)
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def build(readme=README, template=TEMPLATE, out_dir=DEFAULT_OUT):
    rows = parse_table(Path(readme).read_text(encoding="utf-8"))
    html = Path(template).read_text(encoding="utf-8")
    if html.count(PLACEHOLDER) != 1:
        raise PhraseError(f"The template must contain {PLACEHOLDER} exactly once.")
    html = html.replace(PLACEHOLDER, embed_json(rows))
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    target = out / "phrases.html"
    target.write_text(html, encoding="utf-8")
    return target, len(rows)


def main(argv):
    out_dir = Path(argv[1]) if len(argv) > 1 else DEFAULT_OUT
    try:
        target, count = build(out_dir=out_dir)
    except (PhraseError, OSError) as err:
        print(f"build_phrases: {err}", file=sys.stderr)
        return 1
    print(f"Wrote {target} ({count} phrases)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
