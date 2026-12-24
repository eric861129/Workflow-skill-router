"""Measure the bundled runtime: cold start, per-tool latency, and model-facing payload size.

The numbers describe the local control plane only. They are not model behavior
evidence and they never call a model. With `--compare`, both archives run
interleaved in the same process tree so machine drift affects both equally.

    python scripts/benchmark-runtime.py
    python scripts/benchmark-runtime.py --compare path/to/other.pyz --json
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "workflow-skill-router"
RUNTIME = PLUGIN / "runtime" / "workflow_skill_router.pyz"
PROFILE = (
    ROOT / "starter/v2/workflow-skill-router/assets/personal-routing-profile.example.json"
)
HANDSHAKE = "__workflow_skill_router_bridge_ready__"
CONTEXT = {
    "session_id": "benchmark-session",
    "runtime_policy_snapshot_id": "benchmark-policy",
    "actor": "benchmark",
}


denied_starts = 0


class StartupFailure(Exception):
    """The MCP server exited before it answered `initialize`."""


def open_process(command: list[str], **options) -> tuple[subprocess.Popen, float]:
    """Start a process and return it with its start time.

    Windows real-time protection can briefly refuse process creation. A refused
    attempt is counted and retried; the clock covers only the attempt that ran.
    """

    global denied_starts
    for attempt in range(5):
        started = time.perf_counter()
        try:
            return subprocess.Popen(
                command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                encoding="utf-8", **{"stderr": subprocess.DEVNULL, **options},
            ), started
        except PermissionError:
            denied_starts += 1
            time.sleep(0.1 * (attempt + 1))
    raise SystemExit("the operating system kept refusing to start the process")


class Bridge:
    """One `serve-jsonl` process, timed from spawn to the first answered line."""

    def __init__(self, runtime: Path, data_dir: Path) -> None:
        environment = dict(
            os.environ,
            PYTHONIOENCODING="utf-8",
            PYTHONUTF8="1",
            WORKFLOW_SKILL_ROUTER_DATA_DIR=str(data_dir),
        )
        environment.pop("PYTHONPATH", None)
        self._sequence = 0
        self._process, started = open_process(
            [sys.executable, str(runtime), "serve-jsonl",
             "--database", str(data_dir / "router-v2.sqlite3")],
            env=environment,
        )
        self.request(HANDSHAKE, {}, expect_ok=False)
        self.start_ms = (time.perf_counter() - started) * 1000

    def request(self, tool: str, arguments: dict, *, expect_ok: bool = True) -> dict:
        self._sequence += 1
        line = json.dumps(
            {"request_id": f"b{self._sequence}", "tool": tool, "arguments": arguments}
        )
        self._process.stdin.write(line + "\n")
        self._process.stdin.flush()
        response = json.loads(self._process.stdout.readline())
        if expect_ok and not response["ok"]:
            raise SystemExit(f"{tool} failed: {response['error']}")
        return response.get("result", {})

    def timed(self, tool: str, arguments: dict) -> tuple[float, dict]:
        started = time.perf_counter()
        result = self.request(tool, arguments)
        return (time.perf_counter() - started) * 1000, result

    def close(self) -> None:
        self._process.stdin.close()
        self._process.wait(timeout=10)
        self._process.stdout.close()


def plan_arguments(key: str) -> dict:
    return {
        "context": CONTEXT,
        "objective": "Deliver the API contract, implement it, then test it",
        "goal_binding_id": None,
        "requested_work_mode": None,
        "explicit_skill_ids": [],
        "explicit_semantics": None,
        "expected_state_version": 0,
        "idempotency_key": key,
        "correlation_id": "benchmark",
        "routing_context": {
            "workspace_root": None, "domains": ["api"], "tags": [], "current_phase_id": None,
        },
    }


def new_data_dir(parent: Path, name: str) -> Path:
    data_dir = parent / name
    personal = data_dir / "profiles" / "personal"
    personal.mkdir(parents=True)
    shutil.copyfile(PROFILE, personal / "benchmark.json")
    return data_dir


def start_sample(runtime: Path, data_dir: Path) -> float:
    bridge = Bridge(runtime, data_dir)
    bridge.close()
    return bridge.start_ms


def call_samples(runtime: Path, data_dir: Path, iterations: int) -> dict[str, list[float]]:
    bridge = Bridge(runtime, data_dir)
    samples: dict[str, list[float]] = {
        name: [] for name in ("plan_work", "plan_work_replay", "get_next_work", "get_router_status")
    }
    try:
        for index in range(iterations + 3):
            arguments = plan_arguments(f"plan-{index}")
            elapsed, plan = bridge.timed("plan_work", arguments)
            query = {"context": CONTEXT, "goal_binding_id": None,
                     "workflow_run_id": plan["workflow_run_id"]}
            measured = {
                "plan_work": elapsed,
                "plan_work_replay": bridge.timed("plan_work", arguments)[0],
                "get_next_work": bridge.timed("get_next_work", {
                    "context": CONTEXT, "workflow_run_id": plan["workflow_run_id"],
                })[0],
                "get_router_status": bridge.timed("get_router_status", query)[0],
            }
            if index >= 3:  # 前三輪是暖機，不列入統計。
                for name, value in measured.items():
                    samples[name].append(value)
    finally:
        bridge.close()
    return samples


def mcp_sample(runtime: Path, data_dir: Path) -> tuple[float, dict]:
    """Time the Node server from spawn to a completed `tools/list`."""

    environment = dict(os.environ, WORKFLOW_SKILL_ROUTER_DATA_DIR=str(data_dir))
    root = runtime.parents[1]
    diagnostics = tempfile.TemporaryFile()
    process, started = open_process(
        ["node", str(root / "mcp" / "server.bundle.mjs")], cwd=root, env=environment,
        stderr=diagnostics,
    )

    def send(message: dict) -> None:
        process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
        process.stdin.flush()

    try:
        send({"id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "benchmark", "version": "1.0.0"},
        }})
        first_line = process.stdout.readline()
        if not first_line:
            process.wait(timeout=10)
            diagnostics.seek(0)
            text = diagnostics.read().decode("utf-8", "replace")
            raise StartupFailure(text.rpartition("Reason code: ")[2].strip() or "no diagnostics")
        send({"method": "notifications/initialized", "params": {}})
        send({"id": 2, "method": "tools/list", "params": {}})
        listed = json.loads(process.stdout.readline())
        elapsed = (time.perf_counter() - started) * 1000
    finally:
        process.kill()
        process.wait(timeout=10)
        process.stdin.close()
        process.stdout.close()
        diagnostics.close()
    tools = listed["result"]["tools"]
    inputs = [
        {key: tool[key] for key in ("name", "description", "inputSchema")} for tool in tools
    ]
    return elapsed, {
        "tools": len(tools),
        "tools_list_bytes": len(json.dumps(tools, ensure_ascii=False, separators=(",", ":")).encode()),
        "tools_model_bytes": len(json.dumps(inputs, ensure_ascii=False, separators=(",", ":")).encode()),
    }


def summary(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)
    return {
        "p50_ms": round(statistics.median(ordered), 2),
        "p95_ms": round(ordered[min(len(ordered) - 1, round(0.95 * (len(ordered) - 1)))], 2),
        "samples": len(ordered),
    }


def archive_path(path: Path) -> Path:
    """接受 Plugin 目錄或 `.pyz` 檔案。"""

    archive = path / "runtime" / RUNTIME.name if path.is_dir() else path
    if not archive.is_file():
        raise SystemExit(f"runtime archive not found: {archive}")
    return archive.resolve()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runtime", type=Path, default=RUNTIME)
    parser.add_argument("--compare", type=Path, help="second archive or Plugin directory, measured interleaved")
    parser.add_argument("--starts", type=int, default=10)
    parser.add_argument("--iterations", type=int, default=40)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    archives = {"runtime": archive_path(args.runtime)}
    if args.compare is not None:
        archives["compare"] = archive_path(args.compare)
    report: dict[str, dict] = {name: {} for name in archives}

    with tempfile.TemporaryDirectory(prefix="wsr-benchmark-", ignore_cleanup_errors=True) as raw:
        parent = Path(raw)
        warm = {name: new_data_dir(parent, f"{name}-warm") for name in archives}
        first: dict[str, list[float]] = {name: [] for name in archives}
        restart: dict[str, list[float]] = {name: [] for name in archives}
        for name, runtime in archives.items():  # 讓作業系統檔案快取先就緒。
            start_sample(runtime, warm[name])
        for index in range(args.starts):
            for name, runtime in archives.items():
                first[name].append(
                    start_sample(runtime, new_data_dir(parent, f"{name}-first-{index}"))
                )
                restart[name].append(start_sample(runtime, warm[name]))
        for name, runtime in archives.items():
            report[name]["bridge_first_start"] = summary(first[name])
            report[name]["bridge_restart"] = summary(restart[name])
            for tool, values in call_samples(
                runtime, new_data_dir(parent, f"{name}-calls"), args.iterations
            ).items():
                report[name][tool] = summary(values)
        for name, runtime in archives.items():
            if shutil.which("node") and (runtime.parents[1] / "mcp" / "server.bundle.mjs").is_file():
                ready = []
                payload: dict = {}
                failures: list[str] = []
                for _ in range(max(3, args.starts // 2)):
                    try:
                        elapsed, payload = mcp_sample(runtime, warm[name])
                        ready.append(elapsed)
                    except StartupFailure as failure:
                        failures.append(str(failure))
                if not ready:
                    raise SystemExit(f"{name}: every MCP server start failed: {failures[-1]}")
                report[name]["mcp_ready"] = {**summary(ready), "failed_starts": len(failures)}
                if failures:
                    report[name]["mcp_start_failures"] = dict(Counter(failures))
                report[name]["payload"] = payload

    document = {
        "evidence_class": "local-runtime-benchmark",
        "python": platform.python_version(),
        "platform": platform.platform(),
        "denied_process_starts": denied_starts,
        "archives": report,
    }
    if args.json:
        print(json.dumps(document, indent=2, sort_keys=True))
        return 0
    print(f"denied process starts (retried, not timed): {denied_starts}")
    for name, metrics in report.items():
        print(f"{name}: {archives[name]}")
        for metric, values in metrics.items():
            print(f"  {metric:20} " + "  ".join(f"{k}={v}" for k, v in values.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
