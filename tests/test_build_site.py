"""Unit tests for scripts/build_site.py (the skills index page builder)."""
import importlib.util
import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("build_site", REPO / "scripts" / "build_site.py")
build_site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_site)


def write_skill(root, plugin, folder, frontmatter):
    path = Path(root) / "plugins" / plugin / "skills" / folder
    path.mkdir(parents=True)
    (path / "SKILL.md").write_text(f"---\n{frontmatter}\n---\n\n# body\n", encoding="utf-8")


class ParseFrontmatterTest(unittest.TestCase):
    def test_plain_and_quoted_values(self):
        text = 'name: a\ndescription: "Say \\"hi\\". Then more."\nother: \'it\'\'s\'\n'
        data = build_site.parse_frontmatter(f"---\n{text}---\nbody")
        self.assertEqual(data["name"], "a")
        self.assertEqual(data["description"], 'Say "hi". Then more.')
        self.assertEqual(data["other"], "it's")

    def test_folded_and_literal_blocks(self):
        text = "---\nname: b\ndescription: >\n  First line\n  second line.\nx: |\n  one\n  two\n---\n"
        data = build_site.parse_frontmatter(text)
        self.assertEqual(data["description"], "First line second line.")
        self.assertEqual(data["x"], "one\ntwo")

    def test_nested_list_does_not_leak(self):
        text = "---\nname: c\nallowed-tools:\n  - Bash(x)\n  - Bash(y)\ndescription: D.\n---\n"
        data = build_site.parse_frontmatter(text)
        self.assertEqual(data["description"], "D.")
        self.assertEqual(data["name"], "c")

    def test_no_frontmatter(self):
        self.assertEqual(build_site.parse_frontmatter("# title"), {})


class ShortenTest(unittest.TestCase):
    def test_cuts_at_first_sentence(self):
        self.assertEqual(build_site.shorten("One. Two. Three."), "One.")

    def test_keeps_dots_inside_words(self):
        self.assertEqual(build_site.shorten("Reads SKILL.md files. More."), "Reads SKILL.md files.")

    def test_cuts_long_text_at_limit(self):
        result = build_site.shorten("word " * 100)
        self.assertLessEqual(len(result), 161)
        self.assertTrue(result.endswith("…"))

    def test_short_text_is_unchanged(self):
        self.assertEqual(build_site.shorten("No end mark"), "No end mark")


