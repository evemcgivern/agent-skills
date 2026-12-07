# brain-fog-horn break tools and focus pane Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `/fog wakeup` (a moving dot or a maze), `/fog cards`, `/fog cleanup` (a guided checklist), "motion off/on", a "cards" offer after a medium check-in, `/fog focus N then TEXT` (a stop-time pane), a 10-minute check mode for fog-study, `/fog tiny TASK`, and three break tips, in Claude Code and Codex on macOS, Windows, WSL and Linux.

**Architecture:** `fog.py` (the one pre-approved script) gains commands that write a small pane file, open a split pane or window running a new program, `pane.py`, and wait up to 6 seconds for the pane to say it is ready. `pane.py` draws with terminal escape codes, reads keys and mouse itself (POSIX `termios`, Windows console calls through `ctypes`), runs a game or the focus timer as a pure state machine, and sends notifications. Tiny steps are a fog.py command and one small file, with no pane. The message hook shows a missed time up once in chat. The cleanup walk is a read-only `fog.py cleanup` listing that the agent walks through with the question tool, closing items with the existing commands.

**Tech Stack:** Python standard library only (`termios`, `tty`, `select`, `signal`, `ctypes`, `msvcrt`, `subprocess`, `json`, `random`, `unittest`). Outside programs started only where present: `tmux`, `osascript`, `open`, `wezterm`, `kitty`, `wt.exe`, `wsl.exe`, `cmd.exe`, `gnome-terminal`, `konsole`, `x-terminal-emulator`, `xterm`, `powershell.exe`, `notify-send`, `gdbus`, `afplay`, `canberra-gtk-play`, `paplay`.

**Spec:** `docs/superpowers/specs/2026-12-07-fog-breaks-design.md` (owner-reviewed, do not edit). The check-mode interface in Task 10 is also used by `docs/superpowers/specs/2026-12-07-fog-study-design.md`.

Skill folder below: `plugins/brain-fog-horn/skills/brain-fog-horn/` (written `SKILL/`). Run unit tests from `SKILL/tests` with `python3 -m unittest <module> -v`, as `tests/run_skill_tests.sh` does.

## Global Constraints

- Python standard library only, like the rest of the skill. Match the existing scripts: `from __future__ import annotations` at the top, no `match` statements, `sys.path.insert(0, <scripts folder>)` before local imports, because every script runs as `python3 -I`.
- The plugin pre-approves only its own script. Opening, notifying and writing steps go through `fog.py`. `allowed-tools` in `SKILL.md` does not change. `pane.py` is started by the terminal, never by the agent.
- The tool never changes a terminal's settings to make this work. (Raw input mode, mouse reporting and the console mode inside the pane are set for the pane's own run and put back on exit.)
- Never claim something opened if it did not. "Opened" is said only after the pane reported ready.
- No flashing, no red flashes, no stripes or repeating patterns. No colour, no reverse video, no blink codes anywhere in the pane. No terminal bell character (a visual bell flashes the screen).
- No game moves until a key is pressed on its start screen. The start screen says how to stop. An untouched start screen closes after 60 seconds. Game time limits start at the first key. No sound in games.
- Every break tool ends by itself. Escape or `q` closes it at once. No scores, streaks, levels or "play again". Break tools take the keyboard and give it back when they close; a break ends with a still "Back to: <next step>" screen when a next step is saved.
- The timer pane opens without taking the keyboard where the terminal allows it. It shows `g = go   m = 5 more   e = end` and ignores every other key, including Enter, Escape and `q`. It redraws once a minute. Time up is shown in words, not colour alone.
- Messages say a notification was "sent", never "delivered".
- A window too small for a pane says `Make this window bigger.`
- "still" replaces smooth movement with a slow jump every 2 seconds and drops the card flip animation. The saved setting "motion off" has the same effect for every run until "motion on".
- Nothing is sent over the network. `wakeup` is only a command name; elsewhere it is "a short change of activity". No text says the tool wakes you up, treats sleepiness or helps ADHD.
- What is typed into a focus run is kept only for that run and removed when it ends. Runs, the wakeup turn and tiny steps each have their own file, never `focus.json`. Next steps never expire.
- Untrusted text (the "then" line, tiny-step text, the data-folder path) never goes into a string that a shell, AppleScript or PowerShell parses. It goes as a separate argv item or an environment variable.
- No test may start a real terminal, window, notification or sound. Tests use `pane_base.NoLaunch` (Task 3).
- Windows, WSL and Linux are marked "not tried" in the README and covered by automated tests only. Release only after the live try in Task 16.
- Do not edit `VERSION` or `CHANGELOG.md`: release-please writes them from commit subjects.
- Commit subjects: `type(brain-fog-horn): imperative summary`, lowercase after the colon, 50 characters at most, no period. End each message with the attribution lines your session requires.

## Review Focus

1. **The pane opens later than 6 seconds** (a cold Terminal.app start): the owner was told no timer is running, so the late pane must not start one by itself. It shows "No timer is running yet. Press g to start N minutes." Test in Task 3 (`test_late_claim_after_give_up_is_abandoned`) and Task 9 (`test_abandoned_pane_waits_for_g`).
2. **A small split pane** (fewer columns or rows than a maze or the cards need): the pane shows `Make this window bigger.`, keeps its time limits and still ends by itself. Test in Task 7 (`test_too_small_still_ends_by_itself`).
3. **Odd "then" text or data-folder path** (quotes, `$(...)`, backticks, a newline, emoji, a leading `-`): nothing is run, the notification gets the text as one argv item or env value, and the pane shows it with control characters removed. Tests in Task 4 (`test_text_is_one_argv_item_never_in_the_script`) and Task 5 (`test_path_with_quotes_is_quoted_for_each_shell`).
4. **Pausing the dot, or idling in the maze or at face-down cards:** the clock keeps running while paused, so each game still ends at its limit. Tests in Task 7 (`test_pause_does_not_extend_30_seconds`, `test_cards_close_60_seconds_after_start_without_a_pick`, `test_flipped_card_closes_after_60_seconds_without_a_key`).
5. **The laptop sleeps past the stop time, or the pane is killed:** the timer uses wall-clock `time.time()` against `ends_at`, so the first tick after waking sends exactly one time-up notification, and the next chat message shows the missed time up once. A pane killed without a signal is removed by the next `fog.py` command. Tests in Task 8 (`test_time_up_after_a_long_gap_notifies_once`), Task 13 (`test_missed_time_up_shows_once_in_chat`) and Task 3 (`test_sweep_removes_dead_and_stale_panes`).

---

### Task 1: Bring the branch up to date and run the live macOS trial

Owner decision: this trial runs before any game is written, and it needs the owner to look. Nothing in later tasks starts until the owner has signed off the results file.

**Files:**
- Create: `docs/superpowers/trials/pane_probe.py` (not in the plugin; never shipped)
- Create: `docs/superpowers/trials/2026-12-07-macos-pane-trial.md`

**Interfaces:**
- Produces: the results file. Task 5 reads its "Chosen" lines for the macOS rows; Task 9 reads the window-close and mouse results.

- [ ] **Step 1: Bring the branch up to date.** The branch is 2 commits ahead and 7 behind `origin/main`, and is not on the remote. Its scripts already match `origin/main`. At planning time other work was uncommitted in the worktree (`SKILL/README.md`: a "Leadership" research line and table row; `SKILL/scripts/focus.py` and `SKILL/tests/test_checkin.py`: a check-in hold after the top 3 box). Run `git status` first. Ask the owner whether that work should be committed on its own first; never discard it.

```bash
git stash push -- plugins/brain-fog-horn   # only if the owner did not commit it
git merge origin/main
git stash pop
```

Expected: the merge finishes; `git stash pop` applies. If either conflicts, keep `origin/main`'s text plus the owner's two added lines, then show the owner `git diff` before going on. Do not reset, rebase or force-push without the owner's yes.

