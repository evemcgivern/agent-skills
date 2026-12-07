#!/usr/bin/env python3
"""Throwaway probe for the live macOS pane trial. Not part of the plugin.

    pane_probe.py open {tmux,iterm,terminal-open,terminal-applescript}
    pane_probe.py pane --dir TMP --id ID
    pane_probe.py notify
    pane_probe.py chime
"""

import argparse
import os
import re
import signal
import subprocess
import sys
import tempfile
import termios
import time
import tty
import uuid

METHODS = ("tmux", "iterm", "terminal-open", "terminal-applescript")

# The launcher source is fixed. It reads every path from files beside itself,
# so no path is ever written into shell source.
LAUNCHER = """#!/bin/sh
d=$(dirname -- "$0")
exec "$(cat "$d/python")" "$(cat "$d/probe")" pane --dir "$d" --id "$(cat "$d/id")"
"""
RESIZE = "printf '\\033[8;16;50t'\n"

# AppleScript source is fixed too. The launcher path arrives in argv.
ITERM_SCRIPT = (
    "on run argv",
    'tell application "iTerm"',
    "tell current session of current window",
    "split vertically with default profile command (quoted form of (item 1 of argv))",
    "end tell",
    "end tell",
    "end run",
)
TERMINAL_SCRIPT = (
    "on run argv",
    'tell application "Terminal" to do script (quoted form of (item 1 of argv))',
    "end run",
)

MOUSE = re.compile(rb"\x1b\[<(\d+);(\d+);(\d+)([Mm])")
CSI = re.compile(rb"\x1b\[[0-?]*[ -/]*[@-~]")
PARTIAL = re.compile(rb"\x1b(\[(<[\d;]*)?)?\Z")


def osascript(lines, *args):
    command = ["osascript"]
    for line in lines:
        command += ["-e", line]
    return command + list(args)


def notification(message):
    return osascript(
        (
            "on run argv",
            "display notification (item 2 of argv) with title (item 1 of argv)",
            "end run",
        ),
        "brain-fog-horn",
        message,
    )


def write(path, text, mode=0o600):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.chmod(path, mode)


def open_pane(method):
    folder = tempfile.mkdtemp(prefix="pane-probe-")
    ident = f"{method}-{uuid.uuid4().hex[:8]}"
    write(os.path.join(folder, "python"), sys.executable)
    write(os.path.join(folder, "probe"), os.path.abspath(__file__))
    write(os.path.join(folder, "id"), ident)

    if method == "terminal-open":
        launcher = os.path.join(folder, "launch.command")
        source = LAUNCHER.replace("exec ", RESIZE + "exec ")
    else:
        launcher = os.path.join(folder, "launch.sh")
        source = LAUNCHER
    write(launcher, source, 0o700)

    command = {
        # Two arguments after "--": tmux runs them directly, without a shell.
        "tmux": ["tmux", "split-window", "-h", "-l", "50", "--", "/bin/sh", launcher],
        "iterm": osascript(ITERM_SCRIPT, launcher),
        "terminal-open": ["open", "-a", "Terminal", launcher],
        "terminal-applescript": osascript(TERMINAL_SCRIPT, launcher),
    }[method]

    print(f"files: {folder}/{ident}.*", flush=True)
    started = time.monotonic()
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as error:
        print(error)
        return 1
    if result.returncode != 0:
        print((result.stderr or result.stdout).strip() or f"exit {result.returncode}")
        return 1

    ready = os.path.join(folder, f"{ident}.ready")
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if os.path.exists(ready):
            print(f"ready after {time.monotonic() - started:.1f} s")
            return 0
        time.sleep(0.1)
    print("not ready")
    return 1


def parse(data):
    """Split input into events and an unfinished tail to keep for next time.

    Events are ("mouse", press|drag|release, column, row) or ("key", bytes).
    """
    events = []
    position = 0
    while position < len(data):
        mouse = MOUSE.match(data, position)
        if mouse:
            button, column, row = (int(mouse[n]) for n in (1, 2, 3))
            if mouse[4] == b"m":
                kind = "release"
            elif button & 32:
                kind = "drag"
            else:
                kind = "press"
            if not button & 64:  # ignore the scroll wheel
                events.append(("mouse", kind, column, row))
            position = mouse.end()
            continue
        if PARTIAL.match(data, position):
            break
        sequence = CSI.match(data, position)
        end = sequence.end() if sequence else position + 1
        events.append(("key", data[position:end]))
        position = end
    return events, data[position:]


def run_pane(folder, ident):
    base = os.path.join(folder, ident)

    def on_hangup(_signum, _frame):
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
        write(base + ".hup", "")
        result = subprocess.run(
            notification("Probe: the window was closed."),
            stdin=subprocess.DEVNULL,
            capture_output=True,
        )
        if result.returncode == 0:
            write(base + ".hup-notified", "")
        sys.exit(0)

    signal.signal(signal.SIGHUP, on_hangup)
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    last_key, last_mouse, drags, pending = "none", "none", 0, b""

    def draw():
        sys.stdout.write(
            "\033[2J\033[H"
            "pane probe: drag the mouse here; q quits\r\n\r\n"
            f"last key:    {last_key}\r\n"
            f"last mouse:  {last_mouse}\r\n"
            f"drag events: {drags}\r\n"
        )
        sys.stdout.flush()

    try:
        tty.setraw(fd)
        sys.stdout.write("\033[?1002h\033[?1006h")
        draw()
        write(base + ".ready", "")
        while True:
            try:
                chunk = os.read(fd, 1024)
            except OSError:
                chunk = b""
            if not chunk:
                time.sleep(1)  # the terminal is gone; let SIGHUP arrive
                return 0
            events, pending = parse(pending + chunk)
            for event in events:
                if event[0] == "mouse":
                    _, kind, column, row = event
                    last_mouse = f"{kind} column {column} row {row}"
                    drags += kind == "drag"
                elif event[1] == b"q":
                    return 0
                else:
                    last_key = repr(event[1])[1:]
            draw()
    finally:
        try:
            sys.stdout.write("\033[?1006l\033[?1002l\r\n")
            sys.stdout.flush()
            termios.tcsetattr(fd, termios.TCSADRAIN, saved)
        except (OSError, termios.error):
            pass  # the window is already closed


def main():
    parser = argparse.ArgumentParser(description="macOS pane trial probe")
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("open").add_argument("method", choices=METHODS)
    pane = modes.add_parser("pane")
    pane.add_argument("--dir", required=True)
    pane.add_argument("--id", required=True)
    modes.add_parser("notify")
    modes.add_parser("chime")
    args = parser.parse_args()

    if args.mode == "open":
        return open_pane(args.method)
    if args.mode == "pane":
        return run_pane(args.dir, args.id)
    if args.mode == "notify":
        code = subprocess.run(notification("Probe: can you see this?")).returncode
        print(f"exit {code}")
        return code
    return subprocess.run(["afplay", "/System/Library/Sounds/Glass.aiff"]).returncode


if __name__ == "__main__":
    sys.exit(main())
