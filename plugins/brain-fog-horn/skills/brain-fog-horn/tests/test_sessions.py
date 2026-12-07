import builtins
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

import sessions  # noqa: E402

FIXTURES = HERE / "fixtures"
# Two minutes after the newest fixture record.
NOW = datetime(2026, 12, 5, 10, 4, tzinfo=timezone.utc).timestamp()
BROKEN = "could not read (format may have changed)"


def records(tool, name):
    text = (FIXTURES / tool / f"{name}.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.roots = {"claude": self.tmp / "claude", "codex": self.tmp / "codex"}

    def put(self, tool, name, content, mtime=NOW):
        """Write a log where the tool keeps it. `content` is records or bytes."""
        folder = self.roots[tool] / ("-work-proj" if tool == "claude" else "2026/12/05")
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{name}.jsonl"
        if not isinstance(content, bytes):
            content = "".join(json.dumps(r) + "\n" for r in content).encode("utf-8")
        path.write_bytes(content)
        os.utime(path, (mtime, mtime))
        return path

    def scan(self, **kw):
        return sessions.scan_sessions(self.roots, now=kw.pop("now", NOW), **kw)

    def one(self, tool, content):
        self.put(tool, "log", content)
        [info] = self.scan()
        return info


class ReadTests(Base):
    def test_claude_fixture_reads_topic_cwd_and_last_reply(self):
        info = self.one("claude", records("claude", "finished"))
        self.assertEqual(
            (info.tool, info.session_id, info.cwd, info.topic, info.state, info.readable),
            ("claude", "claude-sess-1", "/work/atlas", "Release notes", "waiting-you", True))
        self.assertEqual(info.last_assistant,
                         "The draft is ready. Should I add the fixes list?")
        self.assertEqual(info.needs, "Should I add the fixes list?")
        self.assertEqual(info.last_at, NOW - 120)
        self.assertFalse(info.may_be_stale)

    def test_claude_uses_newest_cwd_and_title(self):
        log = records("claude", "finished")
        log[1]["cwd"] = "/work/atlas/docs"
        log[2].pop("cwd")
        log.append({"type": "ai-title", "aiTitle": "Newer title"})
        info = self.one("claude", log)
        self.assertEqual((info.cwd, info.topic), ("/work/atlas/docs", "Newer title"))

    def test_claude_without_title_or_reply_is_readable(self):
        info = self.one("claude", records("claude", "finished")[:1])
        self.assertEqual((info.topic, info.last_assistant, info.state, info.readable),
                         ("atlas", "", "working", True))

    def test_codex_fixture_reads_topic_cwd_and_last_reply(self):
        info = self.one("codex", records("codex", "finished"))
        self.assertEqual(
            (info.tool, info.session_id, info.cwd, info.state, info.readable),
            ("codex", "codex-sess-1", "/work/harbor", "waiting-you", True))
        self.assertEqual(info.topic,
                         "Plan the harbor map colour update and list every screen…")
        self.assertEqual(info.last_assistant, "Here is the plan. Approve the plan?")
        self.assertEqual(info.needs, "Approve the plan?")

    def test_codex_topic_falls_back_to_folder_name(self):
        log = records("codex", "finished")
        del log[4]
        self.assertEqual(self.one("codex", log).topic, "harbor")

    def test_codex_subagent_skipped_and_missing_source_kept(self):
        log = records("codex", "finished")
        log[0]["payload"]["thread_source"] = "subagent"
        self.put("codex", "sub", log)
        self.assertEqual(self.scan(), [])
        del log[0]["payload"]["thread_source"]
        self.assertEqual(len([self.one("codex", log)]), 1)

    def test_running_turn_is_working(self):
        self.put("codex", "a", records("codex", "running"))
        self.put("claude", "b", records("claude", "tool_running"))
        self.assertEqual([i.state for i in self.scan()], ["working", "working"])

    def test_codex_aborted_turn_is_idle(self):
        log = records("codex", "running")
        log.append({"type": "event_msg", "payload": {"type": "turn_aborted"}})
        self.assertEqual(self.one("codex", log).state, "idle")

    def test_needs_you_line_wins_over_question(self):
        log = records("claude", "finished")
        log[1]["message"]["content"][0]["text"] = (
            "Done.\n**Needs you:** click Finish\nShall I carry on?")
        self.assertEqual(self.one("claude", log).needs, "click Finish")

    def test_needs_is_empty_or_cut(self):
        self.assertEqual(sessions._needs("All done."), "")
        self.assertEqual(sessions._needs("See a.py?x=1 for it."), "")
        self.assertEqual(sessions._needs("Needs you: " + "x" * 200), "x" * 119 + "…")

    def test_stray_and_wrapping_backticks_are_dropped(self):
        shown = {
            "`\U0001f7e1 Your turn: merge it?`": "\U0001f7e1 Your turn: merge it?",
            "`\U0001f7e1 Your turn: tests pass. Merge it?`": "Merge it?",
            "Needs you: ``pick a color``": "pick a color",
            "Needs you: run `make": "run make",
            "Needs you: run `make` now": "run `make` now",
            "Needs you: `red` or `blue`": "`red` or `blue`",
            "Needs you: `" + "x" * 200 + "`": "x" * 118 + "…",
        }
        for reply, needs in shown.items():
            self.assertEqual(sessions._needs(reply), needs, reply)
        log = records("claude", "finished")
        log[3]["aiTitle"] = "`Paint the shed`"
        self.assertEqual(self.one("claude", log).topic, "Paint the shed")

    def test_control_characters_are_removed(self):
        log = records("claude", "finished")
        log[3]["aiTitle"] = "Red\x1b[31m\ntitle"
        self.assertEqual(self.one("claude", log).topic, "Red [31m title")

    def test_stale_after_two_hours(self):
        self.put("claude", "log", records("claude", "finished"))
        last = NOW - 120
        for age, stale in ((7200, False), (7260, True)):
            [info] = self.scan(now=last + age)
            self.assertIs(info.may_be_stale, stale)

    def test_unknown_record_types_ignored(self):
        for tool in ("claude", "codex"):
            log = records(tool, "finished")
            plain = self.put(tool, "plain", log)
            extra = {"type": "future_thing", "payload": {"type": "future_thing"}, "x": [1]}
            odd = self.put(tool, "odd", log[:2] + [extra] + log[2:] + [extra])
            read = sessions.read_claude if tool == "claude" else sessions.read_codex
            self.assertEqual(read(odd, now=NOW), read(plain, now=NOW))

    def test_broken_log_listed_not_fatal(self):
        for tool in ("claude", "codex"):
            text = (FIXTURES / tool / "finished.jsonl").read_text(encoding="utf-8")
            for old in ("sessionId", "cwd", "content"):
                text = text.replace(f'"{old}"', f'"{old}_v2"')
            self.put(tool, "broken", text.encode("utf-8"), mtime=NOW)
            self.put(tool, "good", records(tool, "finished"), mtime=NOW - 60)
        found = self.scan()
        self.assertEqual(sorted(i.readable for i in found), [False, False, True, True])
        for info in found:
            if not info.readable:
                self.assertEqual((info.needs, info.state), (BROKEN, "idle"))
                self.assertIn(info.topic, ("-work-proj", "05", "harbor"))

    def test_odd_shapes_are_not_fatal(self):
        for number, junk in enumerate((b"", b"[1]\n", b'{"type": "user"}\n',
                                       b"\xff\xfe\n", b"[" * 100000)):
            self.put("claude", f"c{number}", junk)
            self.put("codex", f"x{number}", junk)
        self.assertFalse(any(i.readable for i in self.scan()))

    def test_non_json_line_skipped(self):
        for tool in ("claude", "codex"):
            lines = (FIXTURES / tool / "finished.jsonl").read_bytes().split(b"\n")
            lines.insert(2, b"not json {")
            self.put(tool, "log", b"\n".join(lines) + b'{"half": ')
        self.assertEqual([(i.readable, i.state) for i in self.scan()],
                         [(True, "waiting-you")] * 2)


def claude_turn(role, content, **more):
    message = {"role": role, "content": content}
    if role == "assistant":
        message["stop_reason"] = more.pop("stop", "tool_use")
    return {"type": role, "sessionId": "claude-sess-1", "cwd": "/work/atlas",
            "timestamp": "2026-12-05T10:03:00.000Z", "message": message, **more}


ASK = claude_turn("assistant", [{"type": "tool_use", "id": "q1", "name": "AskUserQuestion",
                                 "input": {"questions": [{"question": "Which colour?"}]}}])
ANSWER = claude_turn("user", [{"type": "tool_result", "tool_use_id": "q1", "content": "x"}])


def item(payload):
    return {"timestamp": "2026-12-05T10:03:00.000Z", "type": "response_item",
            "payload": payload}


def call(name):
    return item({"type": "function_call", "name": name, "call_id": "c1",
                 "arguments": json.dumps({"questions": [{"title": "Which screen?"}]})})


def output(value):
    return item({"type": "function_call_output", "call_id": "c1", "output": value})


def said(text):
    return item({"type": "message", "role": "user",
                 "content": [{"type": "input_text", "text": text}]})


class QuestionTests(Base):
    def state(self, tool, extra):
        """Add records to a session whose turn is still running."""
        name = "tool_running" if tool == "claude" else "running"
        info = self.one(tool, records(tool, name) + extra)
        return info.state, info.needs

    def test_pending_claude_question_waits_on_you(self):
        self.assertEqual(self.state("claude", [ASK]), ("waiting-you", "Which colour?"))
        self.assertEqual(self.state("claude", [ASK, ANSWER]), ("working", ""))

    def test_pending_plan_approval_waits_on_you(self):
        plan = claude_turn("assistant", [{"type": "tool_use", "id": "p1",
                                          "name": "ExitPlanMode", "input": {}}])
        self.assertEqual(self.state("claude", [plan]), ("waiting-you", "approve the plan"))

    def test_pending_codex_question_waits_on_you(self):
        asked = ("waiting-you", "Which screen?")
        self.assertEqual(self.state("codex", [call("request_user_input")]), asked)
        self.assertEqual(self.state("codex", [call("request_user_input"), output("{}")]),
                         ("working", ""))
        accepted = [call("request_user_input_async"), output('{"accepted": true}')]
        self.assertEqual(self.state("codex", accepted), asked)
        done = {"type": "event_msg", "payload": {"type": "task_complete"}}
        context = said("<codex_internal_context>x</codex_internal_context>")
        self.assertEqual(self.state("codex", accepted + [context, done]), asked)
        for reply in ("<send_user_message_question_reply>x", "the first one"):
            self.assertEqual(self.state("codex", accepted + [said(reply)]), ("working", ""))
        refused = [call("request_user_input_async"), output("not available")]
        self.assertEqual(self.state("codex", refused), ("working", ""))

    def test_working_session_asks_nothing(self):
        self.assertEqual(self.state("codex", []), ("working", ""))

    def test_question_rule(self):
        asks = {
            "Ship it?": "Ship it?",
            "Ship it? I can wait.": "Ship it?",
            "Ship it?\n\n\u2705 Done: tests pass": "Ship it?",
            "Which one?\n1. red\n2. blue\n\n---\n\U0001f7e6 merged": "Which one?",
            "**Ship it?**\nStatus: waiting": "**Ship it?**",
            "Proceed? (y/n)": "Proceed?",
            "Why did it fail? A typo. I fixed it.": "",
            "Want more?\nI also renamed the file.": "",
            "Done.\nNeeds you: nothing": "",
        }
        for reply, needs in asks.items():
            self.assertEqual(sessions._needs(reply), needs, reply)

    def test_interrupted_turn_is_not_working(self):
        stop = claude_turn("user", [{"type": "text",
                                     "text": "[Request interrupted by user]"}])
        self.assertEqual(self.state("claude", [stop]), ("idle", ""))

    def test_local_command_does_not_change_state(self):
        local = [claude_turn("user", "<local-command-caveat>x", isMeta=True),
                 claude_turn("user", "<command-name>/model</command-name>"),
                 claude_turn("user", "<local-command-stdout>ok</local-command-stdout>")]
        log = records("claude", "finished")
        info = self.one("claude", log + local)
        self.assertEqual((info.state, info.needs),
                         ("waiting-you", "Should I add the fixes list?"))
        self.assertEqual(self.one("claude", local).state, "idle")

    def test_skill_command_is_working(self):
        skill = [claude_turn("user", "<command-message>review</command-message>"),
                 claude_turn("user", [{"type": "text", "text": "Do it"}], isMeta=True)]
        log = records("claude", "finished")
        self.assertEqual(self.one("claude", log + skill).state, "working")

    def test_headless_claude_hidden(self):
        log = records("claude", "finished")
        for entry in ("sdk-cli", "sdk-py"):
            log[1]["entrypoint"] = entry
            self.put("claude", "log", log)
            self.assertEqual(self.scan(), [], entry)
        for entry in ("cli", "sdk-ts"):  # a person answers in sdk-ts sessions
            log[1]["entrypoint"] = entry
            self.assertEqual(self.one("claude", log).readable, True)

    def test_automated_codex_hidden(self):
        for key, value in (("source", "exec"), ("originator", "Claude Code")):
            log = records("codex", "finished")
            log[0]["payload"][key] = value
            self.put("codex", "log", log)
            self.assertEqual(self.scan(), [], key)


class FindingTests(Base):
    FILLER = item({"type": "custom_tool_call_output", "output": "x" * 1000})

    def later(self, log):
        """Read three hours after the log's last record."""
        self.put("codex" if log[0].get("type") == "session_meta" else "claude", "log", log)
        return self.scan(now=NOW + 3 * 3600)

    def test_codex_question_far_before_the_tail_still_shows(self):
        for name in ("request_user_input", "request_user_input_async"):
            asked = [call(name)]
            if name.endswith("async"):
                asked.append(output('{"accepted": true}'))
            log = records("codex", "running") + asked + [self.FILLER] * 600
            info = self.one("codex", log)
            self.assertEqual((info.state, info.needs), ("waiting-you", "Which screen?"))

    def test_codex_answer_far_before_the_tail_closes_the_question(self):
        asked = [call("request_user_input_async"), output('{"accepted": true}')]
        for closing in (said("<send_user_message_question_reply>x"),
                        {"type": "event_msg", "payload": {"type": "turn_aborted"}}):
            log = records("codex", "running") + asked + [closing] + [self.FILLER] * 600
            self.assertEqual(self.one("codex", log).needs, "")
        refused = [call("request_user_input_async"), output("not available")]
        log = records("codex", "running") + refused + [self.FILLER] * 600
        self.assertEqual(self.one("codex", log).needs, "")

    def test_metadata_stubs_are_skipped(self):
        stub = [{"type": "mode"}, {"type": "continued-in"}]
        self.assertEqual(self.later(stub), [])
        self.assertEqual(self.later(records("codex", "running")[:1]), [])

    def test_log_without_turns_or_messages_is_a_stub(self):
        self.assertEqual(self.later([{"type": "mode"}, {"type": "cost-state"}]), [])

    def test_renamed_turn_types_are_unreadable(self):
        log = records("claude", "finished")
        for record in log[:2]:
            record["type"] += "_v2"
        self.assertEqual([i.readable for i in self.later(log)], [False])

    def test_message_before_the_tail_is_not_a_stub(self):
        filler = {"type": "mode", "pad": "x" * 1000}
        log = [{"type": "user_v2", "message": {}}] + [filler] * 1100
        self.assertEqual([i.readable for i in self.later(log)], [False])

    def test_renamed_claude_stop_value_is_unreadable_once_quiet(self):
        log = records("claude", "finished")
        log[1]["message"]["stop_reason"] = "turn_finished"
        self.assertEqual(self.one("claude", log).state, "working")
        self.assertEqual([i.readable for i in self.later(log)], [False])
        for stop in ("tool_use", "stop_sequence", None):  # known values stay working
            log[1]["message"]["stop_reason"] = stop
            self.assertEqual([i.state for i in self.later(log)], ["working"], stop)

    def test_codex_turn_with_no_end_is_not_a_format_change(self):
        log = records("codex", "running")
        self.assertEqual(self.one("codex", log).state, "working")
        [info] = self.later(log)
        self.assertEqual((info.readable, info.state, info.needs), (True, "stalled", ""))

    def test_renamed_codex_events_are_unreadable_once_quiet(self):
        log = records("codex", "finished")
        for record in log:
            if record["type"] == "event_msg":
                record["payload"]["type"] += "_v2"
        self.assertEqual(self.one("codex", log).state, "working")
        self.assertEqual([i.readable for i in self.later(log)], [False])

    def test_huge_last_codex_record_is_readable(self):
        huge = item({"type": "custom_tool_call_output", "output": "x" * 600_000})
        info = self.one("codex", records("codex", "running") + [huge])
        self.assertEqual((info.readable, info.state), (True, "working"))

    def test_codex_security_scan_is_not_listed(self):
        log = records("codex", "finished")
        log[0]["payload"]["thread_source"] = "security_scan"
        self.put("codex", "scan", log)
        self.assertEqual(self.scan(), [])

    def test_quiet_question_is_not_unreadable(self):
        [info] = self.later(records("codex", "running") + [call("request_user_input")])
        self.assertEqual((info.readable, info.needs), (True, "Which screen?"))


class BackwardTests(Base):
    PAD = {"type": "mode", "pad": "x" * 1000}

    def read(self, log):
        return self.one("claude", log)

    def test_claude_question_before_the_tail_still_shows(self):
        for count in (1100, 2500):  # one and two chunks back
            log = records("claude", "tool_running") + [ASK] + [self.PAD] * count
            info = self.read(log)
            self.assertEqual((info.readable, info.state, info.needs, info.topic),
                             (True, "waiting-you", "Which colour?", "Release notes"))

    def test_turn_line_across_a_chunk_edge_is_read(self):
        big = claude_turn("assistant", [{"type": "text", "text": "y" * 1500000 + "\nOk?"}],
                          stop="end_turn")
        info = self.read([big] + [self.PAD] * 600)
        self.assertEqual((info.state, info.needs), ("waiting-you", "Ok?"))

    def test_headless_found_before_the_tail_is_hidden(self):
        log = records("claude", "finished")
        log[1]["entrypoint"] = "sdk-cli"
        self.put("claude", "log", log + [self.PAD] * 1100)
        self.assertEqual(self.scan(), [])

    def test_turn_past_the_cap_is_unreadable(self):
        self.assertEqual(sessions.CLAUDE_BACK, 16 * 1024 * 1024)
        with mock.patch.object(sessions, "CLAUDE_BACK", 2 * 1024 * 1024):
            info = self.read(records("claude", "finished") + [self.PAD] * 2500)
        self.assertFalse(info.readable)


class ScanTests(Base):
    def count_bytes(self, path, read):
        total = [0]
        real = builtins.open

        def counting(*args, **kw):
            handle = real(*args, **kw)
            for name in ("read", "readline"):
                def wrapped(*a, call=getattr(handle, name)):
                    data = call(*a)
                    total[0] += len(data)
                    return data
                setattr(handle, name, wrapped)
            return handle

        with mock.patch("builtins.open", counting):
            info = read(path, now=NOW)
        self.assertTrue(info.readable)
        return total[0]

    def test_only_tail_read(self):
        filler = {"type": "future_thing", "pad": "x" * 1000}
        for tool, read in (("claude", sessions.read_claude), ("codex", sessions.read_codex)):
            log = records(tool, "finished")
            first = len(json.dumps(log[0])) + 1
            at = 1 if tool == "claude" else 5  # the newest turn stays at the end
            path = self.put(tool, "big", log[:at] + [filler] * 2100 + log[at:])
            self.assertGreater(path.stat().st_size, 2 * 1024 * 1024)
            # Codex: the whole file is also searched once for an open question.
            limit = 1024 * 1024 if tool == "claude" else (
                first + 2 * 256 * 1024 + path.stat().st_size)
            got = self.count_bytes(path, read)
            self.assertGreater(got, 0)
            self.assertLessEqual(got, limit)

    def test_old_files_skipped(self):
        self.put("claude", "old", records("claude", "finished"), mtime=NOW - 25 * 3600)
        self.assertEqual(self.scan(since_hours=24), [])
        self.assertEqual(len(self.scan(since_hours=26)), 1)

    def test_nested_claude_subagent_files_not_listed(self):
        path = self.put("claude", "main", records("claude", "finished"))
        nested = path.parent / "main" / "subagents"
        nested.mkdir(parents=True)
        (nested / "agent-1.jsonl").write_bytes(path.read_bytes())
        os.utime(nested / "agent-1.jsonl", (NOW, NOW))
        self.assertEqual(len(self.scan()), 1)

    def test_missing_roots_give_empty_list(self):
        self.assertEqual(self.scan(), [])

    def test_env_overrides_roots(self):
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.tmp / "c"),
                                          "CODEX_HOME": str(self.tmp / "x")}):
            self.assertEqual(sessions.log_roots(), {
                "claude": self.tmp / "c" / "projects", "codex": self.tmp / "x" / "sessions"})
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": "", "CODEX_HOME": ""}):
            self.assertEqual(sessions.log_roots(), {
                "claude": Path.home() / ".claude" / "projects",
                "codex": Path.home() / ".codex" / "sessions"})

    def test_scan_never_writes(self):
        for tool in ("claude", "codex"):
            self.put(tool, "log", records(tool, "finished"), mtime=NOW - 60)

        def snapshot():
            return {str(p): (p.stat().st_mtime_ns, p.is_file() and p.read_bytes())
                    for p in self.tmp.rglob("*")}

        before = snapshot()
        self.assertEqual(len(self.scan()), 2)
        self.assertEqual(snapshot(), before)