- [ ] **Step 2: Write the probe.** One stdlib file with two modes.
  - `pane_probe.py open METHOD` for METHOD in `tmux`, `iterm`, `terminal-open`, `terminal-applescript`. It writes a tiny launcher and opens a pane running `pane_probe.py pane --dir TMP --id ID`, then waits up to 10 seconds for `TMP/ID.ready`, and prints `ready after N.N s`, `not ready` or the opener's error text. `terminal-open` runs `open -a Terminal FILE.command` (the `.command` file resizes its window with `printf '\033[8;16;50t'`); `terminal-applescript` runs `osascript` with `tell application "Terminal" to do script`; `iterm` uses iTerm's `split vertically with default profile command`; `tmux` uses `tmux split-window -h -l 50 --`.
  - `pane_probe.py pane ...` enters raw mode, turns on mouse reporting (`\033[?1002h\033[?1006h`), writes the ready file, shows the last key and the last SGR mouse event (`press`, `drag` or `release`, column, row), and a count of drag events. On `SIGHUP` it writes `ID.hup`, then tries one notification and writes `ID.hup-notified` if `osascript` exited 0. `q` exits and puts the terminal back.
  - `pane_probe.py notify` sends one notification with `osascript -e 'on run argv' -e 'display notification (item 2 of argv) with title (item 1 of argv)' -e 'end run' brain-fog-horn 'Probe: can you see this?'` and prints the exit code. `pane_probe.py chime` runs `afplay /System/Library/Sounds/Glass.aiff`.

- [ ] **Step 3: Run it with the owner, from Claude Code and from Codex.** In each tool, ask the agent to run each `open METHOD` that applies (tmux only inside tmux, iterm only if installed), then `notify` and `chime`. The owner drags the mouse in the pane and closes one probe window with its close button. Record every answer; do not infer one.

- [ ] **Step 4: Write the results file.** One table row per tool × method: opened (yes/no), seconds to ready, any permission prompt (macOS Automation, notifications, Codex approval or sandbox refusal) and what it said. Then: drag events seen (yes/no, in which terminal), notification seen (yes/no), chime heard, `.hup` written on window close, `.hup-notified` written. End with three lines the owner confirms:
  - `Chosen: Apple Terminal and other macOS terminals open by <terminal-open | terminal-applescript>.`
  - `Chosen: mouse drag <works | does not work> in the pane.`
  - `Chosen: closing the window <does | does not> let the pane send one notification.`

- [ ] **Step 5: Stop for the owner.** Show the results file. If a split or window does not open from Codex, or the notification never shows, stop and ask the owner how to go on: the spec says the first build step tries all three before anything else is written.

- [ ] **Step 6: Commit**

```bash
git add docs/superpowers/trials/
git commit -m "test(brain-fog-horn): record macos pane trial"
```

---

### Task 2: Three tips about breaks

**Files:**
- Modify: `SKILL/scripts/tips.py` (TIPS, docstrings that say "1 to 6")
- Modify: `SKILL/SOURCES.md` (sections 7 to 9)
- Modify: `SKILL/scripts/fog.py:1462` (help: "show tip N, 1 to 9")
- Modify: `SKILL/SKILL.md` rule 19 ("a number from 1 to 9")
- Test: `SKILL/tests/test_tips.py`

**Interfaces:**
- Produces: `tips.TIPS` with 9 entries. Task 15 updates the README line "the 6 tips".

- [ ] **Step 1: Write the failing tests** in `test_tips.py`: change `range(1, 7)` to `range(1, 10)`, the seven-asks test to ten asks ("tips 1 to 9, then tip 1 again"), and the bad-number text to `"Tip number must be a whole number from 1 to 9."`. Add:

```python
def test_the_three_break_tips_and_their_sources(self):
    expected = {
        7: ("A short nap can help you feel more alert.",
            "https://pmc.ncbi.nlm.nih.gov/articles/PMC8507757/"),
        8: ("Bright light helps a little with daytime alertness.",
            "https://pmc.ncbi.nlm.nih.gov/articles/PMC8848614"),
        9: ("Caffeine can ease afternoon sleepiness. Skip it if it is not right for you.",
            "https://pubmed.ncbi.nlm.nih.gov/9401427/"),
    }
    for number, (text, link) in expected.items():
        self.assertEqual(tips.TIPS[number - 1][1], text)
        self.assertEqual(tips.TIPS[number - 1][3], link)
        self.assertIn("not tested in adults with ADHD", tips.TIPS[number - 1][4])
        section = (SKILL / "SOURCES.md").read_text(encoding="utf-8").split(f"## {number}. ")[1]
        self.assertIn(text, section)
        self.assertIn(link, section)

def test_tip_10_is_refused(self):
    done = self.fog("tip", "10")
    self.assertEqual(done.returncode, 1)
```

- [ ] **Step 2: Run** `python3 -m unittest test_tips -v`. Expected: FAIL (`IndexError` or count mismatch).

- [ ] **Step 3: Add the tips.** Exact tuples (short name, tip, source, link, evidence):
  - `("Short nap", <tip 7>, "A review of 11 studies", <link 7>, "a review of 11 studies; not tested in adults with ADHD for this")`
  - `("Bright light", <tip 8>, "A review of 29 studies", <link 8>, "a review of 29 studies, modest quality; not tested in adults with ADHD for this")`
  - `("Caffeine", <tip 9>, "A study of 12 sleepy drivers", <link 9>, "one small study, abstract only; not tested in adults with ADHD for this")`

  Add `## 7. Short nap`, `## 8. Bright light`, `## 9. Caffeine` to `SOURCES.md` in the same five-bullet form as sections 1 to 6. Update the three "1 to 6" texts.

- [ ] **Step 4: Run** `python3 -m unittest test_tips test_skill_text -v`. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugins/brain-fog-horn/skills/brain-fog-horn
git commit -m "feat(brain-fog-horn): add three tips about breaks"
```

---

### Task 3: Pane files, the ready handshake and the wakeup turn

**Files:**
- Create: `SKILL/scripts/runs.py`
- Create: `SKILL/tests/pane_base.py`
- Test: `SKILL/tests/test_runs.py`

**Interfaces:**
- Produces (in `runs.py`):
  - `KINDS = ("dot", "maze", "cards", "focus", "check")`, `TIMED = ("focus", "check")`, `READY_WAIT_S = 6.0`, `PENDING_KEEP_S = 600`
  - `@dataclass class Pane: id: str; kind: str; still: bool = False; minutes: int = 0; then: str = ""; sound: bool = False; state: str = "waiting"; created: float = 0.0; pid: int = 0; ready_at: float = 0.0; ends_at: float = 0.0; more_used: int = 0; back_to: str = ""; timeup_at: float = 0.0; missed_shown: bool = False`. `back_to` is the newest saved next step for the project when the run started (removed with the file). `state` is one of `waiting`, `abandoned`, `running`, `timeup`.
  - `pane_path(pane_id: str) -> Path` → `<data>/pane-<id>.json`
  - `create(kind: str, *, still=False, minutes=0, then="", sound=False, now: float | None = None) -> Pane`
  - `load(pane_id: str) -> Pane | None` (None for missing or bad files; never raises)
  - `save(pane: Pane) -> None` (temp file then `os.replace`, under `fogfile._locked(<data>/"panes")`)
  - `claim(pane_id: str, pid: int, now: float) -> str` → `"running"`, `"abandoned"` or `"gone"` (pane side)
  - `wait_ready(pane_id: str, wait: float = READY_WAIT_S) -> bool` (fog side; on time-out it sets `abandoned` under the lock)
  - `start_timer(kind: str, minutes: int, then: str, sound: bool, replace: bool, now: float | None = None) -> tuple[Pane | None, Pane | None]` → `(new, None)` or `(None, running)`
  - `running_timer(now: float | None = None) -> Pane | None`, `minutes_left(pane: Pane, now: float) -> int` (rounded up, at least 1)
  - `remove(pane_id: str) -> None` (the JSON and any `pane-<id>.command|.cmd|.sh` launcher)
  - `sweep(now: float | None = None) -> int`, `pid_alive(pid: int) -> bool`
  - `next_game() -> str` (`"dot"` or `"maze"`, flips `<data>/wakeup.json` = `{"next": "maze"}`)
  - `take_missed_time_up(now: float | None = None) -> Pane | None` (under the lock: a live focus or check pane in state `timeup` with `missed_shown` false; sets `missed_shown` true and returns it, so it shows once)
- Produces (in `pane_base.py`): `class NoLaunch(focus_base.Base)` whose `setUp` patches `subprocess.Popen` and `subprocess.run` in the `opener` and `notify` modules (imported lazily if present) with a stub that fails the test.

- [ ] **Step 1: Write the failing tests** (`test_runs.py`, classes subclass `NoLaunch`):

```python
def test_create_writes_a_waiting_file_with_only_its_fields(self):
    pane = runs.create("focus", minutes=25, then="open the report", now=100.0)
    self.assertRegex(pane.id, r"^[0-9a-f]{8}$")
    data = json.loads(runs.pane_path(pane.id).read_text(encoding="utf-8"))
    self.assertEqual(set(data), {f.name for f in dataclasses.fields(runs.Pane)})
    self.assertEqual(data["state"], "waiting")

def test_claim_then_wait_ready(self):
    pane = runs.create("dot")
    threading.Timer(0.2, runs.claim, (pane.id, os.getpid(), time.time())).start()
    self.assertTrue(runs.wait_ready(pane.id, wait=2.0))
    self.assertEqual(runs.load(pane.id).state, "running")

def test_late_claim_after_give_up_is_abandoned(self):
    pane = runs.create("focus", minutes=5, then="x")
    self.assertFalse(runs.wait_ready(pane.id, wait=0.2))
    self.assertEqual(runs.claim(pane.id, os.getpid(), time.time()), "abandoned")
    self.assertEqual(runs.load(pane.id).ends_at, 0.0)   # no timer started

def test_claim_on_a_removed_file_is_gone(self):
    self.assertEqual(runs.claim("deadbeef", 1, time.time()), "gone")

def test_one_timer_at_a_time(self):
    first, _ = runs.start_timer("focus", 25, "a", False, replace=False)
    runs.claim(first.id, os.getpid(), time.time())
    new, running = runs.start_timer("check", 10, "", False, replace=False)
    self.assertIsNone(new)
    self.assertEqual(running.id, first.id)
    new, _ = runs.start_timer("focus", 5, "b", False, replace=True)
    self.assertIsNone(runs.load(first.id))
    self.assertEqual(new.then, "b")

def test_two_threads_start_one_timer(self):   # both claim at once
    ...  # two threads call start_timer + claim; exactly one pane-*.json of kind focus remains

def test_running_timer_ignores_games_and_waiting_files(self): ...
def test_minutes_left_rounds_up(self):
    pane = runs.Pane(id="a", kind="focus", ends_at=1000.0)
    self.assertEqual(runs.minutes_left(pane, 1000.0 - 61), 2)
    self.assertEqual(runs.minutes_left(pane, 999.0), 1)

def test_sweep_removes_dead_and_stale_panes(self):
    # running with a pid that is not alive -> removed with its launcher file;
    # waiting created 601 s ago -> removed; waiting created 10 s ago -> kept;
    # running with os.getpid() -> kept; "pane-x.json" holding "{" 601 s old -> removed
    ...

def test_missed_time_up_is_taken_once(self):
    pane = runs.create("focus", minutes=1, then="x"); runs.claim(pane.id, os.getpid(), 0.0)
    pane = runs.load(pane.id); pane.state, pane.timeup_at = "timeup", 60.0; runs.save(pane)
    self.assertEqual(runs.take_missed_time_up(61.0).id, pane.id)
    self.assertIsNone(runs.take_missed_time_up(62.0))

def test_wakeup_turn_alternates_and_holds_only_next(self):
    self.assertEqual([runs.next_game() for _ in range(3)], ["dot", "maze", "dot"])
    self.assertEqual(json.loads((self.dir / "wakeup.json").read_text()), {"next": "maze"})
```

- [ ] **Step 2: Run** `python3 -m unittest test_runs -v`. Expected: FAIL (`No module named 'runs'`).

- [ ] **Step 3: Implement `runs.py` and `pane_base.py`.** `claim` and the time-out in `wait_ready` both change state under the same lock, so exactly one wins. `pid_alive`: POSIX `os.kill(pid, 0)` (`PermissionError` means alive); Windows `ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)` then `GetExitCodeProcess` equal to 259. `sweep` removes: `running`/`timeup` files whose pid is not alive; `waiting`/`abandoned` files and unreadable `pane-*.json` older than `PENDING_KEEP_S`. Ids come from `secrets.token_hex(4)`. A bad `wakeup.json` reads as `{"next": "dot"}`.

- [ ] **Step 4: Run** `python3 -m unittest test_runs -v`. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugins/brain-fog-horn/skills/brain-fog-horn/scripts/runs.py plugins/brain-fog-horn/skills/brain-fog-horn/tests/
git commit -m "feat(brain-fog-horn): add pane files and handshake"
```

---

### Task 4: Notifications and the chime

**Files:**
- Create: `SKILL/scripts/notify.py`
- Test: `SKILL/tests/test_notify.py`

