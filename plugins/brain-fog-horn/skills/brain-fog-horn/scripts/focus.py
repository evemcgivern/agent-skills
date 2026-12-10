"""The top 3, the pull back to number 1, the check-in and a missed time up.

The hooks (focus_hook.py) and two fog.py commands (top3, checkin) share this
module. It reads the board and the session logs. The hooks write only focus.json
and numbers.json in the data folder, and mark a missed time up in its pane file.
The two commands also write settings.json. Nothing here edits any other file,
blocks a message or changes one.

Text from the board and the logs is untrusted. It goes into a box that only the
user sees, with control characters removed. The notes for the agent hold fixed
words and board numbers (digits), never that text.
"""

from __future__ import annotations

import contextlib
import re
import textwrap
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import fogfile
import runs
import settings

TOP_MAX = 3
NEED_CHARS = 100  # of a question, in a box
SHORT_CHARS = 60  # a question this short is a small thing
ANSWER_S = 600  # a check-in answer counts only just after its box
SUGGEST_S = settings.SUGGEST_S  # so does an answer to the suggested top 3
INNER = 44  # columns of text inside a cat box
LOGS_WAIT_S = 3.0  # the whole hook is held up by this
LOCK_WAIT_S = 0.5
STALE_DAYS = 60  # a top of mind older than this is called out

# The words that answer a box, as the whole message and only just after the box.
# A message is never held back: the agent always gets it, so a word that was
# caught by mistake, such as "high" in reply to the agent, costs nothing.
YES = ("yes",)
ORDER = re.compile(r"[1-9](?:[ ,]+[1-9])*")
ENERGY = ("low", "medium", "high")
BREAK = ("break", "take a break")
IGNORE = ("ignore",)  # answers the suggested top 3
DISMISS = ("no", "skip", "ignore", "ignore it")  # closes a check-in box, silently

# The cat boxes. Plain text, the same in every terminal. Each line is at most
# INNER columns, and frame() pads them all to one width.
CAT_ONE = [
    " /\\_/\\",
    r"( -.- )  Time for a break?",
    r" > ^ <   How is your energy?",
    "(_____)  Say low, medium or high.",
    "",
    ' Leaving soon? Say "next: ..." first.',
    " Or ignore this and carry on.",
]
CAT_THREE = [
    " =^.^=  Energy check.",
    " Say low, medium or high.",
    ' Or "take a break".',
    ' Leaving soon? Say "next: ...".',
]


def even(picture: list) -> list:
    """The rows of a picture, padded to one width."""
    width = max(len(row) for row in picture)
    return [row.ljust(width) for row in picture]


CAT_BREAK = even([
    "     /\\_/\\",
    "    ( -.- )  zzz",
    r" .-(  >o<  )-.",
    r" (___________)",
]) + [
    "",
    " A short break. This seat stays warm.",
    " You can still type.",
]

TOP3_HEAD = "Your top 3 for today:"
CHANGE_LINE = '("change" to update)'
CHANGE = ("change",)
ASKS_TOP3 = ("show my top 3", "change my top 3")  # these draw the whole box
KEPT = "Okay. Your saved top 3 stays."
GO_BACK = ['Say "go back" to open it.', "Or ignore this and carry on."]
FULL_BOARD = ['Or say "where was I?" for the full board.']
MARKS = re.compile(r"[*`~#\[\]<>|]")  # stray markdown in a topic

# What the agent is told. Fixed words only: no text from a log or a file.
ADD_NOTHING = "The box is the whole reply. Add nothing."
NOTE_BOX = ("brain-fog-horn hook: a box for the user is already on screen. Do "
            "not repeat, redraw, summarize or comment on it, and write no line "
            "about the box. The box does not answer the user's message. Carry on "
            "with the user's message in full, and run any command it asks for.")
ANSWER_NOTE = ("brain-fog-horn hook: brain-fog-horn already handled this message as "
               "an answer to its {box} and showed the result. " + ADD_NOTHING +
               " If the message also answers a question you asked in this "
               "conversation, treat it as that answer. Do not ask what the "
               "message meant.")


def answer_note(box: str) -> str:
    """The note for the agent after a box took the message. Fixed words only."""
    return ANSWER_NOTE.format(box=box)


CARDS_NOTE = ('brain-fog-horn hook: the user said "cards" right after the check-in '
              "box. First load the brain-fog-horn:brain-fog-horn skill with the Skill "
              "tool, then run `cards` as the skill says. Show only the script's lines.")
MISSED_NOTE = ("brain-fog-horn hook: a line about a missed time up is already on "
               "screen. Do not repeat it. Carry on with the user's message.")


NOTE_BACK = (" If the user says to go back, run `back -- {number}` as the skill "
             "says, and show its lines.")
NOTE_BACK_NONE = (" If the user says to go back, run `board` as the skill says and"
                  " ask which item to open.")


@dataclass(frozen=True)
class Entry:
    key: str  # what fog.py numbers by: a changed item gets a new key
    topic: str
    need: str
    since: float | None
    sids: tuple  # the sessions this item is, also its copy from the other tool
    permission: bool
    project: str = ""  # the folder name of its working folder, if known


def today() -> str:
    return date.today().isoformat()


# "/bfh yes", "/fog yes", "$fog yes"
COMMAND = re.compile(
    r"^(?:/(?:brain-fog-horn:)?(?:bfh|fog)|\$(?:brain-fog-horn|bfh|fog))(?:\s+|$)", re.I)


