"""The optional tips: nine fixed tips, shown only when the user asks. The tool only
shows text. It runs and opens nothing, and it gives no medical advice."""

from __future__ import annotations

import textwrap

import focus
import settings

# (short name, tip, source name, source link, how strong the evidence is)
TIPS = (
    ("Start tiny",
     "Start tiny. Do the smallest first step. For example, open the file.",
     'Psychology Today, "Activation energy and the difficulty of getting started"',
     "https://www.psychologytoday.com/us/blog/aligning-for-growth/202611/"
     "activation-energy-and-the-difficulty-of-getting-started",
     "expert opinion, no trial"),
    ("Move first",
     "Move for a few minutes before you start. For example, take a short walk.",
     'Simply Psychology, "ADHD motivation"',
     "https://www.simplypsychology.org/adhd-motivation.html",
     "exercise helped ADHD traits (a review and one small trial); "
     "moving before a task is untested, not tested with this tool"),
    ("Write your next step",
     "Before you stop, write the next step in one line.",
     "Leroy and Glomb 2018",
     "https://doi.org/10.1287/orsc.2017.1184",
     "one paper with four studies, only the summary was read here"),
    ("Know your best hours",
     "Notice the hours when you focus best. Put the hardest task in those hours.",
     'Simply Psychology, "ADHD motivation"',
     "https://www.simplypsychology.org/adhd-motivation.html",
     "weak, expert opinion"),
    ("Count down from 5",
     "Before you speak, count down from 5.",
     'Simply Psychology, "ADHD in the workplace"',
     "https://www.simplypsychology.org/adhd-in-the-workplace.html",
     "weak, expert opinion"),
    ("Try steady sound",
     "Music or steady background sound helps some people. It distracts others. "
     "Try it. Drop it if it distracts you. Search for it yourself.",
     'Simply Psychology, "ADHD motivation"',
     "https://www.simplypsychology.org/adhd-motivation.html",
     "weak (three cases of listening therapy, not everyday sound)"),
    ("Short nap",
     "A short nap can help you feel more alert.",
     'A review of 11 studies, "Effects of a Short Daytime Nap on the Cognitive '
     'Performance: A Systematic Review and Meta-Analysis" (IJERPH 2021)',
     "https://pmc.ncbi.nlm.nih.gov/articles/PMC8507757/",
     "a review of 11 studies, small effect, lab studies, modest quality, "
     "naps of 15 to 90 minutes (mean 55); not tested in adults with ADHD for this"),
    ("Bright light",
     "Bright light may help you feel a little more alert in the daytime.",
     'A review of 29 studies, "Alerting effects of light in healthy individuals: '
     'a systematic review and meta-analysis" (Neural Regen Res 2022)',
     "https://pmc.ncbi.nlm.nih.gov/articles/PMC8848614",
     "a review of 29 studies, modest quality; the daytime gain was self-reported "
     "only (SMD 0.22), objective alertness showed no significant effect; "
     "not tested in adults with ADHD for this"),
    ("Caffeine",
     "Caffeine can ease afternoon sleepiness. Skip it if it is not right for you.",
     'A study of 12 sleepy drivers, Reyner and Horne, "Suppression of sleepiness '
     'in drivers: combination of caffeine with a short nap" (Psychophysiology 1997)',
     "https://pubmed.ncbi.nlm.nih.gov/9401427/",
     "one small study in a driving simulator, abstract only; "
     "not tested in adults with ADHD for this"),
)
NOT_ADVICE = "Not medical advice."
SOURCES_FILE = "SOURCES.md"  # in the skill folder: every tip with its full source


class BadNumber(ValueError):
    """The tip number is not 1 to 9. fog.py turns this into its own error."""


BAD_NUMBER = f"Tip number must be a whole number from 1 to {len(TIPS)}."


def _wrap(text: str, indent: str = "") -> list[str]:
    return textwrap.wrap(text, focus.INNER, subsequent_indent=indent,
                         break_long_words=True, break_on_hyphens=False)


def tip_lines(number: int) -> list[str]:
    """The box lines of tip `number` (1 to 9)."""
    _, text, source, link, evidence = TIPS[number - 1]
    short = source.split(",")[0]  # the full title is in SOURCES.md
    return (_wrap(text) + [""] + _wrap(f"Source: {short}", "  ") + _wrap(link)
            + _wrap(f"Evidence: {evidence}", "  ")
            + ["", f"Full source: {SOURCES_FILE}", NOT_ADVICE])


def list_lines() -> list[str]:
    rows = [f"{n}. {name}" for n, (name, *_rest) in enumerate(TIPS, 1)]
    return rows + ["", 'Say "give me a tip" for one tip.', "", NOT_ADVICE]


def next_number() -> int:
    """The next tip. The state file keeps only the number of the tip shown last."""
    def take(state: dict) -> int:
        number = state.get("tips", 0) % len(TIPS) + 1
        state["tips"] = number
        return number
    return settings.update_state(take, wait=2.0)


def command_tip(args):
    """(JSON, lines) for `fog.py tip`."""
    if args.all:
        if args.number is not None:
            raise BadNumber(BAD_NUMBER)
        return ({"tips": [{"number": n, "name": t[0]} for n, t in enumerate(TIPS, 1)]},
                focus.frame("TIPS", list_lines()))
    if args.number is None:
        number = next_number()
    else:
        text = args.number.strip()
        if not (text.isascii() and text.isdigit() and 1 <= int(text) <= len(TIPS)):
            raise BadNumber(BAD_NUMBER)
        number = int(text)
    name, text, source, link, evidence = TIPS[number - 1]
    return ({"number": number, "tip": text, "source": source, "link": link,
             "evidence": evidence}, focus.frame("TIP", tip_lines(number)))