**Interfaces:**
- Produces:
  - `TITLE = "brain-fog-horn"`, `TEXT_MAX = 200`
  - `clean_text(text: str) -> str` (control characters to spaces, collapsed, cut to `TEXT_MAX`)
  - `notify_argv(text: str, system: str, wsl: bool, has: Callable[[str], str | None], env: Mapping[str, str]) -> tuple[list[str], dict] | None` (argv and extra environment; None if no way exists). `system` is `platform.system()`; `has` is `shutil.which`.
  - `can_notify() -> bool`, `notify(text: str) -> bool` (True only on exit code 0, 10 s time-out)
  - `chime_argv(system: str, wsl: bool, has, exists: Callable[[str], bool]) -> list[str] | None`, `can_chime() -> bool`, `chime() -> bool`
  - `is_wsl() -> bool` (`WSL_DISTRO_NAME` set, or "microsoft" in `platform.release().lower()`)

- [ ] **Step 1: Write the failing tests** (subclass `NoLaunch`):

```python
ODD = "it's $(rm -rf ~) `x` \"y\"\nnext -z 🙂"

def test_text_is_one_argv_item_never_in_the_script(self):
    argv, extra = notify.notify_argv(ODD, "Darwin", False, which_all, {})
    self.assertEqual(argv[:2], ["osascript", "-e"])
    self.assertEqual(argv[-2:], ["brain-fog-horn", notify.clean_text(ODD)])
    self.assertNotIn("rm -rf", " ".join(argv[:-1]))
    argv, extra = notify.notify_argv(ODD, "Windows", False, which_all, {})
    self.assertEqual(argv[0], "powershell.exe")
    self.assertNotIn("rm -rf", " ".join(argv))
    self.assertEqual(extra["BFH_NOTE"], notify.clean_text(ODD))

def test_wsl_passes_the_text_through_wslenv(self):
    argv, extra = notify.notify_argv("hi", "Linux", True, which_all, {"WSLENV": "A/u"})
    self.assertEqual(extra["WSLENV"], "A/u:BFH_NOTE/u")

def test_linux_prefers_notify_send_with_end_of_options(self):
    argv, _ = notify.notify_argv("-x", "Linux", False, which_all, {"DBUS_SESSION_BUS_ADDRESS": "x"})
    self.assertEqual(argv, ["notify-send", "--app-name=brain-fog-horn", "--", "brain-fog-horn", "-x"])

def test_linux_falls_back_to_gdbus_with_escaped_string(self):
    argv, _ = notify.notify_argv("it's \\ ok", "Linux", False, only("gdbus"), {"DBUS_SESSION_BUS_ADDRESS": "x"})
    self.assertIn("'it\\'s \\\\ ok'", argv)

def test_no_way_means_none(self):
    self.assertIsNone(notify.notify_argv("x", "Linux", False, lambda n: None, {}))

def test_chime_never_uses_the_terminal_bell(self):
    self.assertEqual(notify.chime_argv("Darwin", False, which_all, lambda p: True),
                     ["afplay", "/System/Library/Sounds/Glass.aiff"])
    self.assertNotIn("\a", "".join(notify.chime_argv("Windows", False, which_all, lambda p: True)))
    self.assertIsNone(notify.chime_argv("Linux", False, lambda n: None, lambda p: False))
```

- [ ] **Step 2: Run** `python3 -m unittest test_notify -v`. Expected: FAIL (`No module named 'notify'`).

- [ ] **Step 3: Implement.** Fixed scripts (the text never appears in them):
  - macOS: `["osascript", "-e", "on run argv", "-e", "display notification (item 2 of argv) with title (item 1 of argv)", "-e", "end run", TITLE, text]`
  - Windows and WSL: `["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", TOAST]`, with `BFH_NOTE` in the environment (on WSL also appended to `WSLENV` as `BFH_NOTE/u`; `powershell.exe` found by `has`, else `/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe` if it exists). `TOAST`:

```powershell
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
$t = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$x = $t.GetElementsByTagName('text')
$x.Item(0).AppendChild($t.CreateTextNode('brain-fog-horn')) > $null
$x.Item(1).AppendChild($t.CreateTextNode($env:BFH_NOTE)) > $null
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe').Show([Windows.UI.Notifications.ToastNotification]::new($t))
```

  - Linux: needs `DBUS_SESSION_BUS_ADDRESS`. `notify-send` as in the test, else `["gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications", "--object-path", "/org/freedesktop/Notifications", "--method", "org.freedesktop.Notifications.Notify", "brain-fog-horn", "0", "", "brain-fog-horn", <escaped>, "[]", "{}", "10000"]`, where `<escaped>` is `"'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"`.
  - Chime: macOS `afplay` as tested; Windows and WSL `powershell.exe -NoProfile -NonInteractive -Command "(New-Object Media.SoundPlayer 'C:\Windows\Media\chimes.wav').PlaySync()"`; Linux `canberra-gtk-play --id=complete`, else `paplay /usr/share/sounds/freedesktop/stereo/complete.oga` if that file exists, else None.
  - Run each with `subprocess.run(argv, env=dict(os.environ, **extra), stdin=DEVNULL, stdout=DEVNULL, stderr=DEVNULL, timeout=10)`; any exception means False.

- [ ] **Step 4: Run** `python3 -m unittest test_notify -v`. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugins/brain-fog-horn/skills/brain-fog-horn/scripts/notify.py plugins/brain-fog-horn/skills/brain-fog-horn/tests/test_notify.py
git commit -m "feat(brain-fog-horn): add notifications"
```

---

### Task 5: Where the pane opens

**Files:**
- Create: `SKILL/scripts/opener.py`
- Test: `SKILL/tests/test_opener.py`

**Interfaces:**
- Consumes: `runs.pane_path`, the "Chosen" lines of Task 1's results file.
- Produces:
  - `@dataclass(frozen=True) class Way: name: str; shows: str` — `name` in `tmux`, `iterm`, `terminal`, `wt`, `console`, `wezterm`, `kitty`, `gnome`, `konsole`, `xterm`, `none`; `shows` is `"split pane"`, `"new window"`, `"new tab"` or `""`.
  - `pane_argv(python: str, data_dir: Path, pane_id: str) -> list[str]` → `[python, "-I", <scripts>/pane.py, "--dir", str(data_dir), "--run", pane_id]`
  - `choose(env: Mapping[str, str], system: str, wsl: bool, has: Callable[[str], str | None], keep_focus: bool, argv: list[str], launcher: Path) -> tuple[Way, list[str] | None]` (pure: no process is started)
  - `manual_command(argv: list[str], windows: bool) -> str`
  - `write_launcher(data_dir: Path, pane_id: str, argv: list[str], system: str) -> Path` (`pane-<id>.command` on macOS, `.cmd` on Windows, `.sh` elsewhere; mode 0o700 on POSIX; holds only the pane command and, on macOS, the resize line)
  - `launcher_link(path: Path) -> str` → `path.as_uri()`
  - `open_pane(pane_id: str, keep_focus: bool) -> Way` (writes the launcher, runs `choose`'s argv detached, returns `Way("none", "")` if nothing could start; it never says whether the pane is ready)

- [ ] **Step 1: Write the failing tests.** One test per row of the spec's table, in its order, each asserting the `Way` and the argv prefix. A tmux session wins everywhere:

```python
CASES = [
  # (env, system, wsl, programs on PATH, expected name, expected argv start)
  ({"TMUX": "/tmp/t,1,0"}, "Darwin", False, {"tmux"}, "tmux", ["tmux", "split-window", "-h", "-l", "48"]),
  ({"TMUX": "x", "WT_SESSION": "y"}, "Windows", False, {"tmux", "wt.exe"}, "tmux", ["tmux"]),
  ({"TERM_PROGRAM": "iTerm.app"}, "Darwin", False, {"osascript"}, "iterm", ["osascript", "-e"]),
  ({"TERM_PROGRAM": "Apple_Terminal"}, "Darwin", False, {"open"}, "terminal", ["open", "-a", "Terminal"]),
  ({"TERM_PROGRAM": "WezTerm", "WEZTERM_PANE": "1"}, "Darwin", False, {"open", "wezterm"}, "terminal", ["open"]),
  ({"WT_SESSION": "y"}, "Windows", False, {"wt.exe"}, "wt", ["wt.exe", "-w", "0", "split-pane", "-V", "-s", "0.35"]),
  ({"WT_SESSION": "y", "WSL_DISTRO_NAME": "Ubuntu"}, "Linux", True, {"wt.exe"}, "wt", ["wt.exe", "-w", "0", "split-pane", "-V", "-s", "0.35", "wsl.exe", "-d", "Ubuntu", "--"]),
  ({}, "Windows", False, set(), "console", None),          # CREATE_NEW_CONSOLE, no argv prefix
  ({"WSL_DISTRO_NAME": "Ubuntu"}, "Linux", True, {"cmd.exe"}, "console", ["cmd.exe", "/c", "start", ""]),
  ({"WEZTERM_PANE": "1", "DISPLAY": ":0"}, "Linux", False, {"wezterm"}, "wezterm", ["wezterm", "cli", "split-pane", "--right", "--percent", "35", "--"]),
  ({"KITTY_WINDOW_ID": "1", "KITTY_LISTEN_ON": "unix:/tmp/k", "DISPLAY": ":0"}, "Linux", False, {"kitty"}, "kitty", ["kitty", "@", "--to", "unix:/tmp/k", "launch", "--location=vsplit"]),
  ({"KITTY_WINDOW_ID": "1", "DISPLAY": ":0", "XDG_CURRENT_DESKTOP": "GNOME"}, "Linux", False, {"kitty", "gnome-terminal"}, "gnome", ["gnome-terminal", "--window", "--geometry=48x14", "--"]),
  ({"DISPLAY": ":0", "XDG_CURRENT_DESKTOP": "KDE"}, "Linux", False, {"konsole"}, "konsole", ["konsole", "--new-tab", "-e"]),
  ({"WAYLAND_DISPLAY": "w"}, "Linux", False, {"x-terminal-emulator"}, "xterm", ["x-terminal-emulator", "-e"]),
  ({"SSH_CONNECTION": "a b c d"}, "Linux", False, {"xterm"}, "none", None),
  ({}, "Linux", False, {"xterm"}, "none", None),                     # no desktop
]
```

  Also:

```python
def test_timer_panes_do_not_take_the_keyboard(self):  # keep_focus: tmux "-d", "open -g", wt "; move-focus previous"; games get none of these
def test_path_with_quotes_is_quoted_for_each_shell(self):
    argv = opener.pane_argv("/usr/bin/python3", Path("/data/it's $(x)"), "deadbeef")
    self.assertEqual(shlex.split(opener.manual_command(argv, windows=False)), argv)
    self.assertNotIn("$(x)", opener.manual_command(argv, windows=True).replace('"/data/it\'s $(x)"', ""))