def words(text: str) -> str:
    return COMMAND.sub("", text.strip(), count=1).strip().rstrip(".?!,;:… ").replace("’", "'").lower()


def text_of(value) -> str:
    return value.strip() if isinstance(value, str) and len(value) <= 200 else ""


def load_fog():
    """fog.py, set up for a hook: short waits."""
    import fog
    import fogfile

    fog.LOGS_WAIT_S = LOGS_WAIT_S
    fogfile.LOCK_WAIT_S = LOCK_WAIT_S
    return fog


def pending(now: float | None = None, put_off: bool = False) -> list[Entry]:
    """What waits on the user: board lines, permission prompts and the questions
    of sessions, not put off until tomorrow (unless `put_off`). Raises if the logs
    cannot be read."""
    fog = load_fog()
    now = time.time() if now is None else now
    doc = fog.read("board")
    away = set() if put_off else fog.put_off_today()
    scanned = fog.recent_within(fog.FORGET_S / 3600)
    folders = {i.session_id: fog.folder_name(i.cwd) for i in scanned}
    found = []
    for item in doc.items(fog.YOU):
        key = fog.line_key(item)
        if item.ticked or key in away:
            continue
        permission = "tool" in item.fields
        session = item.fields.get("session", "")
        found.append(Entry(key, fog.about(item),
                           fog.NEEDS_OK if permission else item.text,
                           fog.started(item), (session,) if session else (),
                           permission, folders.get(session, "")))
    waiting = fog.waiting_sessions(scanned, fog.listed_sessions(doc), fog.hidden())
    twins = fog.pairs(waiting)
    kept, _ = fog.merge_repeats(waiting)
    for info in kept:
        key = fog.session_key(info)
        if not info.needs or now - info.last_at > fog.FORGET_S or key in away:
            continue
        sids = tuple(i.session_id for i in (info, twins.get(info.session_id)) if i)
        found.append(Entry(key, info.topic, info.needs[:NEED_CHARS],
                           info.acted_at or info.last_at, sids, False,
                           fog.folder_name(info.cwd)))
    return found


def longest_first(found: list) -> list:
    """Waited longest first. An unknown time goes last."""
    return sorted(found, key=lambda e: (e.since is None, e.since or 0, e.key))


def remaining(keys: list, found: list) -> list:
    """The entries that the keys name, in the order of the keys."""
    by_key = {e.key: e for e in found + step_entries()}
    return [by_key[k] for k in keys if k in by_key]


STEP = "step:"  # the key of a row that is only a next step: no session, no number


def step_only(entry: Entry) -> bool:
    return entry.key.startswith(STEP)


def same_project(name: str) -> str:
    """The form in which two project names are compared."""
    return load_fog().sessions.project_label(name or "").casefold()


def open_steps() -> list:
    """The open "Next step:" ideas, oldest first. [] if they cannot be read."""
    fog = load_fog()
    try:
        return [i for i in fog.read("idea").items()
                if fog.is_open(i) and i.text.startswith(fog.NEXT_STEP)]
    except Exception:
        return []


def saved_at(item) -> float | None:
    """The day a next step was saved. The file keeps the date only."""
    try:
        return time.mktime(date.fromisoformat(item.fields.get("added", "")).timetuple())
    except (ValueError, OverflowError, OSError):
        return None


def age_text(entry: Entry) -> str:
    """`8 days`. A next step counts calendar days, and its first day is "today"."""
    if not entry.since:
        return ""
    if not step_only(entry):
        return load_fog().wait_text(entry.since).removeprefix("waiting ")
    days = (date.today() - date.fromtimestamp(entry.since)).days
    return "today" if days <= 0 else f"{days} day{'' if days == 1 else 's'}"


def step_entries() -> list:
    """A row for each project with an open next step, newest step first. The key is a
    hash of the project name: focus.json holds none of the user's words."""
    fog = load_fog()
    found = {}
    for item in reversed(open_steps()):
        name = fog.sessions.project_label(item.fields.get("project") or "")
        if name:
            key = STEP + fog.digest(name.casefold())
            found.setdefault(key, Entry(key, "", "", saved_at(item), (), False, name))
    return list(found.values())


def mind() -> list:
    """What the user said is top of mind, in their order."""
    return settings.load().get("top_of_mind", [])


def spaced(text: str) -> str:
    """The words of a text with one space around each, so "trail-map" is "trail map"."""
    return " " + " ".join(re.findall(r"[^\W_]+", (text or "").casefold())) + " "


def mentions(thing: str, text: str) -> bool:
    """True if `text` has all of `thing` as one phrase, or every one of its words,
    short and common words aside. A hyphenated word stays whole."""
    parts = [spaced(w) for w in thing.split()
             if len(w) > 2 and w.casefold() not in SMALL_WORDS]
    parts = [p for p in parts if p.strip()]
    whole, found = spaced(thing), spaced(text)
    return bool(whole.strip()) and (
        whole in found or bool(parts) and all(p in found for p in parts))


SMALL_WORDS = {"the", "and", "for", "with", "from", "get", "our", "out"}


def step_texts() -> dict:
    """{project: the words of its newest open next step}. Reads the ideas once."""
    skip = len(load_fog().NEXT_STEP)
    return {same_project(i.fields.get("project")): i.text[skip:]
            for i in open_steps() if i.fields.get("project")}


