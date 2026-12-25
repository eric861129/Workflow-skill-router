"""Measure the tokens real Codex sessions use with this Plugin and, optionally, another version.

Every session plans the same objective through the real MCP server, in a fresh
CODEX_HOME, workspace, and Router state. It calls a live model on your account,
so it needs --confirm-live-run. Transcripts stay in --output-dir.

    git worktree add ../wsr-old v2.1.2
    python scripts/measure-host-tokens.py --executable codex --model gpt-6.2-sol --confirm-live-run \
      --compare ../wsr-old/plugins/workflow-skill-router --output-dir dist/host-tokens
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
CURRENT_PLUGIN = ROOT / "plugins" / "workflow-skill-router"
PROMPT = (
    "Use the workflow-skill-router Skill and its MCP tools. Plan the objective below with plan_work, then call "
    "get_next_work once. Report the workflow run id and the next work item in one sentence. Do not edit files and "
    "do not do the work itself.\n\nObjective: Fix the date parser in src/dates.py so it rejects impossible days, "
    "then add regression tests."
)
METRICS = ("input_tokens", "uncached_input_tokens", "output_tokens", "seconds")


def load_host_lane():
    """The host fault lane already knows how to isolate a Codex session."""

    spec = importlib.util.spec_from_file_location("host_fault_lane", ROOT / "scripts" / "run-host-fault-suite.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def session_command(host, executable: str, plugin: Path, state_dir: str, model: str, effort: str) -> list[str]:
    server = f"mcp_servers.{host.SERVER_NAME}"
    return [
        executable, "exec", "--ephemeral", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check",
        "--sandbox", "read-only", "--disable", "plugins", "-c", 'approval_policy="never"', "--json",
        "--model", model, "-c", f"model_reasoning_effort={host.toml_string(effort)}",
        "-c", f'{server}.command="node"',
        "-c", f"{server}.args={host.toml_array([str(plugin / 'mcp' / 'server.bundle.mjs')])}",
        "-c", f'{server}.env={{WORKFLOW_SKILL_ROUTER_HOST="codex",'
              f"WORKFLOW_SKILL_ROUTER_DATA_DIR={host.toml_string(state_dir)}}}",
        "-c", f"{server}.startup_timeout_sec=30",
        "-",
    ]


def read_session(stdout: str) -> dict:
    """Keep only what the comparison needs; a session without usage or a work item is not comparable."""

    events = []
    for line in stdout.splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    usage = next((e["usage"] for e in reversed(events) if e.get("type") == "turn.completed"), None)
    calls = [e["item"] for e in events if e.get("type") == "item.completed"
             and e.get("item", {}).get("type") == "mcp_tool_call"]
    ready = any(
        call.get("tool") == "get_next_work"
        and ((call.get("result") or {}).get("structured_content") or {}).get("work_item")
        for call in calls
    )
    if usage is None:
        return {"comparable": False, "reason": "no-usage-reported"}
    return {
        "comparable": ready,
        "reason": None if ready else "no-work-item-returned",
        "input_tokens": usage["input_tokens"],
        "uncached_input_tokens": usage["input_tokens"] - usage.get("cached_input_tokens", 0),
        "output_tokens": usage["output_tokens"],
        "tool_calls": len(calls),
    }


def run_session(host, args: argparse.Namespace, label: str, plugin: Path, repeat: int) -> dict:
    attempt = args.output_dir / f"{label}-{repeat}"
    workspace = attempt / "workspace"
    workspace.mkdir(parents=True)
    host.seed_workspace(workspace)
    environment = host.codex_environment(attempt)
    home = Path(environment["CODEX_HOME"])
    shutil.copytree(plugin / "skills" / host.SERVER_NAME, home / "skills" / host.SERVER_NAME)
    command = session_command(
        host, args.executable, plugin, environment["WORKFLOW_SKILL_ROUTER_DATA_DIR"], args.model, args.reasoning_effort
    )
    credentials = home / "auth.json"
    started = time.perf_counter()
    try:
        shutil.copyfile(args.auth_file, credentials)
        completed = subprocess.run(
            command, input=PROMPT, cwd=workspace, env=environment, capture_output=True,
            text=True, encoding="utf-8", errors="replace", timeout=args.timeout, check=False,
        )
    finally:
        credentials.unlink(missing_ok=True)
    seconds = round(time.perf_counter() - started, 1)
    (attempt / "stdout.jsonl").write_text(completed.stdout, encoding="utf-8")
    (attempt / "stderr.txt").write_text(completed.stderr, encoding="utf-8")
    return {"version": label, "repeat": repeat, "seconds": seconds, **read_session(completed.stdout)}


def summarize(sessions: list[dict]) -> dict:
    summary = {}
    for label in dict.fromkeys(session["version"] for session in sessions):
        usable = [s for s in sessions if s["version"] == label and s["comparable"]]
        summary[label] = {
            "comparable_sessions": len(usable),
            "excluded_sessions": sum(s["version"] == label for s in sessions) - len(usable),
            **{f"median_{name}": statistics.median(s[name] for s in usable) if usable else None for name in METRICS},
        }
    return summary


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--executable", required=True, help="Codex CLI executable")
    parser.add_argument("--model", required=True)
    parser.add_argument("--reasoning-effort", default="medium")
    parser.add_argument("--compare", type=Path, help="Codex Plugin directory of another version")
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=300, help="seconds per session")
    parser.add_argument("--auth-file", type=Path, default=Path.home() / ".codex" / "auth.json",
                        help="copied into each isolated home for the session and removed afterwards")
    parser.add_argument("--output-dir", type=Path, required=True, help="new or empty directory")
    parser.add_argument("--confirm-live-run", action="store_true", help="required: sessions use your model quota")
    args = parser.parse_args(argv)
    if not args.confirm_live_run:
        parser.error("this calls a live model; add --confirm-live-run")
    if args.repeats < 1 or args.workers < 1:
        parser.error("--repeats and --workers must be positive")
    if args.output_dir.exists() and any(args.output_dir.iterdir()):
        parser.error("--output-dir must be new or empty")
    executable = shutil.which(args.executable)
    if executable is None:
        parser.error("--executable was not found")
    args.executable = os.path.abspath(executable)
    args.output_dir = args.output_dir.resolve()
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_arguments(argv)
    plugins = {"current": CURRENT_PLUGIN}
    if args.compare:
        plugins["compare"] = args.compare.resolve()
    host = load_host_lane()
    # Alternate the versions so that a change in the service affects both.
    jobs = [(label, plugin, repeat) for repeat in range(args.repeats) for label, plugin in plugins.items()]
    with ThreadPoolExecutor(args.workers) as pool:
        sessions = list(pool.map(lambda job: run_session(host, args, *job), jobs))
    report = {
        "model": args.model, "reasoning_effort": args.reasoning_effort,
        "summary": summarize(sessions), "sessions": sessions,
    }
    text = json.dumps(report, indent=2)
    (args.output_dir / "report.json").write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if all(session["comparable"] for session in sessions) else 1


if __name__ == "__main__":
    raise SystemExit(main())