class BuildTest(unittest.TestCase):
    def test_escapes_html_in_description(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            write_skill(root, "p", "evil", 'name: evil\ndescription: "<script>alert(1)</script> bad."')
            (root / "README.md").write_text("# T\n\nIntro <b>here</b>.\n", encoding="utf-8")
            target, _ = build_site.build(root, Path(tmp) / "out")
            page = target.read_text(encoding="utf-8")
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("<b>here</b>", page)

    def test_sorting_is_stable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            for plugin, name in [("zeta", "b"), ("alpha", "z"), ("alpha", "a"), ("zeta", "a")]:
                write_skill(root, plugin, name, f"name: {name}\ndescription: D.")
            (root / "README.md").write_text("# T\n\nIntro.\n", encoding="utf-8")
            first, _ = build_site.build(root, Path(tmp) / "one")
            second, _ = build_site.build(root, Path(tmp) / "two")
            text = first.read_text(encoding="utf-8")
            self.assertEqual(text, second.read_text(encoding="utf-8"))
        self.assertLess(text.index("<h2>alpha</h2>"), text.index("<h2>zeta</h2>"))
        alpha = text[text.index("<h2>alpha</h2>"):text.index("<h2>zeta</h2>")]
        self.assertLess(alpha.index(">a</a>"), alpha.index(">z</a>"))

    def test_page_has_count_and_every_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            write_skill(root, "p", "one", "name: one\ndescription: First.")
            write_skill(root, "p", "two", "name: two\ndescription: Second.")
            (root / "README.md").write_text("# T\n\n[![x](y)](z)\n\nPlain [link](#a) intro.\n", encoding="utf-8")
            target, count = build_site.build(root, Path(tmp) / "out")
            page = target.read_text(encoding="utf-8")
        self.assertEqual(count, 2)
        self.assertIn("<p>2 skills.</p>", page)
        self.assertIn("Plain link intro.", page)
        self.assertIn('lang="en"', page)

    def test_real_repo_lists_every_skill_on_disk(self):
        files = [f for f in sorted(REPO.glob("plugins/*/skills/*/SKILL.md"))
                 if not build_site.is_shortcut(f.parent)]
        self.assertGreater(len(files), 0)
        with tempfile.TemporaryDirectory() as tmp:
            target, count = build_site.build(REPO, Path(tmp))
            page = target.read_text(encoding="utf-8")
        self.assertEqual(count, len(files))
        for file in files:
            name = build_site.parse_frontmatter(file.read_text(encoding="utf-8")).get("name")
            self.assertTrue(name, file)
            self.assertIn(f">{name}</a>", page)

class ShortcutTest(unittest.TestCase):
    def test_a_shortcut_is_not_listed_as_a_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_skill(tmp, "p", "real", "name: real\ndescription: R.")
            write_skill(tmp, "p", "r", "name: r\ndescription: S.\ndisable-model-invocation: true")
            found = build_site.find_skills(tmp)
        self.assertEqual([s["name"] for s in found["p"]], ["real"])

    def test_install_does_not_offer_the_shortcuts(self):
        out = subprocess.run(["bash", str(REPO / "scripts" / "install.sh"), "--list"],
                             capture_output=True, text=True, check=True, timeout=60).stdout.split()
        self.assertIn("brain-fog-horn", out)
        self.assertNotIn("bfh", out)
        self.assertNotIn("fog", out)
        with tempfile.TemporaryDirectory() as tmp:
            done = subprocess.run(["bash", str(REPO / "scripts" / "install.sh"), "--project", tmp, "fog"],
                                  capture_output=True, text=True, timeout=60)
        self.assertNotEqual(done.returncode, 0)


class ExamplePicturesTest(unittest.TestCase):
    NAMES = ("top3", "board", "idea-saved", "check-in", "break", "decide-on", "show-me-the-plan")
    SKILL = REPO / "plugins" / "brain-fog-horn" / "skills" / "brain-fog-horn"

    def test_readme_and_site_show_every_picture_and_the_workflow_copies_them(self):
        readme = (self.SKILL / "README.md").read_text(encoding="utf-8")
        self.assertLess(readme.index("## What you can say"),
                        readme.index("## What it looks like (example output)"))
        self.assertLess(readme.index("## What it looks like (example output)"),
                        readme.index("## FAQ"))
        page = (REPO / "site" / "brain-fog-horn" / "index.html").read_text(encoding="utf-8")
        self.assertEqual({p.stem for p in (self.SKILL / "docs" / "screens").glob("*")},
                         set(self.NAMES))
        for name in self.NAMES:
            ElementTree.parse(self.SKILL / "docs" / "screens" / f"{name}.svg")
            self.assertIn(f"](docs/screens/{name}.svg)", readme)
            self.assertIn(f'src="screens/{name}.svg"', page)
        workflow = (REPO / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
        self.assertIn("mkdir -p site/brain-fog-horn/screens", workflow)
        self.assertIn("docs/screens/*.svg site/brain-fog-horn/screens/", workflow)


class FogStudyPageTest(unittest.TestCase):
    DOCS = REPO / "plugins" / "fog-study" / "skills" / "fog-study" / "docs"

    def test_links_resolve_and_the_workflow_copies_the_diagrams(self):
        site = REPO / "site" / "fog-study"
        page = (site / "index.html").read_text(encoding="utf-8")
        ids = set(re.findall(r'id="([^"]+)"', page))
        for target in re.findall(r'(?:href|src)="([^"]+)"', page):
            if target.startswith("#"):
                self.assertIn(target[1:], ids)
            elif target.startswith("architecture"):
                self.assertTrue((self.DOCS / target).is_file(), target)
            elif target.startswith("../"):
                self.assertTrue((site / target).is_dir(), target)
            else:
                self.assertTrue(target.startswith("https://"), target)
        for name in ("architecture", "architecture-codex"):
            ElementTree.parse(self.DOCS / f"{name}.svg")
            self.assertIn(f'src="{name}.svg"', page)
            self.assertIn(f'href="{name}.html"', page)
        self.assertIn('href="../fog-study/"',
                      (REPO / "site" / "brain-fog-horn" / "index.html").read_text(encoding="utf-8"))
        workflow = (REPO / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
        self.assertIn("fog-study/docs/architecture*.* site/fog-study/", workflow)
        with tempfile.TemporaryDirectory() as tmp:
            target, _ = build_site.build(REPO, Path(tmp))
            self.assertIn('<a href="fog-study/">diagrams</a>', target.read_text(encoding="utf-8"))


class SearchMetadataTest(unittest.TestCase):
    SITE = "https://evemcgivern.github.io/agent-skills/"

    def test_each_page_has_canonical_card_and_json_ld_and_is_in_the_sitemap(self):
        with tempfile.TemporaryDirectory() as tmp:
            target, _ = build_site.build(REPO, Path(tmp))
            pages = {"": target.read_text(encoding="utf-8")}
        pages["brain-fog-horn/"] = (REPO / "site" / "brain-fog-horn" / "index.html").read_text(encoding="utf-8")
        pages["fog-study/"] = (REPO / "site" / "fog-study" / "index.html").read_text(encoding="utf-8")
        pages["brain-fog-horn/phrases.html"] = (REPO / "scripts" / "phrases_template.html").read_text(encoding="utf-8")
        sitemap = ElementTree.parse(REPO / "site" / "sitemap.xml")
        listed = {e.text for e in sitemap.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
        self.assertEqual(listed, {self.SITE + path for path in pages})
        for path, page in pages.items():
            self.assertIn(f'rel="canonical" href="{self.SITE}{path}"', page)
            self.assertIn(f'property="og:image" content="{self.SITE}og-image.png"', page)
            self.assertIn('name="twitter:card" content="summary_large_image"', page)
            block = re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S).group(1)
            self.assertEqual(json.loads(block)["url"], self.SITE + path)
        self.assertTrue((REPO / "site" / "og-image.png").is_file())
        self.assertTrue((REPO / "site" / "llms.txt").is_file())


if __name__ == "__main__":
    unittest.main()