def entry_text(entry: Entry, steps: dict) -> str:
    step = steps.get(same_project(entry.project), "") if entry.project else ""
    return " ".join((entry.project, entry.topic, entry.need, step))


def first_match(entry: Entry, things: list, steps: dict) -> int | None:
    """The place of the first top of mind thing that the entry mentions."""
    if not things:
        return None
    text = entry_text(entry, steps)
    return next((n for n, t in enumerate(things) if mentions(t, text)), None)


def mind_lines(found: list) -> list:
    """What has nothing saved for it, and a note when the list is old."""
    cfg = settings.load()
    things = cfg.get("top_of_mind", [])
    if not things:
        return []
    fog = load_fog()
    texts = step_texts()
    saved = [entry_text(e, texts) for e in found]
    try:
        # Waiting on someone else, and put off until tomorrow, are saved too.
        saved += [f"{fog.about(i)} {i.fields.get('who', '')} {i.text}"
                  for i in fog.read("board").items()
                  if i.section in (fog.YOU, fog.OTHERS) and not i.ticked]
        if fog.put_off_today():
            saved += [entry_text(e, texts) for e in pending(put_off=True)]
        saved += [f"{i.fields.get('project') or ''} {i.text}"
                  for i in fog.read("idea").items() if fog.is_open(i)]
    except Exception:
        return []  # not known, so do not say "nothing"
    lines = [clip(t, INNER - len(": nothing saved yet")) + ": nothing saved yet"
             for t in things if not any(mentions(t, text) for text in saved)]
    try:
        days = (date.today() - date.fromisoformat(cfg.get("top_of_mind_day", ""))).days
    except ValueError:
        days = 0
    if days > STALE_DAYS:
        lines.append(f"Your top of mind is {days} days old.")
    return lines


def suggestion(found: list) -> tuple:
    """(shown, bumped). What mentions something top of mind goes first. Then projects
    with a next step, one row each, with their longest-waiting item if they have one
    (one that is top of mind first). The rest fill by longest waiting. Bumped:
    what waited longest (the first 3) and is not shown."""
    waited = longest_first(found)
    steps = step_entries()
    things = mind()
    texts = step_texts() if things else {}

    def rank(entry):
        place = first_match(entry, things, texts)
        return len(things) if place is None else place

    shown = [next(iter(sorted((e for e in waited
                               if same_project(e.project) == same_project(s.project)),
                              key=rank)), s) for s in steps]
    stepped = {same_project(s.project) for s in steps}
    shown += [e for e in waited if same_project(e.project) not in stepped]
    shown = sorted(shown, key=rank)[:TOP_MAX]  # a stable sort: ties keep their order
    keys = {e.key for e in shown}
    return shown, [e for e in waited[:TOP_MAX] if e.key not in keys]


def number_all(shown: list) -> dict:
    """{key: board number} for what is shown. Empty if numbers cannot be saved:
    a number that is not on file must not show."""
    fog = load_fog()
    settings.stopped()
    return fog.assign_numbers([e.key for e in shown if not step_only(e)]) or {}


def clip(text: str, room: int) -> str:
    """A topic that fits `room` columns: no markdown marks, cut on a word with an
    ellipsis. A single word that is too long is cut, as there is no other way."""
    fog = load_fog()
    text = " ".join(MARKS.sub(" ", fog.plain(text)).split()) or "no topic"
    if fog.text_width(text) <= room:
        return text
    kept = ""
    for word in text.split(" "):
        more = f"{kept} {word}".strip()
        if fog.text_width(more) + 1 > room:
            break
        kept = more
    if not kept:
        for cluster in fog.clusters(text.split(" ")[0]):
            if fog.text_width(kept + cluster) + 1 > room:
                break
            kept += cluster
    return kept + "…"


def clean(text: str) -> str:
    """Plain words from a log or a board file: no marks, one space between words."""
    return " ".join(MARKS.sub(" ", load_fog().plain(text or "")).split())


def row_room(place: int, entry: Entry, numbers: dict, always: bool = False) -> tuple:
    """(head, tail, room) of one row: the columns left for its label."""
    fog = load_fog()
    number = numbers.get(entry.key)
    head = f"{place}. " + (f"(board {number}) "
                           if number and (always or number != place) else "")
    age = age_text(entry)
    tail = f"  ({age})" if age else ""
    return head, tail, INNER - fog.text_width(head) - fog.text_width(tail)


def labels(shown: list, numbers: dict | None = None, always: bool = False) -> list:
    """What each row calls its item: the project (the folder name), else the topic,
    else "Untitled". Two items of one project get a short word from their topics."""
    numbers = numbers or {}
    rooms = [row_room(place, e, numbers, always)[2] for place, e in enumerate(shown, 1)]
    return load_fog().label_names([(e.project, e.topic) for e in shown], rooms, clean)


def item_row(place: int, entry: Entry, numbers: dict, label: str | None = None,
             always: bool = False) -> str:
    """One row: `N. Project  (8 days)`. The board number shows if it is not N, or
    `always`."""
    head, tail, room = row_room(place, entry, numbers, always)
    if label is None:
        label = load_fog().label_names([(entry.project, entry.topic)], [room], clean)[0]
    return head + clip(label, max(room, 1)) + tail


