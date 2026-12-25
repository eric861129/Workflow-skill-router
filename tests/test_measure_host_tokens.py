from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("measure_host_tokens", ROOT / "scripts" / "measure-host-tokens.py")
tokens = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = tokens
SPEC.loader.exec_module(tokens)


def transcript(work_item: object, usage: dict | None) -> str:
    events = [{"type": "item.completed", "item": {
        "type": "mcp_tool_call", "tool": "get_next_work",
        "result": {"structured_content": {"work_item": work_item}},
    }}]
    if usage is not None:
        events.append({"type": "turn.completed", "usage": usage})
    return "not json\n" + "\n".join(json.dumps(event) for event in events)


class MeasureHostTokensTests(unittest.TestCase):
    USAGE = {"input_tokens": 100, "cached_input_tokens": 80, "output_tokens": 7}

    def test_a_live_run_needs_confirmation_and_an_empty_output_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "old.txt").write_text("keep", encoding="utf-8")
            base = ["--executable", sys.executable, "--model", "m", "--output-dir", directory]
            for arguments, message in ((base, "--confirm-live-run"), ([*base, "--confirm-live-run"], "new or empty")):
                errors = io.StringIO()
                with self.subTest(message), contextlib.redirect_stderr(errors), self.assertRaises(SystemExit):
                    tokens.parse_arguments(arguments)
                self.assertIn(message, errors.getvalue())

    def test_only_sessions_that_reached_a_work_item_are_compared(self) -> None:
        ready = tokens.read_session(transcript({"phase_id": "fix"}, self.USAGE))
        self.assertEqual((True, 20, 7), (ready["comparable"], ready["uncached_input_tokens"], ready["output_tokens"]))
        self.assertEqual("no-work-item-returned", tokens.read_session(transcript(None, self.USAGE))["reason"])
        self.assertEqual("no-usage-reported", tokens.read_session(transcript({}, None))["reason"])

    def test_summary_reports_medians_and_counts_what_it_leaves_out(self) -> None:
        sessions = [
            {"version": "current", "seconds": 1.0, **tokens.read_session(transcript(
                {"phase_id": "fix"}, {**self.USAGE, "input_tokens": value}))}
            for value in (100, 300, 200)
        ]
        sessions.append({"version": "current", "seconds": 9.0, "comparable": False, "reason": "no-usage-reported"})
        summary = tokens.summarize(sessions)["current"]
        self.assertEqual((200, 3, 1), (
            summary["median_input_tokens"], summary["comparable_sessions"], summary["excluded_sessions"],
        ))

    def test_sessions_are_isolated_and_cannot_write(self) -> None:
        host = tokens.load_host_lane()
        command = tokens.session_command(host, "codex", Path("plugin"), "state", "m", "medium")
        for flag in ("--ephemeral", "--ignore-user-config", "--ignore-rules"):
            self.assertIn(flag, command)
        self.assertEqual("read-only", command[command.index("--sandbox") + 1])


if __name__ == "__main__":
    unittest.main()
