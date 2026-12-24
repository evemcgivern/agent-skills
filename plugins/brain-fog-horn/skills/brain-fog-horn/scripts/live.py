"""What Claude Code says is open right now, from `claude agents --json`.

The session logs say what each session last did. Only this says which
sessions are still running.
"""

import json
import shutil
import subprocess

NAMED = 5  # busy and blocked sessions named on the board


def open_sessions():
    """[(name, state, kind)], or None when Claude Code cannot be asked."""
    claude = shutil.which("claude")
    if not claude:
        return None
    try:
        done = subprocess.run([claude, "agents", "--json"], capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=8)
        found = json.loads(done.stdout) if done.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    if not isinstance(found, list):
        return None
    rows = []
    for item in found:
        if isinstance(item, dict):
            state = str(item.get("state") or item.get("status") or "unknown")
            name = str(item.get("name") or item.get("id") or "no name")
            rows.append((" ".join(name.split()), state, str(item.get("kind") or "")))
    # Idle last, so what moves or waits is read first.
    return sorted(rows, key=lambda row: (row[1] == "idle", row[1] != "blocked"))


def row_text(name, state, kind):
    mark = " (background)" if kind == "background" else ""
    return f"{'working' if state == 'busy' else state}: {name}{mark}"


def board_rows(rows, say_all):
    """The OPEN NOW rows of the board: what is not idle, then one count."""
    active = [row for row in rows if row[1] != "idle"]
    out = [row_text(*row) for row in active[:NAMED]]
    rest = len(active) - len(out)
    idle = len(rows) - len(active)
    counts = [f"{rest} more"] if rest else []
    counts += [f"{idle} idle"] if idle else []
    if counts:
        out.append(f"{', '.join(counts)} ({say_all})")
    return out