def action_lines(count: int) -> list[str]:
    """What to say, first in the box."""
    if count < 2:
        return ['Say "yes" to keep this.', 'Or "ignore".']
    order = " ".join(str(n) for n in [2, 1] + list(range(3, count + 1)))
    return ['Say "yes" to keep these.', f"Or type an order, like {order}.", 'Or "ignore".']


BUMPED_HEAD = "Still here, bumped by your next steps:"
MOVED_HEAD = "Still here, moved down:"


def bumped_lines(bumped: list, numbers: dict) -> list:
    """`- (board 2) photo-sync - login  (6 days)` for each, under a heading."""
    if not bumped:
        return []
    fog = load_fog()
    parts = []
    for entry in bumped:
        number = numbers.get(entry.key)
        head = "- " + (f"(board {number}) " if number else "")
        _, tail, _ = row_room(1, entry, {})
        parts.append((head, tail, INNER - fog.text_width(head) - fog.text_width(tail)))
    names = fog.label_names([(e.project, e.topic) for e in bumped],
                            [room for _, _, room in parts], clean)
    return ["", MOVED_HEAD if mind() else BUMPED_HEAD] + [head + clip(name, max(room, 1)) + tail
                                for (head, tail, room), name in zip(parts, names)]


def top_lines(shown: list, numbers: dict, head: list | None = None,
              bumped: list = (), found: list | None = None) -> list[str]:
    """The lines of a top 3 box. With no `head` it is a suggestion: the action first,
    then the items, what was bumped and how to use a board number."""
    always = bool(bumped) or any(step_only(e) for e in shown)
    names = labels(shown, numbers, always)
    items, visible = [], []
    things = mind()
    texts = step_texts() if things else {}
    for n, e in enumerate(shown, 1):
        items.append(item_row(n, e, numbers, names[n - 1], always))
        if row_room(n, e, numbers, always)[0].endswith(") "):
            visible.append(numbers[e.key])
        items += next_step(e.project, 1, "   ")
        place = first_match(e, things, texts)
        if place is not None:
            lead = "   Top of mind: "
            items.append(lead + clip(things[place], INNER - len(lead)))
    notes = mind_lines(pending() if found is None else found)
    if notes:
        items += [""] + notes
    if not head:
        items += bumped_lines(bumped, numbers)
        visible += [numbers[e.key] for e in bumped if numbers.get(e.key)]
        if visible:
            items.append(f'"done {visible[0]}" uses the board number.')
    return (head if head else action_lines(len(shown))) + [""] + items + [""] + (
        idea_line()) + FULL_BOARD


def newest_step(project: str):
    """The newest open "Next step:" idea saved for this project, else None."""
    if not project:
        return None
    # The home folder is "Home" in a row. A step saved before that was kept under
    # the account name. Both name the same project.
    found = [i for i in open_steps()
             if same_project(i.fields.get("project")) == same_project(project)]
    return found[-1] if found else None


def cut_rows(text: str, rows: int, width: int = INNER, indent: str = "") -> list:
    """The text in at most `rows` lines of `width` columns. A cut ends in "…"."""
    wrapped = textwrap.wrap(text, width - len(indent), subsequent_indent="  ",
                            break_long_words=True, break_on_hyphens=False)
    lines = [indent + line for line in wrapped[:rows]]
    if len(wrapped) > rows:
        lines[-1] = lines[-1][:width - 1].rstrip(" ,;:.") + "…"
    return lines


def next_step(project: str, rows: int = 3, indent: str = "") -> list:
    """Box lines for the newest open "Next step:" idea saved for this project, else [].
    At most `rows` lines. A cut ends in "…"."""
    found = newest_step(project)
    return cut_rows(load_fog().plain(found.text), rows, INNER, indent) if found else []


SAVED_HEAD = "Your next step is saved:"


def saved_today(project: str) -> list:
    """The leaving box lines when this project's newest open next step was saved
    today: a short line, then the step in quotes (at most 3 rows). Else []."""
    found = newest_step(project)
    if not found or found.fields.get("added", "")[:10] != today():
        return []
    fog = load_fog()
    words = fog.plain(found.text)[len(fog.NEXT_STEP):].strip()
    return [SAVED_HEAD] + cut_rows(f"\u201c{words}\u201d", 3, INNER, " ")


def idea_line() -> list:
    """`Ideas: 3 open`, a count only, or nothing if there are none or they cannot be
    read."""
    fog = load_fog()
    try:
        count = sum(1 for item in fog.read("idea").items() if fog.is_idea(item))
    except Exception:
        return []
    if not count:
        return []
    return [f"Ideas: {count} idea open" if count == 1 else f"Ideas: {count} open"]


def draw(title: str, lines: list) -> list[str]:
    return load_fog().box([(title, lines)])


def frame(title: str, lines: list) -> list[str]:
    """A double-line box. Nothing is wrapped, and every row has the same width. A
    line that is too wide is refused. Callers clean any text from a log first."""
    head = f"╔═ {title} "
    rows = [head + "═" * (INNER + 4 - len(head) - 1) + "╗"]
    fog = load_fog()
    for line in lines:
        room = INNER - fog.text_width(line)
        if room < 0:
            raise ValueError(f"line is too long: {line!r}")
        rows.append(f"║ {line}{' ' * room} ║")
    return rows + ["╚" + "═" * (INNER + 2) + "╝"]


def todays_keys(state: dict) -> list | None:
    """The keys of the top 3 set today, else None."""
    top = state.get("top3")
    return top["keys"] if top and top["day"] == today() else None


