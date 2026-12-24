from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
import json
from pathlib import Path
import sys


def _configure_serve(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--database", required=True)


def _configure_doctor(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--database")


def _configure_evaluation(parser: argparse.ArgumentParser) -> None:
    from .evaluation import configure_evaluation_parser

    configure_evaluation_parser(parser)


def _configure_profile(parser: argparse.ArgumentParser) -> None:
    from .profiles import configure_profile_parser

    configure_profile_parser(parser)


def _configure_memory(parser: argparse.ArgumentParser) -> None:
    from .memory import configure_memory_parser

    configure_memory_parser(parser)


_Configure = Callable[[argparse.ArgumentParser], None]
_COMMANDS: dict[str, tuple[str, _Configure | None]] = {
    "serve-jsonl": ("Serve the JSONL runtime bridge", _configure_serve),
    "doctor": ("Inspect Python and plugin runtime readiness", _configure_doctor),
    "status": ("Inspect Router and Goal status", None),
    "plan": ("Plan Single, Phased, or Managed Goal work", None),
    "validate-route": ("Validate a JIT route and activation", None),
    "evaluation": ("Run or inspect evaluation artifacts", _configure_evaluation),
    "profile": (
        "Validate, install, list, or preview user-owned routing profiles",
        _configure_profile,
    ),
    "memory": (
        "Inspect or validate the default-off Workflow Memory policy",
        _configure_memory,
    ),
}


def build_parser(command: str | None = None) -> argparse.ArgumentParser:
    """建立 CLI parser；指定 `command` 時只載入該指令的參數與相依模組。"""

    parser = argparse.ArgumentParser(
        prog="workflow-skill-router",
        description="Workflow Skill Router V2",
    )
    subparsers = parser.add_subparsers(dest="command")
    for name, (summary, configure) in _COMMANDS.items():
        subparser = subparsers.add_parser(name, help=summary)
        if configure is not None and command in {None, name}:
            configure(subparser)
    return parser


def _invoked_command(argv: Sequence[str]) -> str | None:
    # 子指令只能是第一個參數；其他寫法（例如 --help）沿用完整 parser。
    return argv[0] if argv and argv[0] in _COMMANDS else None


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    parser = build_parser(_invoked_command(arguments))
    args = parser.parse_args(arguments)
    if args.command is None:
        parser.print_help()
        return 0
    if args.command in {"serve-jsonl", "doctor"}:
        from workflow_skill_router.hosts import HostProfileError, current_host

        try:
            host = current_host()
        except HostProfileError as error:
            # 在 bridge 收任何工具呼叫前 fail closed，避免以錯誤 Host 路徑讀取 workspace 設定。
            print(str(error), file=sys.stderr)
            return 78
    if args.command == "serve-jsonl":
        from workflow_skill_router.bridge import serve
        from workflow_skill_router.local_control import LocalControlPlaneService
        from workflow_skill_router.tool_dispatch import ToolDispatcher

        service = LocalControlPlaneService(Path(args.database))
        service.keep_database_open()
        try:
            serve(sys.stdin, sys.stdout, ToolDispatcher(service))
        finally:
            # Host 斷線後立刻釋放資料庫檔案，不等直譯器結束。
            service.close()
        return 0
    if args.command == "doctor":
        from workflow_skill_router.runtime_readiness import readiness_document

        print(json.dumps({
            "runtime_status": "core-ready",
            "runtime_profile": "bundled-local-r0",
            "conformance_profile": None,
            "fallback_mode": "skill-only-fallback",
            "content_preflight": "unobservable",
            "host": host.host_id,
            "telemetry_enabled": False,
            "tools": readiness_document(),
        }, ensure_ascii=False, sort_keys=True))
        return 0
    if args.command == "evaluation":
        from .evaluation import run_evaluation_cli

        return run_evaluation_cli(args)
    if args.command == "profile":
        from .profiles import run_profile_cli

        return run_profile_cli(args)
    if args.command == "memory":
        from .memory import run_memory_cli

        return run_memory_cli(args)
    print("This command requires Plugin/MCP host context; use the bundled runtime tools.")
    return 2


__all__ = ["build_parser", "main"]
