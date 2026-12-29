#!/usr/bin/env python3
"""Write each skill's VERSION and the skill count into the READMEs.

--check writes nothing and fails when a README is out of date.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIST_LINE = re.compile(r"(- \[`[\w-]+`\]\((plugins/[\w-]+/skills/[\w-]+)/README\.md\) v)\d+\.\d+\.\d+")
BADGE = re.compile(r"(img\.shields\.io/badge/version-)\d+\.\d+\.\d+")


def version(folder):
    return (folder / "VERSION").read_text(encoding="utf-8").strip()


def wanted():
    skills = sorted(p.parent for p in ROOT.glob("plugins/*/skills/*/VERSION"))
    for d in skills:
        path = d / "README.md"
        if path.is_file():
            yield path, BADGE.sub(lambda m: m[1] + version(d), path.read_text(encoding="utf-8"))
    path = ROOT / "README.md"
    text = path.read_text(encoding="utf-8")
    text = LIST_LINE.sub(lambda m: m[1] + version(ROOT / m[2]), text)
    text = re.sub(r"skills-\d+-blue", f"skills-{len(skills)}-blue", text)
    text = re.sub(r"All \d+ skills", f"All {len(skills)} skills", text)
    yield path, text


def main():
    check = "--check" in sys.argv[1:]
    stale = [(p, t) for p, t in wanted() if p.read_text(encoding="utf-8") != t]
    for path, text in stale:
        if check:
            print(f"out of date: {path.relative_to(ROOT)}", file=sys.stderr)
        else:
            path.write_text(text, encoding="utf-8")
    print(f"{len(stale)} README(s) {'out of date' if check else 'updated'}")
    return 1 if check and stale else 0


if __name__ == "__main__":
    sys.exit(main())