def top_answer(reply: str, count: int):
    """("saved", positions), ("ignored", []) or None. A position is 0, 1 or 2."""
    if reply in YES:
        return "saved", list(range(count))
    if reply in IGNORE:
        return "ignored", []
    if ORDER.fullmatch(reply):
        order = [int(n) for n in re.findall(r"\d", reply)]
        if sorted(order) == list(range(1, count + 1)):
            return "saved", [n - 1 for n in order]
    return None


def tell(event: str, lines: list, notes: list) -> dict | None:
    out: dict = {}
    if lines:
        out["systemMessage"] = "brain-fog-horn:\n" + "\n".join(lines)
    if notes:
        out["hookSpecificOutput"] = {"hookEventName": event,
                                     "additionalContext": " ".join(notes)}
    return out or None


def keep_suggestion(sid: str, shown: list, now: float, mode: str = "") -> None:
    """Save what the user will answer for, before it is shown. One slot per
    session, so a second session start does not take the first one's. `mode` is
    "saved" for the saved box (the word "change" answers it) or "change" for a
    new suggestion that replaces the saved list only if it is accepted."""
    slot = {"at": now, "keys": [e.key for e in shown]}
    if mode:
        slot["mode"] = mode
    settings.update_state(lambda state: state.setdefault("suggest", {}).__setitem__(
        sid, slot))


# The session start hook.

def on_start(data: dict, now: float | None = None) -> dict | None:
    """Show the top 3 for today, or suggest one and wait for an answer."""
    now = time.time() if now is None else now
    # Only a new session. A resumed, forked, cleared or compacted one is not new,
    # and the user's first message in it must stay theirs.
    if not settings.load()["top3"] or data.get("source") != "startup":
        return None
    sid = text_of(data.get("session_id"))
    keys = todays_keys(settings.read_state())
    if keys is not None and not keys:
        return None  # the user said "ignore" today
    found = pending(now)
    head, bumped = None, []
    if keys is not None:
        shown, head = remaining(keys, found), [TOP3_HEAD, CHANGE_LINE]
        if shown and sid:
            keep_suggestion(sid, shown, now, "saved")
    else:
        shown, bumped = suggestion(found)
        if shown and sid:
            # Save what the user will answer for, before it is shown.
            keep_suggestion(sid, shown, now)
        else:
            shown = []
    if not shown:
        return None
    numbers = number_all(shown + bumped)
    # This session has just seen its top 3: no pull-back box on its first message.
    # The check-in waits a full interval, so two boxes never ask at once.
    def seen(state):
        if sid:
            state.setdefault("seen", {})[sid] = now
        hold_checkin(state, now)

    settings.update_state(seen)
    return tell("SessionStart", frame("TOP 3", top_lines(shown, numbers, head, bumped, found)),
                [NOTE_BOX])


# The message hook.

def hold_checkin(state: dict, now: float) -> None:
    """Start the check-in interval again. A box already asked keeps its answer."""
    check = state.get("checkin") or {"sid": "", "at": 0.0}
    state["checkin"] = dict(check, last=now)


def any_pane() -> bool:
    """A cheap look: is there any pane file at all?"""
    try:
        return any(fogfile.data_dir(create=False).glob("pane-*.json"))
    except Exception:
        return False


def missed_line(pane: runs.Pane) -> str:
    """The line for a time up that was not answered in its pane."""
    at = time.localtime(pane.timeup_at)
    clock = f"{at.tm_hour % 12 or 12}:{at.tm_min:02d}"
    if pane.kind == "check":
        return f"Time was up at {clock}. 10 minutes in. Where are you?"
    return f"Time was up at {clock}. Next: {clean(pane.then)}"


def take_missed(now: float) -> str:
    """The missed line, once, else "". A failure must not lose the other boxes."""
    if not any_pane():
        return ""
    try:
        load_fog()  # short lock waits
        pane = runs.take_missed_time_up(now)
        return missed_line(pane) if pane else ""
    except Exception:
        return ""


def wanted(state: dict, cfg: dict, sid: str, now: float) -> bool:
    """False if nothing here can apply to this message: no file is written."""
    check = state.get("checkin", {})
    suggest = state.get("suggest", {})
    minutes = cfg["checkin_minutes"]
    return bool((sid in suggest) or check.get("sid") == sid
                or check.get("offer") == sid
                or (cfg["top3"] and sid not in state.get("seen", {}))
                or (minutes and (not check.get("last")
                                 or now - check["last"] >= minutes * 60))
                or any_pane())