def test_launcher_holds_no_then_text_and_is_private(self): ...
def test_open_pane_never_claims_when_the_program_fails(self):  # Popen raising OSError -> Way("none", "")
```

- [ ] **Step 2: Run** `python3 -m unittest test_opener -v`. Expected: FAIL.

- [ ] **Step 3: Implement.**
  - Row order follows the spec's table literally: tmux (when `TMUX` is set and `tmux` is on PATH; add `-d` when `keep_focus`). `keep_focus` (timer panes) also means: iTerm re-selects the session that was active before the split; Terminal is opened with `open -g`; Windows Terminal appends `; move-focus previous`; a row with no such option opens normally and the README says the timer window may take the keyboard there; then on macOS iTerm (`TERM_PROGRAM == "iTerm.app"`, AppleScript split with the command built by `manual_command`, passed as an `on run argv` item, never spliced into the script), and every other macOS terminal by the method Task 1 chose (default `open -a Terminal <launcher>.command`); then Windows Terminal (`WT_SESSION`, on Windows or WSL); then the older Windows console; then WezTerm (`WEZTERM_PANE`) and kitty (only with `KITTY_LISTEN_ON` already set); then GNOME (`gnome-terminal`), Konsole (`--new-tab`) and any other Linux desktop (`x-terminal-emulator -e`, else `xterm -geometry 48x14 -e`), all only with `DISPLAY` or `WAYLAND_DISPLAY`; else `none`. On macOS a WezTerm or kitty session therefore opens a new Terminal window: that is the table's order.
  - `manual_command`: POSIX `shlex.join(argv)`; Windows each item in double quotes, `"` doubled.
  - `open_pane` starts the program with `subprocess.Popen(..., stdin/stdout/stderr=DEVNULL, start_new_session=True)` on POSIX or `creationflags=CREATE_NEW_CONSOLE` for the console row, waits up to 2 seconds for an immediate non-zero exit (then returns `none`), and never kills or waits longer.

- [ ] **Step 4: Run** `python3 -m unittest test_opener -v`. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugins/brain-fog-horn/skills/brain-fog-horn/scripts/opener.py plugins/brain-fog-horn/skills/brain-fog-horn/tests/test_opener.py
git commit -m "feat(brain-fog-horn): open a split pane or window"
```

---

### Task 6: Drawing and input in the pane

**Files:**
- Create: `SKILL/scripts/term.py`
- Test: `SKILL/tests/test_term.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Key: name: str` — `"up"`, `"down"`, `"left"`, `"right"`, `"esc"`, `"space"`, `"enter"`, or one character such as `"q"`, `"1"`, `"g"`, `"5"`, `"e"`
  - `@dataclass(frozen=True) class Mouse: kind: str; x: int; y: int` — `kind` in `"press"`, `"drag"`, `"release"`; 0-based column and row
  - `decode(data: str) -> tuple[list, str]` → events and an unfinished tail
  - `translate_win(record) -> Key | Mouse | None` (record has `EventType`, and `KeyEvent` or `MouseEvent` fields as in `INPUT_RECORD`)
  - `ENTER = "\x1b[?1049h\x1b[?25l\x1b[?1002h\x1b[?1006h"`, `LEAVE = "\x1b[?1006l\x1b[?1002l\x1b[?25h\x1b[?1049l"`
  - `class Screen: __init__(write: Callable[[str], None]); draw(lines: list[str], cols: int, rows: int, bold: set[int] = frozenset()) -> None` (rewrites only rows that changed; full redraw after a size change)
  - `class Terminal` (context manager): `read(timeout: float) -> list`, `size() -> tuple[int, int]`, `write(text: str) -> None`. POSIX: `termios`/`tty.setcbreak`, `select`. Windows: `ctypes` console handles; on enter clear `ENABLE_QUICK_EDIT_MODE`, `ENABLE_LINE_INPUT`, `ENABLE_ECHO_INPUT`, set `ENABLE_MOUSE_INPUT | ENABLE_EXTENDED_FLAGS` on input and `ENABLE_VIRTUAL_TERMINAL_PROCESSING` on output, read with `GetNumberOfConsoleInputEvents` and `ReadConsoleInputW`. Both put every saved mode back in `__exit__`, also after an exception.

- [ ] **Step 1: Write the failing tests:**

```python
def test_arrows_space_enter_and_letters(self):
    events, rest = term.decode("\x1b[A\x1b[B\x1b[C\x1b[D \rq1")
    self.assertEqual(events, [Key("up"), Key("down"), Key("right"), Key("left"),
                              Key("space"), Key("enter"), Key("q"), Key("1")])
    self.assertEqual(rest, "")

def test_lone_escape_waits_as_a_tail(self):
    self.assertEqual(term.decode("\x1b"), ([], "\x1b"))

def test_sgr_mouse_press_drag_release(self):
    events, _ = term.decode("\x1b[<0;10;5M\x1b[<32;11;5M\x1b[<0;11;5m")
    self.assertEqual(events, [Mouse("press", 9, 4), Mouse("drag", 10, 4), Mouse("release", 10, 4)])

def test_split_sequence_is_kept_for_the_next_read(self):
    self.assertEqual(term.decode("\x1b[<0;10"), ([], "\x1b[<0;10"))

def test_windows_records(self):  # fake records: arrow key down, 'q', left-button press, move with button held
    ...

def test_screen_writes_only_changed_rows_and_no_colour_or_flash_codes(self):
    out = []
    screen = term.Screen(out.append)
    screen.draw(["a", "b"], 10, 2)
    out.clear()
    screen.draw(["a", "c"], 10, 2)
    self.assertEqual(len(out), 1)
    self.assertIn("\x1b[2;1H", out[0])
    for banned in ("\x1b[7m", "\x1b[5m", "\x1b[3", "\x1b[4", "\a", "\x1b[?5h"):
        self.assertNotIn(banned, "".join(out))
