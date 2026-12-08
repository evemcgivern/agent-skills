#!/usr/bin/env python3
"""Build site/index.html: a front page that lists every skill in the repo.

Run from anywhere:  python3 -I scripts/build_site.py [output-folder]
The default output folder is site/ in the repo. Standard library only.
"""
import html
import json
import re
import sys
from pathlib import Path

REPO_URL = "https://github.com/evemcgivern/agent-skills"
MAX_DESCRIPTION = 160
SITE_URL = "https://evemcgivern.github.io/agent-skills/"
TITLE = "Agent Skills for Claude Code, Codex and other agents"
IMAGE_URL = SITE_URL + "og-image.png"
IMAGE_ALT = ("Agent Skills: brain-fog-horn. A memory aid for people who lose their place "
             "while AI sessions run. Command line only. Not medical advice.")
ROOT = Path(__file__).resolve().parent.parent

STYLE = """    body { font-family: system-ui, sans-serif; max-width: 64rem; margin: 2rem auto; padding: 0 1rem; color: #2d3142; background: #f5f5f5; line-height: 1.5; }
    h1, h2 { line-height: 1.2; }
    ul { padding-left: 1.25rem; }
    li { margin: 0.5rem 0; }
    a { color: #2d3142; }"""


def _unquote(value):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] == '"':
        return re.sub(r'\\(["\\])', r"\1", value[1:-1])
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return value[1:-1].replace("''", "'")
    return value


def parse_frontmatter(text):
    """Return the top-level keys of a simple YAML frontmatter block as a dict."""
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        return {}
    block = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        block.append(line)
    else:
        return {}
    data = {}
    i = 0
    while i < len(block):
        match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", block[i])
        i += 1
        if not match:
            continue
        key, value = match.group(1), match.group(2).strip()
        if value[:1] in (">", "|"):
            folded = value[0] == ">"
            parts = []
            while i < len(block) and (not block[i].strip() or block[i][:1] in " \t"):
                parts.append(block[i].strip())
                i += 1
            value = (" " if folded else "\n").join(p for p in parts if p).strip()
        elif value == "":
            while i < len(block) and (not block[i].strip() or block[i][:1] in " \t"):
                i += 1
        else:
            value = _unquote(value)
        data[key] = value
    return data


def shorten(description, limit=MAX_DESCRIPTION):
    """Cut at the end of the first sentence or at limit characters, whichever is shorter."""
    text = " ".join(description.split())
    match = re.search(r"[.!?](?=\s|$)", text)
    if match:
        text = text[: match.end()]
    if len(text) > limit:
        text = text[:limit].rstrip()
        text = text.rsplit(" ", 1)[0] if " " in text else text
        text = text.rstrip(",;:") + "…"
    return text


def is_shortcut(folder):
    """A short name that only hands over to another skill: typed by the user, no VERSION."""
    text = (folder / "SKILL.md")
    return (not (folder / "VERSION").is_file() and text.is_file()
            and "\ndisable-model-invocation: true\n" in text.read_text(encoding="utf-8"))


def find_skills(root):
    """Return {plugin: [skill, ...]} sorted by plugin, then by skill name."""
    plugins = {}
    for path in sorted(Path(root).glob("plugins/*/skills/*/SKILL.md")):
        meta = parse_frontmatter(path.read_text(encoding="utf-8"))
        folder = path.parent
        if is_shortcut(folder):
            continue
        plugin = folder.parent.parent.name
        plugins.setdefault(plugin, []).append(
            {
                "name": meta.get("name") or folder.name,
                "description": meta.get("description", ""),
                "path": folder.relative_to(root).as_posix(),
            }
        )
    for skills in plugins.values():
        skills.sort(key=lambda s: (s["name"].lower(), s["path"]))
    return dict(sorted(plugins.items(), key=lambda kv: kv[0].lower()))