def decide(state: dict, cfg: dict, sid: str, reply: str, now: float) -> dict:
    """Change the state for one message, and say what to show. It runs under
    the lock, so two sessions cannot both show the same box."""
    plan: dict = {}
    slots = state.get("suggest", {})
    suggest = slots.pop(sid, None)  # a box is answered once, by its own session
    if not slots:
        state.pop("suggest", None)
    mode = suggest.get("mode") if suggest else None
    if suggest and now - suggest["at"] <= SUGGEST_S:
        if mode == "saved":
            if reply in CHANGE:
                plan["change"] = True
        else:
            answer = top_answer(reply, len(suggest["keys"]))
            if answer and answer[0] == "ignored" and mode == "change":
                plan["top3"] = ("kept", todays_keys(state) or [])
            elif answer:
                kind, order = answer
                keys = [suggest["keys"][i] for i in order]
                state["top3"] = {"day": today(), "keys": keys}
                plan["top3"] = (kind, keys)
    if cfg["top3"] and sid not in state.setdefault("seen", {}):
        state["seen"][sid] = now
        if "top3" not in plan and "change" not in plan and reply not in ASKS_TOP3:
            plan["first"] = todays_keys(state)
    # A top 3 box asks a question on this message: the check-in waits.
    if plan.get("change") or (cfg["top3"] and reply in ASKS_TOP3):
        hold_checkin(state, now)
    check = dict(state.get("checkin") or {"last": 0.0, "sid": "", "at": 0.0})
    # An energy answer offers a break, and "medium" offers cards too. Either word
    # is taken once, on the very next message of that session, and only for
    # ANSWER_S seconds.
    offered = False
    if check.get("offer") == sid:  # another session's message leaves it alone
        offered = now - check.get("offer_at", 0.0) <= ANSWER_S
        check.pop("offer"), check.pop("offer_at", None)
        if check.pop("offer_cards", False) and offered and reply == "cards":
            plan["cards"] = True
    if check["sid"] == sid:
        # "no", "skip" and "ignore" only close the box: nothing is shown or told.
        # Which session closed it and when is noted, for another plugin's hook.
        if reply in DISMISS and now - check["at"] <= ANSWER_S:
            check["closed"], check["closed_at"] = sid, now
        if now - check["at"] <= ANSWER_S and (reply in ENERGY or reply in BREAK):
            plan["energy"] = "break" if reply in BREAK else reply
            check["last"] = now
            if reply in ENERGY:
                check["offer"], check["offer_at"] = sid, now
                check.pop("offer_cards", None)  # also one made for another session
                if reply == "medium":
                    check["offer_cards"] = True
        check["sid"], check["at"] = "", 0.0  # a box is answered only once
    elif offered and reply in BREAK:
        plan["energy"] = "break"
    minutes = cfg["checkin_minutes"]
    if minutes and "energy" not in plan and "cards" not in plan:
        if not check["last"]:
            check["last"] = now  # the clock starts at the first message
        elif now - check["last"] >= minutes * 60:
            check.update(last=now, sid=sid, at=now)
            plan["due"] = 1 if state.get("cats", 0) % 2 == 0 else 3  # which cat
            state["cats"] = state.get("cats", 0) + 1  # a counter, no text
    state["checkin"] = check
    return plan


def drop_checkin(state: dict, due: int | None, now: float) -> None:
    """A pull-back box is on this message: the check-in waits. One that `decide` has
    just asked for is taken back, and its cat keeps its turn."""
    hold_checkin(state, now)
    if due:
        state["checkin"].update(sid="", at=0.0)
        state["cats"] = max(state.get("cats", 0) - 1, 0)


def small_thing(found: list) -> Entry | None:
    """One small thing to do: a waiting permission prompt first, else the newest
    short question."""
    prompts = longest_first([e for e in found if e.permission])
    if prompts:
        return prompts[0]
    short = [e for e in found if len(e.need) <= SHORT_CHARS]
    return max(short, key=lambda e: e.since or 0, default=None)


# Pictures for the reply to an energy answer. They are decoration only: they do
# not move and nothing is timed.
CLOCK = even([
    r"     .-----.",
    r"   .'  12   '.",
    r"  /     |     \ ",
    r" | 9    +--  3 |",
    r"  \           /",
    r"   '.   6   .'",
    r"     '-----'",
])
SUN = [
    "    \\ | /",
    "   -- O --",
    "    / | \\",
]
BREAK_MAY_HELP = 'A short break may help. Say "take a break".'
LOOK_AWAY = ["Look away from the screen for", "15 to 30 seconds.", "Then carry on."]


CARDS_LINE = 'Or say "cards".'
ITEM_ROWS = 2


def item_lines(entry: Entry) -> list:
    """`Board 6: the question`, cut to fit the box: at most ITEM_ROWS rows, the
    second indented. No project label, except on a permission prompt, whose words
    ("needs your OK") say nothing without it."""
    number = number_all([entry]).get(entry.key)
    need = clean(entry.need) or "no question"
    text = f"{entry.topic}: {need}" if entry.permission and entry.topic else need
    wrapped = textwrap.wrap(f"{f'Board {number}: ' if number else ''}{text}", INNER,
                            subsequent_indent="   ", break_long_words=True,
                            break_on_hyphens=False)
    lines = wrapped[:ITEM_ROWS]
    if len(wrapped) > ITEM_ROWS:
        lines[-1] = lines[-1][:INNER - 1].rstrip(" ,;:.") + "…"
    return lines


def energy_reply(answer: str, now: float) -> list[str]:
    """The lines of the reply to a check-in answer. Each is at most INNER columns."""
    if answer == "medium":
        return LOOK_AWAY + ["", CARDS_LINE]
    try:
        found = pending(now)
        thing = small_thing(found) if answer == "low" else (
            longest_first(found)[0] if found else None)
    except Exception:
        thing = None
    if answer == "low":
        lines = CLOCK + ["", BREAK_MAY_HELP]
        if thing:
            lines += ["", "One small thing is waiting:"] + item_lines(thing)
        return lines
    if not thing:
        return SUN + ["", "Good energy."]
    return SUN + ["", "Good energy. Your longest-waiting item is:"] + item_lines(
        thing) + ["", "Or pick your own."]


