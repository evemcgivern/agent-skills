# AGENTS.md

Public skills for Claude Code, Codex and other agents. Anything committed here is public.

## Layout

- `plugins/<plugin>/skills/<skill>/`: `SKILL.md`, `README.md`, `VERSION`, `CHANGELOG.md`, and where needed `scripts/` and `tests/`.
- `compatibility.json`: which agents each skill works with, and why.
- `scripts/`: builds the README Install sections and the website.
- `site/`: GitHub Pages. It publishes when a change reaches `main`.
- `tests/`: the repository checks.

## Checks

Run all three before a pull request. CI runs the same.

```bash
python3 -I tests/validate.py
bash tests/install_test.sh
bash tests/run_skill_tests.sh
```

## Rules

- Python scripts use the standard library only.
- Each README's Install section is generated. Change `compatibility.json` or `scripts/gen-skill-install.py`, then run `python3 -I scripts/gen-skill-install.py`.
- The READMEs show each skill's version. `scripts/sync-readme-versions.py` writes them. It runs on every release PR.
- release-please owns `VERSION` and `CHANGELOG.md`. Do not edit them by hand.
- Say what was tried and what was not. Do not claim a skill works where nobody has run it.
- No personal data, secrets or local paths in committed files.
- Report vulnerabilities privately, as `SECURITY.md` describes. No public issue, branch or commit for an unfixed one.

## Branches and commits

- Branch: `type/<issue number>-short-name`.
- Pull request title and squash commit: `type(scope): imperative summary`, 50 characters at most. `fix:` is a patch release, `feat:` a minor one.