def read_intro(root):
    """Return the first prose paragraph of README.md as plain text."""
    readme = Path(root) / "README.md"
    if not readme.is_file():
        return ""
    for block in re.split(r"\n\s*\n", readme.read_text(encoding="utf-8")):
        block = block.strip()
        if not block or block.startswith(("#", "[![", "![", "<", "|", "```")):
            continue
        block = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", block)
        block = block.replace("`", "")
        return " ".join(block.split())
    return ""


def head_tags(description):
    """Canonical, social card and JSON-LD lines for the front page."""
    esc = html.escape
    desc = esc(description, quote=True)
    data = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "Agent Skills",
        "description": description,
        "url": SITE_URL,
        "license": f"{REPO_URL}/blob/main/LICENSE",
        "author": {
            "@type": "Person",
            "@id": "https://evemcgivern.github.io/#person",
            "name": "Eve McGivern",
            "url": "https://evemcgivern.github.io/",
        },
    }
    # < > & as unicode escapes, so README text cannot close the script tag.
    block = json.dumps(data, indent=2).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    meta = [("property", "og:type", "website"), ("property", "og:site_name", "Agent Skills"),
            ("property", "og:url", SITE_URL), ("property", "og:title", TITLE),
            ("property", "og:description", description), ("property", "og:image", IMAGE_URL),
            ("property", "og:image:width", "1200"), ("property", "og:image:height", "630"),
            ("property", "og:image:alt", IMAGE_ALT), ("name", "twitter:card", "summary_large_image"),
            ("name", "twitter:title", TITLE), ("name", "twitter:description", description),
            ("name", "twitter:image", IMAGE_URL), ("name", "twitter:image:alt", IMAGE_ALT)]
    return [
        f'  <meta name="description" content="{desc}">',
        f'  <link rel="canonical" href="{SITE_URL}">',
        *(f'  <meta {kind}="{key}" content="{esc(value, quote=True)}">' for kind, key, value in meta),
        '  <script type="application/ld+json">',
        block,
        "  </script>",
    ]


def render(plugins, intro):
    esc = html.escape
    count = sum(len(s) for s in plugins.values())
    out = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '  <meta charset="UTF-8">',
        '  <meta name="viewport" content="width=device-width, initial-scale=1.0">',
        f"  <title>{TITLE}</title>",
        *head_tags(shorten(intro, 300)),
        "  <style>",
        STYLE,
        "  </style>",
        "</head>",
        "<body>",
        '  <nav aria-label="Site"><p><a href="https://evemcgivern.github.io/">Eve McGivern</a></p></nav>',
        "  <h1>Agent Skills</h1>",
        f"  <p>{esc(intro)}</p>",
        f"  <p>{count} skills.</p>",
    ]
    for plugin, skills in plugins.items():
        out.append(f"  <h2>{esc(plugin)}</h2>")
        out.append("  <ul>")
        for skill in skills:
            link = f"{REPO_URL}/tree/main/{skill['path']}"
            line = f'<a href="{esc(link, quote=True)}">{esc(skill["name"])}</a>'
            if skill["name"] in ("brain-fog-horn", "fog-study"):
                line += f' (<a href="{skill["name"]}/">diagrams</a>)'
            short = shorten(skill["description"])
            if short:
                line += f": {esc(short)}"
            out.append(f"    <li>{line}</li>")
        out.append("  </ul>")
    out.append(
        f'  <p><a href="{REPO_URL}/blob/main/README.md">Read the README on GitHub</a>. '
        f'<a href="{REPO_URL}/blob/main/LICENSE">MIT license</a>.</p>'
    )
    out += ["</body>", "</html>", ""]
    return "\n".join(out)


def build(root, out_dir):
    root = Path(root)
    plugins = find_skills(root)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "index.html"
    target.write_text(render(plugins, read_intro(root)), encoding="utf-8")
    return target, sum(len(s) for s in plugins.values())


def main(argv):
    out_dir = Path(argv[1]) if len(argv) > 1 else ROOT / "site"
    target, count = build(ROOT, out_dir)
    print(f"wrote {target} ({count} skills)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