def on_prompt(data: dict, now: float | None = None) -> dict | None:
    """Answer a box that was just shown, pull back to number 1 on the first
    message of a session, ask for a check-in when it is due, and say once that a
    time up was missed."""
    now = time.time() if now is None else now
    sid, prompt = text_of(data.get("session_id")), data.get("prompt")
    if not sid or not isinstance(prompt, str):
        return None
    cfg = settings.load()
    reply = words(prompt)
    asks = cfg["top3"] and cfg["checkin_minutes"] and reply in ASKS_TOP3
    if not asks and not wanted(settings.read_state(), cfg, sid, now):
        return None
    plan = settings.update_state(lambda state: decide(state, cfg, sid, reply, now))
    boxes, notes = [], []
    if plan.get("change"):
        try:
            found = pending(now)
            shown, bumped = suggestion(found)
        except Exception:
            found, shown, bumped = [], [], []
        if shown:
            keep_suggestion(sid, shown, now, "change")
            boxes += frame("TOP 3", top_lines(shown, number_all(shown + bumped),
                                              bumped=bumped, found=found))
        else:
            boxes += frame("TOP 3", ["Nothing is waiting."])
        notes.append(answer_note("top 3 box"))
    elif "top3" in plan:
        kind, keys = plan["top3"]
        if kind == "kept":
            boxes += frame("TOP 3", [KEPT])
        elif kind == "ignored":
            boxes += frame("TOP 3", ["Okay. No top 3 today."])
        else:
            try:
                found = pending(now)
                shown = remaining(keys, found)
            except Exception:
                found, shown = [], []
            lines = (top_lines(shown, number_all(shown), ["Saved. " + TOP3_HEAD],
                               found=found)
                     if shown else ["Saved.", "(nothing is waiting)"])
            boxes += frame("TOP 3", lines)
        notes.append(answer_note("top 3 box"))
    elif plan.get("first"):
        try:
            shown = remaining(plan["first"], pending(now))
        except Exception:
            shown = []
        if shown and sid not in shown[0].sids:
            due = plan.pop("due", None)
            settings.update_state(lambda state: drop_checkin(state, due, now))
            numbers = number_all(shown[:1])
            number = numbers.get(shown[0].key)
            alone = step_only(shown[0])  # no session to go back to
            boxes += frame("TOP 3", ["Your #1 is:", item_row(1, shown[0], numbers)]
                           + next_step(shown[0].project)
                           + ["", *GO_BACK[alone:]])
            notes.append(NOTE_BOX + ("" if alone else NOTE_BACK.format(number=number)
                                     if number else NOTE_BACK_NONE))
    if "energy" in plan:
        answer = plan["energy"]
        if answer == "break":
            boxes += frame("BREAK TIME", CAT_BREAK)
        else:
            boxes += frame("CHECK-IN", energy_reply(answer, now))
        notes.append(answer_note("check-in box"))
    elif plan.get("due"):
        boxes += frame("CHECK-IN", CAT_ONE if plan["due"] == 1 else CAT_THREE)
        notes.append(NOTE_BOX)
    if plan.get("cards"):
        notes.append(CARDS_NOTE)
    # Taken last, so that a slow or failed step above does not use it up.
    if missed := take_missed(now):
        boxes.insert(0, missed)
        notes.insert(0, MISSED_NOTE)
    return tell("UserPromptSubmit", boxes, list(dict.fromkeys(notes)))


# The commands of fog.py.

def reset_clock(now: float | None = None) -> None:
    now = time.time() if now is None else now
    settings.update_state(lambda state: state.__setitem__(
        "checkin", {"last": now, "sid": "", "at": 0.0}), wait=2.0)


def item_json(place: int, entry: Entry, numbers: dict) -> dict:
    fog = load_fog()
    found = {"position": place, "topic": entry.topic, "text": entry.need,
             "permission": entry.permission}
    if numbers.get(entry.key):
        found["number"] = numbers[entry.key]
    if step_only(entry):
        found["saved"] = age_text(entry)
    elif entry.since:
        found["waiting"] = fog.wait_text(entry.since)
    return found


CLI_SLOT = "command"  # the suggestion that `fog.py top3` showed


def CLI_SLOT_KEYS() -> list:
    slot = settings.read_state().get("suggest", {}).get(CLI_SLOT)
    fresh = slot and time.time() - slot["at"] <= SUGGEST_S
    return slot["keys"] if fresh else []


