"""Start a named Claude Code background session for /fog-bg.

In a git project the session gets its own worktree, so it does not edit the
same files as the session that started it.
"""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40].strip("-")


def git(*args):
    try:
        done = subprocess.run(["git", *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def find_repo(wanted):
    """The git project folder called `wanted`: a path, or a folder name beside
    this folder or one of the folders above it, up to the home folder."""
    given = Path(wanted).expanduser()
    if given.is_absolute():
        return given if (given / ".git").exists() else None
    here = Path.cwd()
    for above in (here, *here.parents):
        try:
            for folder in above.iterdir():
                if folder.name.casefold() == wanted.casefold() and (folder / ".git").exists():
                    return folder
        except OSError:
            pass
        if above == Path.home():
            break
    return None


def free_name(name):
    """The name, or name-2 and so on when a worktree or branch already has it."""
    root = git("rev-parse", "--show-toplevel")
    pick, n = name, 1
    while ((Path(root) / ".claude" / "worktrees" / pick).exists()
           or git("rev-parse", "--verify", "-q", f"refs/heads/worktree-{pick}")):
        n += 1
        pick = f"{name}-{n}"
    return pick


# Without this the worktree starts from origin's default branch, and the new
# session would not see commits on the current branch.
FROM_HERE = '{"worktree": {"baseRef": "head"}}'


def command(name, task, in_git):
    worktree = ["--worktree", name, "--settings", FROM_HERE] if in_git else []
    return ["claude", "--bg", "--name", name, *worktree, "--", task]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--repo")
    parser.add_argument("task")
    args = parser.parse_args(argv)
    name, task = slug(args.name), args.task.strip()
    if not name or not task:
        print("Not started: the name and the task must not be empty.")
        return 1
    if args.repo:
        repo = find_repo(args.repo)
        if repo is None:
            print(f"Not started: no git project called {args.repo} was found near this folder. "
                  "Give its full path after --repo.")
            return 1
        os.chdir(repo)
        print(f"Project: {repo}")
    in_git = git("rev-parse", "--is-inside-work-tree") == "true"
    if in_git:
        name = free_name(name)
        dirty = git("status", "--porcelain")
    try:
        done = subprocess.run(command(name, task, in_git), capture_output=True,
                              text=True, timeout=90)
    except FileNotFoundError:
        print("Not started: the claude command was not found.")
        return 1
    except subprocess.TimeoutExpired:
        print("claude did not answer in 90 seconds. Run `claude agents` to see whether it started.")
        return 1
    said = (done.stdout + done.stderr).strip()
    if done.returncode:
        print(f"Not started. claude said:\n{said}")
        return 1
    print(f"Started: {name}")
    if said:
        print(said)
    if in_git:
        print(f"It works in its own copy of the project (worktree {name}), "
              "starting from your current commit.")
        if dirty:
            print("WARNING: you have changes that are not committed. The new session cannot see them.")
    print("See all background sessions: claude agents")
    return 0


if __name__ == "__main__":
    sys.exit(main())