```

- [ ] **Step 2: Run** `python3 -m unittest test_term -v`. Expected: FAIL.

- [ ] **Step 3: Implement.** `Terminal.read` turns a lone `"\x1b"` tail that is still alone after 50 ms into `Key("esc")`. Bold is `\x1b[1m` ... `\x1b[22m` and is the only style. A line wider than `cols` is cut, never wrapped.

- [ ] **Step 4: Run** `python3 -m unittest test_term -v`. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugins/brain-fog-horn/skills/brain-fog-horn/scripts/term.py plugins/brain-fog-horn/skills/brain-fog-horn/tests/test_term.py
git commit -m "feat(brain-fog-horn): draw and read keys in a pane"
```

---

### Task 7: The dot, the maze and the cards

**Files:**
- Create: `SKILL/scripts/games.py`
- Test: `SKILL/tests/test_games.py`

**Interfaces:**
- Consumes: `term.Key`, `term.Mouse`
- Produces:
  - `START_IDLE_S = 60`, `DOT_S = 30`, `MAZE_S = 120`, `CARD_HOLD_S = 60`, `BACK_TO_S = 10`, `STILL_STEP_S = 2.0`, `FRAME_S = 0.1`, `FLIP_S = 0.6`
  - `class Game: feed(events: list, now: float) -> None; frame(cols: int, rows: int, now: float) -> list[str]; done(now: float) -> bool`
  - `Dot(still: bool, start: float, back_to: str = "")`, `Maze(start: float, rng: random.Random, back_to: str = "")`, `Cards(still: bool, start: float, rng: random.Random, back_to: str = "")`
  - `still` is true for the `still` word or when `motion` is off in `settings.json` (Task 10 decides; games only see the bool).
  - When a game ends by itself or by its exit, and `back_to` is not empty, it shows a still screen `Back to: {back_to}` (control characters removed, cut to the width) until any key, `BACK_TO_S` at most. Esc or `q` closes at once with no such screen.
  - `make_maze(width: int, height: int, rng: random.Random) -> set[frozenset]` (open passages between neighbour cells)
  - `CARD_LINES: tuple[str, ...]`, `TOO_SMALL = "Make this window bigger."`
  - `MAZE_MAX = (10, 6)` cells; a cell is 4 columns by 2 rows
- Start-screen copy (exact):
  - Dot: `A dot moves for 30 seconds.` / `Space pauses. Esc or q stops.` / `Press any key to start.`
  - Maze: `Find the exit: arrow keys, or drag.` / `It ends at the exit or after 2 minutes.` / `Esc or q stops. Press any key to start.`
  - Cards: `Pick a card: 1, 2 or 3, or click one.` / `Esc or q stops.`

- [ ] **Step 1: Write the failing tests:**

```python
def test_untouched_start_screen_closes_after_60_seconds(self):
    for game in (games.Dot(False, 0.0), games.Maze(0.0, rng()), games.Cards(False, 0.0, rng())):
        self.assertFalse(game.done(59.9))
        self.assertTrue(game.done(60.0))

def test_nothing_moves_before_the_first_key(self):
    dot = games.Dot(False, 0.0)
    self.assertEqual(dot.frame(40, 12, 1.0), dot.frame(40, 12, 50.0))

def test_dot_ends_30_seconds_after_the_first_key(self):
    dot = games.Dot(False, 0.0); dot.feed([Key("x")], 5.0)
    self.assertFalse(dot.done(34.9)); self.assertTrue(dot.done(35.0))

def test_pause_does_not_extend_30_seconds(self):
    dot = games.Dot(False, 0.0); dot.feed([Key("x")], 0.0); dot.feed([Key("space")], 1.0)
    self.assertTrue(dot.done(30.0))

def test_dot_moves_at_most_one_cell_per_frame(self): ...   # smooth: frames FRAME_S apart differ by <= 1 cell
def test_still_dot_jumps_only_every_2_seconds(self): ...   # same position within a 2 s window, different across
def test_one_plain_dot_only(self):  # exactly one "●" in each frame; no other non-space glyph outside the text rows
def test_esc_and_q_end_every_game_at_once(self): ...

def test_maze_is_perfect_and_solvable(self):
    for seed in range(50):
        passages = games.make_maze(10, 6, random.Random(seed))
        self.assertEqual(len(passages), 10 * 6 - 1)   # a spanning tree
        # breadth-first search from (0, 0) reaches (9, 5)

def test_maze_ends_at_the_exit_or_after_2_minutes(self): ...
def test_drag_moves_one_open_neighbour_at_a_time(self):  # Mouse("drag") over the next open cell moves; over a wall or 2 cells away does not
def test_arrows_do_not_pass_walls(self): ...
def test_maze_uses_only_thin_line_characters(self):  # every wall glyph in "─│┌┐└┘├┤┬┴┼ " ; no "█▓▒░"

def test_flipped_card_stays_until_a_key(self): ...   # line still shown at 59 s after the flip; any key closes
def test_flipped_card_closes_after_60_seconds_without_a_key(self): ...
def test_back_to_screen_is_still_and_ends(self):  # identical frames over 5 s; any key or BACK_TO_S closes; empty back_to skips it
def test_cards_close_60_seconds_after_start_without_a_pick(self): ...
def test_still_cards_flip_without_animation(self):  # the frame right after a still pick already shows the line
def test_card_lines_are_short_unattributed_and_claim_nothing(self):
    for line in games.CARD_LINES:
        self.assertLessEqual(len(line), 44)
        self.assertNotRegex(line, r'["\u201c\u201d\u2014]| - ')
        self.assertNotRegex(line.lower(), r"wake|alert|sleep|tired|adhd|treat|cure|brain|medical|energy|focus")

def test_too_small_still_ends_by_itself(self):
    maze = games.Maze(0.0, rng()); maze.feed([Key("x")], 0.0)
    self.assertIn(games.TOO_SMALL, maze.frame(10, 3, 1.0))
    self.assertTrue(maze.done(120.0))
```

- [ ] **Step 2: Run** `python3 -m unittest test_games -v`. Expected: FAIL.

- [ ] **Step 3: Implement.**
  - Dot: position on a Lissajous path `x = cx + ax * sin(0.6 * t)`, `y = cy + ay * sin(0.4 * t)` with `t` the unpaused seconds since the first key, scaled so one frame moves at most one cell. Still mode samples `t` at whole multiples of `STILL_STEP_S`. Pause freezes `t`, not the 30-second clock.
  - Maze: iterative depth-first search on `MAZE_MAX` cells, shrunk to fit the pane (at least 3 × 2 cells, else `TOO_SMALL`). Start top-left, exit bottom-right with a gap in the outer wall. The player is `●`. Walls are thin box-drawing lines in the default colour.
  - Cards: three face-down cards 9 columns × 5 rows, a plain border and one `?` in the middle (no hatching). A pick by `1`–`3` or a `Mouse("press")` inside a card. The flip narrows the picked card over `FLIP_S` (widths 9, 5, 1, 5, 9), then the line shows under the cards until any key, `CARD_HOLD_S` seconds at most. No pick within `START_IDLE_S` closes it.
  - `CARD_LINES` (exact, 12):
    `Small steps still count.` · `You can come back to this.` · `One thing at a time is enough.` · `Good enough is a real finish line.` · `Your place is saved. Take a breath.` · `Slow progress is still progress.` · `Start with the part you can see.` · `It is fine to change your mind.` · `Rest is part of the work.` · `Pick one thing. Let the rest wait.` · `You have done hard things before.` · `Nothing here needs to be perfect.`

- [ ] **Step 4: Run** `python3 -m unittest test_games -v`. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugins/brain-fog-horn/skills/brain-fog-horn/scripts/games.py plugins/brain-fog-horn/skills/brain-fog-horn/tests/test_games.py
git commit -m "feat(brain-fog-horn): add the dot, maze and cards"
```

---

### Task 8: The focus timer and check mode

**Files:**
- Create: `SKILL/scripts/stoptime.py`
- Test: `SKILL/tests/test_stoptime.py`

**Interfaces:**
- Consumes: `runs.Pane`, `term.Key`, `term.Mouse`
- Produces:
  - `MORE_MAX = 2`, `MORE_S = 300`, `GO_SHOW_S = 4`, `CHECK_MINUTES = 10`
  - `CHECK_TEXT = "10 minutes in. Where are you?"`, `CANCEL_TEXT = "Focus run cancelled."`
  - `time_up_text(then: str) -> str` → `f"Time is up. Next: {then}"`
  - `class Timer: __init__(pane: Pane); start(now: float) -> list[str]; feed(events: list, now: float) -> list[str]; tick(now: float) -> list[str]; frame(cols: int, rows: int, now: float) -> list[str]; cancel() -> list[str]; done: bool`
  - Actions are strings: `"notify:<text>"`, `"chime"`, `"save"`, `"close"`. `pane.py` carries them out; `stoptime` starts nothing.
- Pane copy (exact): countdown `"{n} min left"` and `"Then: {then}"` (focus) or `"Study check"` (check), with `"e = end"`. Time up: `"Time is up."`, `"Next: {then}"`, then `"g = go   m = 5 more   e = end"` while `more_used < MORE_MAX`, else `"g = go   e = end"`. Check time up: `CHECK_TEXT` and `"e = end"`. After a notification: `"Notification sent."`, or `"The notification could not be sent."`
- Keys: only `g`, `m` and `e` act, and only where the line offers them. Every other key, Enter, Escape and `q` included, is ignored. `e` before time up ends the run and sends nothing. Only closing the window cancels with a notification.
- The frame changes at most once a minute while counting down (minutes shown, not seconds).

- [ ] **Step 1: Write the failing tests:**

```python
def test_time_up_notifies_once_and_changes_the_pane(self):
    timer = focus_timer(minutes=25, then="open the report"); timer.start(0.0)
    self.assertEqual(timer.tick(1499.0), [])
    self.assertEqual(timer.tick(1500.0), ["notify:Time is up. Next: open the report", "save"])
    self.assertEqual(timer.tick(1501.0), [])
    self.assertIn("Time is up.", timer.frame(48, 12, 1501.0))

def test_chime_only_when_sound_is_on(self): ...   # "chime" follows the notify action once

def test_five_more_twice_then_only_go_and_end(self):
    timer = focus_timer(minutes=1); timer.start(0.0); timer.tick(60.0)
    timer.feed([Key("m")], 61.0); timer.tick(361.0)
    timer.feed([Key("m")], 362.0); timer.tick(662.0)
    self.assertIn("g = go   e = end", timer.frame(48, 12, 663.0))
    self.assertEqual(timer.feed([Key("m")], 664.0), [])

def test_each_time_up_sends_one_notification(self): ...  # three time ups -> three notify actions in all
def test_go_shows_the_then_line_large_then_closes_and_runs_nothing(self):
    # after "g": the then line is a bold row for GO_SHOW_S seconds, then ["close"]; no "notify:" action
def test_end_at_time_up_closes_with_nothing_else(self):
    self.assertEqual(time_up_timer().feed([Key("e")], 1.0), ["close"])
def test_closing_before_time_up_sends_one_cancel(self):
    timer = focus_timer(minutes=25); timer.start(0.0)
    self.assertEqual(timer.cancel(), ["notify:Focus run cancelled.", "close"])
    self.assertEqual(timer.cancel(), [])
def test_other_keys_are_ignored(self):
    timer = time_up_timer()
    for key in ("enter", "esc", "q", "space", "5", "x"):
        self.assertEqual(timer.feed([Key(key)], 1.0), [])
def test_e_before_time_up_ends_without_a_notification(self):
    timer = focus_timer(minutes=25); timer.start(0.0)
    self.assertEqual(timer.feed([Key("e")], 5.0), ["close"])
def test_redraws_once_a_minute(self):
    timer = focus_timer(minutes=25); timer.start(0.0)
    self.assertEqual(timer.frame(48, 12, 61.0), timer.frame(48, 12, 119.0))
def test_time_up_is_in_words(self): ...   # "Time is up." row present; no escape codes in the frame
def test_check_mode_offers_only_end_and_its_fixed_text(self):
    timer = check_timer(); timer.start(0.0)
    self.assertEqual(timer.tick(600.0), ["notify:10 minutes in. Where are you?", "save"])
    self.assertEqual(timer.feed([Key("m")], 601.0), [])
    self.assertEqual(timer.feed([Key("g")], 601.0), [])
def test_time_up_after_a_long_gap_notifies_once(self):
    timer = focus_timer(minutes=1); timer.start(0.0)
    self.assertEqual(len([a for a in timer.tick(9999.0) if a.startswith("notify:")]), 1)
def test_then_text_is_shown_without_control_characters(self): ...
```

- [ ] **Step 2: Run** `python3 -m unittest test_stoptime -v`. Expected: FAIL.

- [ ] **Step 3: Implement** `Timer` against `pane.ends_at`, `pane.more_used` and `pane.state` (it changes the `Pane` object; `"save"` tells `pane.py` to write it). `start` sets `ends_at = now + minutes * 60`. "5 more" (`m`) sets `ends_at = now + MORE_S` and `state = "running"`. Time up sets `state = "timeup"`, `timeup_at = now` and `missed_shown = False`. Mouse presses on a label row work like its key.

- [ ] **Step 4: Run** `python3 -m unittest test_stoptime -v`. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugins/brain-fog-horn/skills/brain-fog-horn/scripts/stoptime.py plugins/brain-fog-horn/skills/brain-fog-horn/tests/test_stoptime.py
git commit -m "feat(brain-fog-horn): add the focus timer"
```

---

### Task 9: The pane program

**Files:**
- Create: `SKILL/scripts/pane.py`
- Test: `SKILL/tests/test_pane.py`

**Interfaces:**
- Consumes: `runs.load/claim/save/remove`, `games.*`, `stoptime.Timer`, `term.Terminal/Screen`, `notify.notify/chime`
- Produces: `main(argv: list[str]) -> int` (`--dir DIR --run ID`; sets `BRAIN_FOG_HORN_DIR=DIR` for its own process before importing `runs`), and `run(pane: Pane, terminal, clock: Callable[[], float], notifier: Callable[[str], bool], chimer: Callable[[], bool]) -> None` for tests with a fake terminal.
- Abandoned copy (exact): `No timer is running yet.` / `Press g to start {minutes} minutes.` / `Close this window to stop.`

- [ ] **Step 1: Write the failing tests** with a fake terminal (a list of scripted `read` results, a fixed `size`, a list of written text) and a fake clock:

```python
def test_claims_the_file_then_starts(self): ...   # state "running", pid set, ends_at = start + minutes*60
def test_abandoned_pane_waits_for_g(self):
    # file state "abandoned": shows the three abandoned lines, sends nothing; Enter does nothing;
    # g -> claim to running and the timer starts; untouched 60 s -> file removed, closes
def test_gone_file_closes_at_once(self): ...
def test_file_removed_while_running_closes_silently(self):   # replaced by another run: no notify
def test_close_signal_before_time_up_sends_one_cancel_and_removes_the_file(self): ...
def test_game_end_removes_the_file(self): ...
def test_terminal_is_restored_after_an_error(self):   # the fake terminal's __exit__ ran
def test_notify_failure_is_shown_in_the_pane(self): ...
```

- [ ] **Step 2: Run** `python3 -m unittest test_pane -v`. Expected: FAIL.

- [ ] **Step 3: Implement.** Loop every `games.FRAME_S`: read input, feed, tick, act on actions, re-read the pane file once a second (missing or another id: close silently), draw. On POSIX catch `SIGHUP` and `SIGTERM`; on Windows register `SetConsoleCtrlHandler` for `CTRL_CLOSE_EVENT`; both call `Timer.cancel()` and carry out its actions before exit. Register them always; Task 1's close-window result only decides what the README says was tried. Remove the pane file and its launcher in a `finally`. `sys.path.insert(0, <scripts folder>)` as other scripts do.

- [ ] **Step 4: Run** `python3 -m unittest test_pane -v`. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugins/brain-fog-horn/skills/brain-fog-horn/scripts/pane.py plugins/brain-fog-horn/skills/brain-fog-horn/tests/test_pane.py
git commit -m "feat(brain-fog-horn): add the pane program"
```

---

### Task 10: `fog.py` commands: wakeup, cards, focus, check mode and focus sound

**Files:**
- Create: `SKILL/scripts/breaks.py`
- Modify: `SKILL/scripts/fog.py` (`parser()`, `SAVING`, `main()` sweep, `cmd_*` wrappers like `cmd_top3`)
- Modify: `SKILL/scripts/settings.py` (`DEFAULTS["focus_sound"] = False`, `DEFAULTS["motion"] = True`, `clean_settings` keeps both as bools)
- Test: `SKILL/tests/test_break_commands.py`

**Interfaces:**
- Consumes: `runs.*`, `opener.open_pane/manual_command/write_launcher/launcher_link/pane_argv`, `notify.can_notify/can_chime`, `stoptime.CHECK_MINUTES`
- Produces (CLI, all with `--json`):
  - `fog.py wakeup [dot|maze] [--still]`
  - `fog.py cards [--still]`
  - `fog.py focus --minutes N [--replace] -- 'THEN'` (N from 1 to 240)
  - `fog.py focus --check` (no other option allowed with it)
  - `fog.py focus-sound --on | --off`
  - `fog.py motion --on | --off`: `Motion is off: games jump slowly and cards do not flip.` / `Motion is on.`
  - Games run `still` when `--still` is given or `motion` is off. Every pane file gets `back_to` from `focus.newest_step(fog.default_project())` (its text after `Next step:`), else empty.
  - `breaks.command_wakeup(args)`, `command_cards(args)`, `command_focus(args)`, `command_focus_sound(args)`, each returning `(dict, list[str])` like `focus.command_top3`.
- **Check-mode interface for fog-study (exact).** Command, in the skill's pre-approved form:

```bash
python3 -I "${CLAUDE_SKILL_DIR}/scripts/fog.py" focus --check --json
```

  Always exit code 0 with one JSON object, unless the data folder cannot be written (exit 1, `Not saved (...)` on stderr):

```json
{"started": true, "mode": "check", "minutes": 10, "ends_at": "2026-12-07T14:35:00+00:00", "opened": "split pane", "notify": true}
{"started": false, "mode": "check", "reason": "running", "running": "focus", "minutes_left": 12}
{"started": false, "mode": "check", "reason": "not_opened", "command": "<one line to run by hand>", "launcher": "file:///.../pane-1a2b3c4d.command"}
```

  `running` is `"focus"` or `"check"`. `opened` is `"split pane"`, `"new window"` or `"new tab"`. `launcher` is `null` when no launcher file applies. Without `--json` the same outcomes print:
  - `Check timer: 10 minutes. Opened in a split pane.` (plus `No notification can be sent here. Watch the pane.` when `notify` is false)
  - `No check timer started: a focus run is running, 12 minutes left.` (or `a check timer is running`)
  - `Nothing opened. No timer is running.` / `To start it, run this in a terminal:` / `  <command>` / `Or open: <file:// link>`
  The notification at 10 minutes is exactly `10 minutes in. Where are you?`, and the pane offers only "end".
- Other output copy (exact):
  - Notifications are "sent", never "delivered", in every line.
  - Opened: `Opened in a {shows}.` Then for `dot`: `A dot moves for 30 seconds. Press any key there to start.`; `maze`: `A small maze. It ends at the exit, or after 2 minutes.`; `cards`: `Three cards. Pick one there.`; `focus`: `Focus run: {N} minutes. Then: {then}.`
  - A second focus run (exit 0, like `Choose`): `A focus run is running: {m} minutes left. Replace it, or keep it?` (`A check timer is running: ...` for a check). JSON `{"started": false, "mode": "focus", "reason": "running", "running": "focus", "minutes_left": m}`.
  - Games not opened: `Nothing opened.` and the same command and link lines.
  - `focus-sound --on`: `Focus sound is on: one chime at time up.`, plus `No chime can play here.` when `can_chime()` is false. `--off`: `Focus sound is off.`
  - Missing then text: refused, exit 1: `Not started: say what to open next.`

- [ ] **Step 1: Write the failing tests** (subclass `NoLaunch`; patch `opener.open_pane` with a fake that calls `runs.claim` on a thread after 0.1 s, or does nothing for the "not opened" cases; call `breaks.command_*` in process):

```python
def test_check_json_started(self):
    result, lines = self.run_cmd(["focus", "--check", "--json"], opens=True)
    self.assertEqual({k: result[k] for k in ("started", "mode", "minutes", "opened")},
                     {"started": True, "mode": "check", "minutes": 10, "opened": "split pane"})
    datetime.fromisoformat(result["ends_at"])

def test_check_does_not_start_over_a_focus_run(self):
    self.run_cmd(["focus", "--minutes", "25", "--", "open the report"], opens=True)
    result, _ = self.run_cmd(["focus", "--check", "--json"], opens=True)
    self.assertEqual(result, {"started": False, "mode": "check", "reason": "running",
                              "running": "focus", "minutes_left": 25})

def test_not_opened_says_no_timer_and_prints_a_command(self):
    result, lines = self.run_cmd(["focus", "--check"], opens=False)
    self.assertEqual(lines[0], "Nothing opened. No timer is running.")
    self.assertNotIn("Opened", "\n".join(lines))

def test_second_focus_asks_and_replace_replaces(self): ...
def test_check_rejects_replace_and_minutes(self): ...       # argparse usage error, exit 2
def test_missing_then_is_refused(self): ...
def test_wakeup_alternates_and_names_pick_one(self): ...    # wakeup, wakeup -> dot, maze; "wakeup maze" leaves the turn alone
def test_still_is_stored_in_the_pane_file(self): ...
def test_no_notification_is_said_at_the_start(self): ...    # notify.can_notify patched False
def test_focus_sound_is_saved_in_settings_and_used_by_the_next_run(self): ...
def test_motion_off_makes_every_game_still_until_motion_on(self): ...
def test_back_to_is_the_newest_next_step_of_the_project(self): ...
def test_no_line_says_delivered(self): ...
def test_every_command_sweeps_leftovers_first(self):        # a dead "running" file is gone after `fog.py where`
def test_then_text_never_reaches_the_command_or_launcher(self): ...
```

- [ ] **Step 2: Run** `python3 -m unittest test_break_commands -v`. Expected: FAIL.

- [ ] **Step 3: Implement.** `breaks.start_pane(kind, **fields) -> tuple[Pane | None, opener.Way, bool]`: create (or `runs.start_timer` for focus and check), `opener.open_pane(id, keep_focus=kind in runs.TIMED)`, then `runs.wait_ready(id)`. Ready means opened. Not ready keeps the `abandoned` file and its launcher for `PENDING_KEEP_S`, so the printed command still works. Add `focus`, `focus-sound`, `motion`, `wakeup`, `cards` to `SAVING`. In `main()`, call `runs.sweep()` inside `try/except Exception: pass` before `args.run(args)`.

- [ ] **Step 4: Run** `python3 -m unittest test_break_commands test_fog_cli -v`. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugins/brain-fog-horn/skills/brain-fog-horn/scripts plugins/brain-fog-horn/skills/brain-fog-horn/tests/test_break_commands.py
git commit -m "feat(brain-fog-horn): add break and focus commands"
```

---

### Task 11: Tiny steps

**Files:**
- Create: `SKILL/scripts/tiny.py`
- Modify: `SKILL/scripts/fog.py` (`tiny` subcommand, `SAVING`)
- Test: `SKILL/tests/test_tiny.py`

**Interfaces:**
- Produces:
  - `TINY = "tiny.json"`, holding exactly `{"good_enough": str, "step": str}`
  - `read() -> dict | None`, `exists() -> bool` (Task 13's hook uses this)
  - CLI: `fog.py tiny --good-enough 'TEXT' -- 'STEP'` (start), `fog.py tiny --next -- 'STEP'`, `fog.py tiny --end`, `fog.py tiny` (show)
  - `command_tiny(args) -> tuple[dict, list[str]]`
- Copy (exact): start and next print `Good enough: {good_enough}` and `Step: {step}`. End prints `Tiny steps ended.` Show with none open: `No tiny steps are open.` Start while one is open (exit 0): `Tiny steps are open for: {good_enough}. Replace them, or keep them?`; `--replace` with `--good-enough` replaces.

- [ ] **Step 1: Write the failing tests:**

```python
def test_start_next_end_and_the_file_holds_only_two_lines(self):
    self.fog("tiny", "--good-enough", "one page, no polish", "--", "open the doc")
    self.assertEqual(json.loads((self.dir / "tiny.json").read_text()),
                     {"good_enough": "one page, no polish", "step": "open the doc"})
    self.fog("tiny", "--next", "--", "write the first line")
    self.assertEqual(json.loads((self.dir / "tiny.json").read_text())["step"], "write the first line")
    done = self.fog("tiny", "--end")
    self.assertEqual(done.stdout.strip(), "Tiny steps ended.")
    self.assertFalse((self.dir / "tiny.json").exists())

def test_next_with_none_open_is_refused(self): ...
def test_tiny_opens_no_pane_and_ignores_focus_runs(self): ...   # no pane-*.json written; a focus run's removal leaves tiny.json
def test_text_is_one_line(self): ...                            # newlines joined, as ideas are
```

- [ ] **Step 2: Run** `python3 -m unittest test_tiny -v`. Expected: FAIL.

- [ ] **Step 3: Implement** with `fogfile._locked` and the same temp-then-replace write as `runs.save`. Text through `fog.clean(value, what)`.

- [ ] **Step 4: Run** `python3 -m unittest test_tiny -v`. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugins/brain-fog-horn/skills/brain-fog-horn/scripts plugins/brain-fog-horn/skills/brain-fog-horn/tests/test_tiny.py
git commit -m "feat(brain-fog-horn): add tiny steps"
```

---

### Task 12: The cleanup walk

**Files:**
- Create: `SKILL/scripts/cleanup.py`
- Modify: `SKILL/scripts/fog.py` (`cleanup` subcommand, read only, not in `SAVING`)
- Test: `SKILL/tests/test_cleanup.py`

**Interfaces:**
- Consumes: `fog.read`, `fog.is_open`, `fog.started`, `fog.NEXT_STEP`, `settings.load`
- Produces:
  - CLI: `fog.py cleanup --json` (and plain text). It writes nothing.
  - `command_cleanup(args) -> tuple[dict, list[str]]`, JSON shape:

```json
{"board": [{"id": "...", "topic": "...", "text": "...", "waiting": "waiting 9 days"}],
 "ideas": [{"id": "...", "text": "...", "next_step": false, "added": "2026-11-02"}],
 "switched_on": [{"name": "top3", "value": "on", "change": "say \"stop showing my top 3\""}]}
```

  - `board`: open "Waiting on you" and "Waiting on someone else" lines, oldest first. `ideas`: open ideas and saved next steps together, oldest first; a next step is never left out for its age.
  - `switched_on` names, in order: `top3`, `checkin_minutes`, `focus_sound`, `motion`, `plugin_hooks`, `codex_hooks`, `setup_a_claude`, `setup_a_codex`, `setup_b`. Each `change` is a phrase to say or a README section to follow (`see "Optional: have it in every session"`). Detection reads only, never writes: `plugin_hooks` is on when `<skill>/../../hooks/hooks.json` exists; `codex_hooks` when `$CODEX_HOME/hooks.json` (default `~/.codex`) names `focus_hook.py` or `permission_hook.py`; `setup_a_claude` when `~/.claude/settings.json` (or under `CLAUDE_CONFIG_DIR`) holds `brain-fog-horn is installed`; `setup_a_codex` when `config.toml` there does; `setup_b` when the user `CLAUDE.md`, Codex `AGENTS.md` or `AGENTS.override.md` holds `## brain-fog-horn`. A file that cannot be read gives `"value": "unknown"`.

- [ ] **Step 1: Write the failing tests:**

```python
def test_board_and_ideas_oldest_first(self): ...
def test_a_400_day_old_next_step_is_still_listed(self):
    # write a "Next step: x" idea added 400 days ago; it is in "ideas" with "next_step": true
def test_switched_on_lists_every_setting_and_how_to_change_it(self):
    result = self.cleanup_json()
    self.assertEqual([s["name"] for s in result["switched_on"]],
                     ["top3", "checkin_minutes", "focus_sound", "motion", "plugin_hooks",
                      "codex_hooks", "setup_a_claude", "setup_a_codex", "setup_b"])
    self.assertTrue(all(s["change"] for s in result["switched_on"]))
def test_detects_optional_setups_read_only(self):   # fake CLAUDE_CONFIG_DIR and CODEX_HOME files; mtimes unchanged after
def test_cleanup_writes_nothing(self):              # data folder listing and bytes identical before and after
```

- [ ] **Step 2: Run** `python3 -m unittest test_cleanup -v`. Expected: FAIL.

- [ ] **Step 3: Implement.** Plain text shows three short numbered sections (`1. Board`, `2. Ideas and next steps`, `3. What is switched on`), five rows each, with a count of the rest, as `ideas` does. The walk itself is in `SKILL.md` (Task 14): the script only lists.

- [ ] **Step 4: Run** `python3 -m unittest test_cleanup -v`. Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugins/brain-fog-horn/skills/brain-fog-horn/scripts plugins/brain-fog-horn/skills/brain-fog-horn/tests/test_cleanup.py
git commit -m "feat(brain-fog-horn): list what cleanup walks"
```

---

### Task 13: Hooks: the "cards" offer, missed time up and new phrases

**Files:**
- Modify: `SKILL/scripts/focus.py` (`energy_reply`, `decide`, `on_prompt`)
- Modify: `SKILL/scripts/settings.py` (`clean_state` keeps `checkin.offer_cards` as a bool)
- Modify: `SKILL/scripts/idea_hook.py` (`route`, `run`)
- Modify: `SKILL/scripts/focus_hook.py` docstring (it now also writes `missed_shown` in a pane file)
- Test: `SKILL/tests/test_break_offer.py`, `SKILL/tests/test_idea_hook.py`, `SKILL/tests/test_missed_time_up.py`

**Interfaces:**
- Consumes: `tiny.exists()`, `runs.take_missed_time_up`
- Produces:
  - `focus.missed_line(pane: Pane) -> str` → `f"Time was up at {clock}. Next: {then}"` with `clock` the local time of `timeup_at` as `h:mm` (`3:25`, no leading zero, 12-hour), `then` cleaned; for a check run `f"Time was up at {clock}. 10 minutes in. Where are you?"`. Shown as its own `systemMessage` line; the agent note is fixed words only: `MISSED_NOTE = "brain-fog-horn hook: a line about a missed time up is already on screen. Do not repeat it. Carry on with the user's message."`
  - `focus.CARDS_LINE = 'Or say "cards".'`; the medium reply is `LOOK_AWAY + ["", CARDS_LINE]`.
  - `focus.CARDS_NOTE = 'brain-fog-horn hook: the user said "cards" right after the check-in box. First load the brain-fog-horn:brain-fog-horn skill with the Skill tool, then run `cards` as the skill says. Show only the script\'s lines.'`
  - `idea_hook.route(prompt: str, prefixed: bool = False) -> str | None`
  - `idea_hook.STEPS_NOTE = "brain-fog-horn routing: tiny steps are open. Use the brain-fog-horn:brain-fog-horn skill for this message only if the user is clearly talking about those steps. Otherwise carry on with the current work and ignore this note."`

- [ ] **Step 1: Write the failing tests:**

```python
# test_break_offer.py
def test_medium_offers_cards(self):
    self.due_box(); out = self.say("medium")
    self.assertIn('Or say "cards".', self.text(out))
    self.assertIn("Look away from the screen for", self.text(out))

def test_cards_counts_only_as_the_next_message_after_medium(self):
    self.due_box(); self.say("medium")
    out = self.say("cards")
    self.assertEqual(out["hookSpecificOutput"]["additionalContext"], focus.CARDS_NOTE)
    self.assertNotIn("systemMessage", out)          # the hook only accepts it
    self.assertIsNone(self.say("cards"))             # not twice

def test_cards_after_low_or_high_is_an_ordinary_word(self): ...
def test_cards_from_another_session_is_ignored(self): ...
def test_cards_after_ten_minutes_is_an_ordinary_word(self): ...

# test_idea_hook.py
def test_fog_prefixed_break_and_focus_phrases_route(self):
    for prompt in ("/fog wakeup", "/fog wakeup dot still", "$fog cards", "/bfh cards still",
                   "/fog focus 25 then open the report", "/fog focus 25", "/fog tiny write the status report"):
        self.assertEqual(note_for(prompt), idea_hook.ROUTE)

def test_bare_break_words_do_not_route(self):
    for prompt in ("wakeup", "cards", "focus 25 then x", "tiny write it"):
        self.assertIsNone(note_for(prompt))

def test_focus_sound_routes_as_a_whole_message(self):
    for prompt in ("focus sound on", "Focus sound off."):
        self.assertEqual(note_for(prompt), idea_hook.ROUTE)

def test_motion_and_cleanup_route(self):
    for prompt in ("motion off", "Motion on.", "/fog cleanup", "$fog cleanup"):
        self.assertEqual(note_for(prompt), idea_hook.ROUTE)

# test_missed_time_up.py
def test_missed_time_up_shows_once_in_chat(self):
    # a pane file in state "timeup", timeup_at 15:25 local, then "open the report"
    self.assertIn("Time was up at 3:25. Next: open the report", self.text(self.say("hello")))
    self.assertNotIn("Time was up", self.text(self.say("hello again")))
def test_answered_time_up_shows_nothing(self): ...   # pane removed (go/end) or running again (5 more)
def test_missed_line_note_has_no_user_text(self): ...

def test_step_phrases_only_while_tiny_steps_are_open(self):
    self.assertIsNone(note_for("step done"))
    self.fog("tiny", "--good-enough", "g", "--", "s")
    self.assertEqual(note_for("step done"), idea_hook.STEPS_NOTE)
    self.assertEqual(note_for("stop steps"), idea_hook.STEPS_NOTE)
```

- [ ] **Step 2: Run** `python3 -m unittest test_break_offer test_idea_hook -v`. Expected: FAIL.

- [ ] **Step 3: Implement.** In `decide`, a "medium" answer also sets `check["offer_cards"] = True` with the existing `offer` and `offer_at`; the next message from that session consumes the offer as now, and `reply == "cards"` with `offer_cards` sets `plan["cards"] = True`. `on_prompt` adds `CARDS_NOTE` and no box. In `idea_hook.run`, remember whether the `COMMAND` prefix was stripped and pass it to `route`. Prefixed patterns: `wakeup( dot| maze)?( still)?`, `cards( still)?`, `focus [0-9]{1,3}( then .+)?`, `tiny .+`. Whole-message, always: `focus sound on`, `focus sound off`, `motion on`, `motion off`; prefixed: `cleanup`. In `focus.on_prompt`, before the other boxes, call `runs.take_missed_time_up()` and add `missed_line` and `MISSED_NOTE`; `wanted()` also returns true when any `pane-*.json` exists, so the check stays cheap when none does. While `tiny.exists()`: `step done` and `stop steps` get `STEPS_NOTE`. Nothing here opens a pane.

- [ ] **Step 4: Run** `python3 -m unittest test_break_offer test_idea_hook test_missed_time_up test_checkin test_energy_replies -v`. Expected: PASS (update the medium-reply assertion in `test_energy_replies.py` to the new two lines).

- [ ] **Step 5: Commit**

```bash
git add plugins/brain-fog-horn/skills/brain-fog-horn/scripts plugins/brain-fog-horn/skills/brain-fog-horn/tests
git commit -m "feat(brain-fog-horn): offer cards after medium"
```

---

### Task 14: `SKILL.md`, the shortcut skills and the Codex aliases

**Files:**
- Modify: `SKILL/SKILL.md` (description, "What to do" table, new section "Breaks and focus")
- Modify: `SKILL/codex-aliases/fog/SKILL.md`, `SKILL/codex-aliases/bfh/SKILL.md`, `plugins/brain-fog-horn/skills/fog/SKILL.md`, `plugins/brain-fog-horn/skills/bfh/SKILL.md` (`argument-hint` unchanged; one sentence each, below)
- Test: `SKILL/tests/test_skill_text.py`

**Interfaces:**
- Consumes: every CLI form from Tasks 10 to 12.

- [ ] **Step 1: Write the failing tests:**

```python
def test_new_phrases_are_in_the_description(self):
    for phrase in ("step done", "stop steps", "focus sound on", "focus sound off"):
        self.assertIn(f'"{phrase}"', DESCRIPTION)
    self.assertIn("### Cleanup walk", TEXT)
    self.assertLessEqual(len(DESCRIPTION), 1024)

def test_every_new_command_in_the_skill_parses(self):
    # each backticked `wakeup ...`, `cards ...`, `focus ...`, `focus-sound ...`, `tiny ...`
    # line in "## Breaks and focus" parses with fog.parser()

def test_check_mode_command_is_written_exactly(self):
    self.assertIn('python3 -I "${CLAUDE_SKILL_DIR}/scripts/fog.py" focus --check --json', TEXT)

def test_aliases_name_the_new_phrases(self):
    for path in ALIAS_FILES:
        text = path.read_text(encoding="utf-8")
        for phrase in ("step done", "stop steps", "focus sound on", "focus sound off"):
            self.assertIn(phrase, text)
```

- [ ] **Step 2: Run** `python3 -m unittest test_skill_text -v`. Expected: FAIL.

- [ ] **Step 3: Write the text.**
  - Description: add `\"step done\", \"stop steps\", \"focus sound on\", \"focus sound off\"` after `\"show all tips\"`. The description is 944 characters now; this brings it to about 1,007. Add nothing else to it.
  - Table rows: `/fog wakeup` (`$fog wakeup` in Codex) → `wakeup`; `wakeup dot`/`wakeup maze` → `wakeup dot`/`wakeup maze`; `cards` → `cards`; add `--still` when the user adds "still"; `focus 25 then TEXT` → `focus --minutes 25 -- 'TEXT'`; "focus sound on/off" → `focus-sound --on/--off`; `tiny TASK`, "step done", "stop steps" → see the section.
  - "## Breaks and focus" rules, one line each: repeat the script's lines exactly and add nothing; never say a pane opened unless the script said `Opened`; with no "then", ask one question with the question tool, "What do you want to open next?", then run `focus`; on "A focus run is running ... Replace it, or keep it?" ask that with the question tool (options "Keep it (Recommended)", "Replace it") and run `focus --replace ...` only for "Replace it"; `cards` after a hook note runs `cards` only; never call any of this waking up, treatment or help with ADHD: say "a short change of activity". Tiny steps: propose "good enough" in one line and one step small enough to start now, then run `tiny --good-enough 'G' -- 'STEP'`; on "step done" give the next step and run `tiny --next -- 'STEP'`; on "stop steps" run `tiny --end`; when good enough is reached, say so, run `tiny --end`, and add no further steps. The words in steps are the user's: single quotes, as "Run the script" says.
  - "### Check timer (for fog-study)": the exact command above, the three JSON outcomes, and "if `started` is false, say so plainly: no timer is running".
  - Rows: "motion off"/"motion on" → `motion --off`/`--on`; `/fog cleanup` → see "### Cleanup walk".
  - "### Cleanup walk": run `cleanup --json`; ask with the question tool, four items at most per call, in order: board items (options "Close it (Recommended)", "Keep it", "Not today"), then ideas and next steps ("Keep it", "Done", "Drop it"), then each switched-on setting with its `change` text as the description. Run `board-done`, `not-today` or `close --done/--dropped` only for what the owner picked; closed lines are kept, not erased. Stop at once on "stop" or a dismissed question; what was answered stays done. Never edit terminal, Claude Code or Codex settings: show the `change` text.
  - Each alias and shortcut gets: `Phrases such as "step done", "stop steps", "focus sound on" and "focus sound off" mean the same as in that skill.`

- [ ] **Step 4: Run** `python3 -m unittest test_skill_text -v && python3 -I ../../../../../tests/validate.py`. Expected: PASS and `validate.py` exit 0.

- [ ] **Step 5: Commit**

```bash
git add plugins/brain-fog-horn/skills
git commit -m "docs(brain-fog-horn): teach breaks and focus"
```

---

### Task 15: README, SECURITY.md and the claims check

**Files:**
- Modify: `SKILL/README.md`
- Modify: `SECURITY.md` (repository root)
- Test: `SKILL/tests/test_claims.py`

**Interfaces:**
- Consumes: every file name, command and copy line from Tasks 2 to 14.

- [ ] **Step 1: Write the failing tests:**

```python
def test_untested_notice_and_research(self):
    self.assertIn("These tools are untested.", README)
    self.assertIn("https://pubmed.ncbi.nlm.nih.gov/31101139/", README)

def test_no_claim_that_it_wakes_treats_or_helps_adhd(self):
    new = section(README, "## Breaks") + section(README, "## Focus")
    for pattern in (r"wakes? you", r"treats?\b", r"helps? (with )?adhd", r"cures?\b"):
        self.assertNotRegex(new.lower(), pattern)

def test_wake_appears_only_as_the_command_name(self):
    for text in (README, SKILL_TEXT, pane_copy()):
        for match in re.finditer(r"wake\w*", text, re.I):
            self.assertEqual(match.group(0), "wakeup")
            # and it sits in backticks or after /fog or $fog

def test_every_new_file_is_listed_with_what_removes_it(self):
    files = section(README, "## What it reads, writes, changes and deletes")
    for name in ("pane-", "wakeup.json", "tiny.json", "focus_sound", "motion"):
        self.assertIn(name, files)

def test_non_mac_platforms_are_marked_not_tried(self):
    table = section(README, "### Where it opens")
    for row in ("Windows Terminal", "Older Windows console", "WSL", "GNOME", "Konsole", "WezTerm", "kitty"):
        self.assertRegex(table, rf"{row}.*not tried")

def test_notifications_are_sent_not_delivered(self):
    self.assertNotIn("delivered", README.lower())

def test_no_text_says_it_starts_no_other_program(self):
    self.assertNotIn("It starts no other program", README + SECURITY)
```

- [ ] **Step 2: Run** `python3 -m unittest test_claims -v`. Expected: FAIL.

- [ ] **Step 3: Write the text.**
  - Replace "It has no games yet." Add "What it does" bullets for breaks and focus.
  - New "## Breaks" and "## Focus" sections: the research paragraph from the spec, verbatim in substance ("No study was found ..."; the 22 air traffic controllers study, abstract only; naps, caffeine and bright light have better support; no ADHD study for leaving enjoyable work, stop-time alarms or tiny steps), then **These tools are untested.** A "### Where it opens" table with the spec's rows and a "Tried" column: macOS rows as Task 1 recorded, every other row "not tried". The phrase table gets the new rows. The check-in table row for "medium" adds `Or say "cards".` Add a short "Check timer (for fog-study)" paragraph, a "Cleanup walk" section (`/fog cleanup`, what it lists, that it reads Claude Code and Codex config files only to say what is on, and changes none), and the missed time-up line, the `g`/`m`/`e` keys, "motion off/on" and the "Back to:" screen.
  - "What it reads, writes, changes and deletes": writes `pane-<id>.json` (the then text, minutes and times; removed when the pane closes, or by the next command after a crash, or 10 minutes after a pane that never opened), `pane-<id>.command|.cmd|.sh` (the pane command only; removed with it), `wakeup.json` (which game is next), `tiny.json` (the good-enough line and the current step; removed by "stop steps"), and `focus_sound` and `motion` in `settings.json`. The message hook now also writes `missed_shown` in a pane file. A new **Starts** group lists the opening and notification programs from the Tech Stack line. macOS may ask once for permission to control the terminal or to show notifications; if refused, the tool says what did not happen.
  - Fix "It starts no other program." and the "What the script can do" list in "No permission prompt for the plugin's own script". Update "the 6 tips" to 9. Add Known limits lines: Windows, WSL and Linux not tried; a window closed hard may send no cancel notification; on macOS, WezTerm and kitty open a new Terminal window because the macOS row comes first.
  - `SECURITY.md`: update the `fog.py` row (it now starts the listed programs, only with fixed argument lists, and writes the new files and a launcher file that runs only `pane.py`), and add a `pane.py` row (raw terminal input and mouse reporting for its own run, put back on exit; on Windows the console mode, put back on exit; notifications with the text as one argument or environment value; no network).
  - Keep the owner's "Leadership" lines as they are.

- [ ] **Step 4: Run** `python3 -m unittest test_claims -v && python3 -I tests/validate.py` (the second from the repository root). Expected: PASS, exit 0.

- [ ] **Step 5: Commit**

```bash
git add plugins/brain-fog-horn/skills/brain-fog-horn/README.md plugins/brain-fog-horn/skills/brain-fog-horn/tests/test_claims.py SECURITY.md
git commit -m "docs(brain-fog-horn): document breaks and focus"
```

---

### Task 16: Full gates and the live try on macOS

Owner decision: release only after a live try in both Claude Code and Codex on macOS. The owner looks; the agent records.

**Files:**
- Modify: `docs/superpowers/trials/2026-12-07-macos-pane-trial.md` (a second table: "Build try")
- Modify: `SKILL/README.md` ("Tried" column and the tried lines, from the results only)

- [ ] **Step 1: Run the repository gates** from the repository root:

```bash
python3 -I tests/validate.py
bash tests/install_test.sh
bash tests/run_skill_tests.sh
```

Expected: `OK: <n> skill test suite(s) passed`, and exit 0 for all three.

- [ ] **Step 2: Live try with the owner, in Claude Code, then in Codex** (install the plugin from this branch in Claude Code; `scripts/install.sh --target codex brain-fog-horn` for Codex): `/fog wakeup` twice (dot, then maze, drag through it), `/fog wakeup dot still`, `/fog cards`, `/fog focus 1 then open the report` (time up, "5 more", "go"), a second focus while one runs, closing a focus pane early, `focus sound on` then a 1-minute run, `fog.py focus --check` while a focus run is running and while none is, a medium check-in then "cards", a time up left unanswered then a chat message, "motion off" then `/fog cards`, a card left flipped for 60 seconds, `/fog cleanup` stopped halfway, `/fog tiny write the status report` with "step done" and "stop steps". Record each as seen or not seen. Do not mark anything tried that the owner did not see.

- [ ] **Step 3: Update the README's "Tried" lines** from the recorded results only. Rerun `python3 -m unittest test_claims -v`.

- [ ] **Step 4: Commit**

```bash
git add docs/superpowers/trials/ plugins/brain-fog-horn/skills/brain-fog-horn/README.md
git commit -m "test(brain-fog-horn): record the live macos try"
```

- [ ] **Step 5: Stop.** Opening a pull request reaches an audience: wait for the owner's go.