def command_top3(args):
    """(JSON, lines) for `fog.py top3`."""
    fog = load_fog()
    fogfile = fog.fogfile
    fogfile.LOCK_WAIT_S = 5.0
    if args.off or args.on:
        settings.save(top3=bool(args.on))
        if args.off:
            return {"top3": False}, [
                'Top 3 is off. Say "turn on my top 3" to bring it back.']
        return {"top3": True}, ['Top 3 is on. Say "show my top 3" to see it.']
    if not settings.load()["top3"]:
        return {"top3": False, "items": []}, [
            'Top 3 is off. Say "turn on my top 3" to use it.']
    found = pending()
    keys = todays_keys(settings.read_state())
    choosing = args.yes or args.ignore or args.order is not None
    if not choosing:  # this box asks a question: the check-in waits
        # The box still shows if focus.json cannot be written.
        with contextlib.suppress(fogfile.SaveError):
            settings.update_state(lambda state: hold_checkin(state, time.time()),
                                  wait=2.0)
    if args.change:
        shown, bumped = suggestion(found)
        if not shown:
            return {"top3": True, "items": []}, frame(
                "TOP 3", ["Nothing is waiting."] + mind_lines(found))
        keep_suggestion(CLI_SLOT, shown, time.time(), "change")
        numbers = number_all(shown + bumped)
        return ({"top3": True, "suggested": True,
                 "items": [item_json(n, e, numbers) for n, e in enumerate(shown, 1)]},
                frame("TOP 3", top_lines(shown, numbers, bumped=bumped, found=found)))
    if choosing:
        slot = settings.read_state().get("suggest", {}).get(CLI_SLOT) or {}
        if args.ignore and slot.get("mode") == "change":
            # A change that is ignored leaves the saved top 3 as it was.
            settings.update_state(lambda state: state.get("suggest", {}).pop(
                CLI_SLOT, None), wait=2.0)
            return {"top3": True, "kept": True}, frame("TOP 3", [KEPT])
        if args.ignore:
            kind, chosen = "ignored", []
        else:
            # Save the list that `top3` showed, never a new one: things may have
            # changed since, and the user answered for what they saw.
            shown = remaining(CLI_SLOT_KEYS(), found)
            answer = top_answer("yes" if args.yes else words(args.order), len(shown))
            if not shown:
                raise fog.Refused('Not saved: no suggested list is waiting. Say "show'
                                  ' my top 3" first, then answer.')
            if not answer:
                raise fog.Refused(
                    f"Not saved: give the order of the {len(shown)} suggested items,"
                    f" such as {','.join(str(n) for n in range(1, len(shown) + 1))}.")
            kind, order = answer
            chosen = [shown[i].key for i in order]
        settings.update_state(lambda state: (
            state.__setitem__("top3", {"day": today(), "keys": chosen}),
            state.get("suggest", {}).pop(CLI_SLOT, None)), wait=2.0)
        keys = chosen
        if kind == "ignored":
            return {"top3": True, "items": []}, frame("TOP 3", ["Okay. No top 3 today."])
    if keys is not None and not keys:
        return {"top3": True, "items": []}, frame("TOP 3", [
            "You chose no top 3 today.", 'Say "show my top 3" tomorrow.'])
    suggested = keys is None
    shown, bumped = suggestion(found) if suggested else (remaining(keys, found), [])
    if suggested and shown:
        keep_suggestion(CLI_SLOT, shown, time.time())
    if not shown:
        return {"top3": True, "items": []}, frame(
            "TOP 3", ["Nothing is waiting."] + mind_lines(found))
    numbers = number_all(shown + bumped)
    result = {"top3": True, "suggested": suggested,
              "items": [item_json(n, e, numbers) for n, e in enumerate(shown, 1)]}
    return result, frame("TOP 3", top_lines(
        shown, numbers, None if suggested else [TOP3_HEAD, CHANGE_LINE], bumped, found))


def command_mind(args):
    """(JSON, lines) for `fog.py top-of-mind`."""
    fog = load_fog()
    fog.fogfile.LOCK_WAIT_S = 5.0
    if args.off:
        settings.save(top_of_mind=[], top_of_mind_day="")
        return {"top_of_mind": []}, ["Top of mind is cleared."]
    if args.text is None:
        things = mind()
        if not things:
            return {"top_of_mind": []}, [
                'No top of mind is set. Say "top of mind: ..." with up to 3 things.']
        return {"top_of_mind": things}, ["Top of mind:"] + [f"- {t}" for t in things]
    parts = re.split(r"[,;\n]", args.text)
    things = [t for t in (" ".join(fog.plain(p).split()) for p in parts) if t]
    if not 0 < len(things) <= settings.MIND_MAX or any(
            len(t) > settings.MIND_CHARS for t in things):
        raise fog.Refused(f"Not saved: give 1 to {settings.MIND_MAX} things, split by "
                          f"commas, each {settings.MIND_CHARS} characters at most.")
    settings.save(top_of_mind=things, top_of_mind_day=today())
    return {"top_of_mind": things}, [
        "Saved. Top of mind:", *[f"- {t}" for t in things],
        'Say "change my top 3" to use it today.']


def command_checkin(args):
    """(JSON, lines) for `fog.py checkin`."""
    fog = load_fog()
    fog.fogfile.LOCK_WAIT_S = 5.0
    if args.off:
        settings.save(checkin_minutes=0)
        return {"checkin_minutes": 0}, ["Check-ins are off."]
    if args.minutes is not None:
        if not settings.minutes_ok(args.minutes):
            raise fog.Refused(f"Not saved: pick from {settings.MIN_MINUTES} to "
                              f"{settings.MAX_MINUTES} minutes.")
        reset_clock()  # first: if focus.json cannot be written, nothing is saved
        settings.save(checkin_minutes=args.minutes)
        return ({"checkin_minutes": args.minutes},
                [f"Check-ins are on: every {args.minutes} minutes. The first one "
                 "comes with your first message after that."])
    minutes = settings.load()["checkin_minutes"]
    if not minutes:
        return {"checkin_minutes": 0}, [
            'Check-ins are off. Say "check in every 45 minutes" to turn them on.']
    return {"checkin_minutes": minutes}, [
        f"Check-ins are on: every {minutes} minutes."]