class TopicMarks(Base):
    MARKS = "'\"`$\\\u2018\u2019\u201a\u201b"

    def test_title_and_folder_topics_lose_quote_and_shell_characters(self):
        log = records("claude", "finished")
        log[3]["aiTitle"] = f"Paint{self.MARKS} the (shed)"
        self.assertEqual(self.one("claude", log).topic, "Paint the (shed)")
        log = records("claude", "finished")[:1]
        log[0]["cwd"] = f"/work/at{self.MARKS}las"
        self.assertEqual(self.one("claude", log).topic, "atlas")

    def test_unreadable_topic_loses_them_too(self):
        folder = self.roots["claude"] / "-work$'proj"
        folder.mkdir(parents=True)
        (folder / "bad.jsonl").write_bytes(b"junk\n")
        info = sessions.read_claude(folder / "bad.jsonl")
        self.assertEqual((info.readable, info.topic), (False, "-workproj"))


class Cutting(unittest.TestCase):
    def test_a_number_after_a_stop_does_not_start_a_sentence(self):
        ask = "What does 17 U.S.C. § 508 say about it?"
        self.assertEqual(sessions._needs(ask), ask)

    def test_a_long_question_ends_at_a_whole_word(self):
        found = sessions._needs("Needs you: " + "word " * 40)
        self.assertTrue(found.endswith("word…"), found)
        self.assertLessEqual(len(found), sessions.NEEDS_CHARS)


if __name__ == "__main__":
    unittest.main()
