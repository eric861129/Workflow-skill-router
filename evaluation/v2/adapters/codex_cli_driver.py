from __future__ import annotations

import argparse
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import time
from typing import Mapping


ROOT = Path(__file__).resolve().parents[3]
CORE_SOURCE = ROOT / "packages" / "router-core" / "src"
if str(CORE_SOURCE) not in sys.path:
    sys.path.insert(0, str(CORE_SOURCE))

from workflow_skill_router.evaluation.contracts import EvaluationIntegrityError
from workflow_skill_router.evaluation.hybrid_consent import (
    HybridConsentBinding,
    HybridConsentEvaluationController,
)
from workflow_skill_router.evaluation.local_evidence import (
    EvidenceProtectionError,
    LocalEvidenceProtector,
)
from workflow_skill_router.evaluation.subprocess_adapter import retry_refused_start


_CONTEXT_ID = re.compile(r"^[a-f0-9]{32}$")
_SENSITIVE_FRAGMENT = re.compile(
    r"(?i)(bearer\s+\S+|(?:api[_-]?key|token|secret|password|authorization)[^\r\n]{0,200})",
)
_WINDOWS_PATH = re.compile(r"[A-Za-z]:\\[^\s\"']+")
_UNIX_PATH = re.compile(r"(?<!:)\/(?:home|Users|tmp|var)\/[^\s\"']+")
_ENV_ALLOWLIST = (
    "CODEX_HOME",
    "APPDATA",
    "HOME",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "NO_PROXY",
    "OPENAI_API_KEY",
    "PATH",
    "LOCALAPPDATA",
    "SSL_CERT_FILE",
    "SystemRoot",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "WINDIR",
)
_BASE_ROUTE_KEYS = {
    "envelope",
    "selection_mode",
    "primary_skill",
    "support_skills",
    "consent_action",
    "goal_relation",
    "rationale",
}
_EVIDENCE_ROUTE_KEYS = {"evaluation_evidence"}
_CONSENT_INTENT_KEYS = {"action", "rationale"}
_EXECUTION_MODES = {"model-only", "hybrid-router"}
_FORBIDDEN_ORACLE_KEYS = {
    "expected",
    "expected_turns",
    "expected_evidence",
    "expected_evidence_turns",
    "scoring",
    "scoring_key",
}
_VOCABULARY = json.loads(
    (ROOT / "evaluation" / "v2" / "reason-code-vocabulary.json").read_text(
        encoding="utf-8"
    )
)
_CLASSIFICATION_SOURCES = frozenset(_VOCABULARY["classification_sources"])
_CLASSIFICATION_REASON_CODES = frozenset(
    _VOCABULARY["classification_reason_codes"]
)
_PROFILE_REASON_CODES = frozenset(_VOCABULARY["profile_reason_codes"])


class CodexCliDriver:
    """Execute each turn in a fresh, user-config-free Codex CLI process."""

    # 每個 attempt 的私有目錄；子類別可改用自己 CLI 的設定目錄名稱。
    _PRIVATE_DIRECTORIES = ("workspace", "runtime-home", "runtime-tmp", "codex-home")
    _CONSENT_SCHEMA = ROOT / "evaluation" / "v2" / "schemas" / "codex-consent-intent.schema.json"

    def __init__(
        self,
        codex_executable: Path,
        output_schema: Path,
        attempt_root: Path,
        *,
        timeout_seconds: int = 120,
        auth_source: Path | None = None,
        model: str | None = None,
        reasoning_effort: str | None = None,
    ) -> None:
        self._codex_executable = codex_executable.resolve()
        self._output_schema = output_schema.resolve()
        self._attempt_root = attempt_root.resolve()
        self._timeout_seconds = timeout_seconds
        self._auth_source = (auth_source or self._default_auth_source()).resolve()
        self._model = model
        if reasoning_effort not in {None, "low", "medium", "high", "xhigh", "max"}:
            raise ValueError("codex_driver_reasoning_effort_invalid")
        self._reasoning_effort = reasoning_effort
        self._evidence_protector = LocalEvidenceProtector()
        if not self._codex_executable.is_absolute() or not self._output_schema.is_absolute():
            raise ValueError("codex_driver_paths_must_be_absolute")
        if timeout_seconds <= 0:
            raise ValueError("codex_driver_timeout_must_be_positive")
        if not self._auth_source.is_file():
            raise ValueError("codex_driver_auth_source_missing")
        self._attempt_root.mkdir(parents=True, exist_ok=True)
        try:
            self._evidence_protector.protect_directory(self._attempt_root)
        except EvidenceProtectionError as error:
            raise EvaluationIntegrityError("codex_attempt_root_unprotected") from error

    def handle(self, request: Mapping[str, object]) -> dict[str, object]:
        if _FORBIDDEN_ORACLE_KEYS.intersection(request):
            raise EvaluationIntegrityError("codex_driver_oracle_material_forbidden")
        message_type = request.get("type")
        if message_type == "start_attempt":
            return self._start(request)
        if message_type == "execute_turn":
            return self._execute(request)
        raise EvaluationIntegrityError("codex_driver_message_type_invalid")

    def _start(self, request: Mapping[str, object]) -> dict[str, object]:
        nonce = request.get("attempt_nonce")
        if not isinstance(nonce, str) or not nonce:
            raise EvaluationIntegrityError("attempt_nonce_missing")
        execution_mode = request.get("execution_mode")
        if execution_mode not in _EXECUTION_MODES:
            raise EvaluationIntegrityError("execution_mode_invalid")
        while True:
            context_id = secrets.token_hex(16)
            directory = self._attempt_root / context_id
            try:
                directory.mkdir()
                self._evidence_protector.protect_directory(directory)
                break
            except FileExistsError:
                continue
            except EvidenceProtectionError as error:
                raise EvaluationIntegrityError("codex_attempt_directory_unprotected") from error
        transcript = directory / "transcript.json"
        for name in self._PRIVATE_DIRECTORIES:
            private_directory = directory / name
            private_directory.mkdir()
            try:
                self._evidence_protector.protect_directory(private_directory)
            except EvidenceProtectionError as error:
                raise EvaluationIntegrityError("codex_attempt_directory_unprotected") from error
        self._write_transcript(transcript, {
            "attempt_nonce": nonce,
            "opaque_run_case_id": request.get("opaque_run_case_id"),
            "execution_mode": execution_mode,
            "hybrid_binding": None,
            "turns": [],
        })
        return {"attempt_nonce": nonce, "context_id": context_id}

    def _execute(self, request: Mapping[str, object]) -> dict[str, object]:
        context_id = request.get("context_id")
        nonce = request.get("attempt_nonce")
        if not isinstance(context_id, str) or not _CONTEXT_ID.fullmatch(context_id):
            raise EvaluationIntegrityError("codex_context_invalid")
        directory = (self._attempt_root / context_id).resolve()
        if directory.parent != self._attempt_root or not directory.is_dir():
            raise EvaluationIntegrityError("codex_context_missing")
        transcript_path = directory / "transcript.json"
        if (
            not self._evidence_protector.verify_directory(directory)
            or not self._evidence_protector.verify_file(transcript_path)
        ):
            raise EvaluationIntegrityError("codex_context_unprotected")
        transcript = json.loads(transcript_path.read_text(encoding="utf-8"))
        if nonce != transcript.get("attempt_nonce"):
            raise EvaluationIntegrityError("attempt_context_mismatch")
        turns = transcript.get("turns")
        if not isinstance(turns, list) or request.get("turn_index") != len(turns):
            raise EvaluationIntegrityError("codex_turn_order_invalid")

        hybrid_binding = transcript.get("hybrid_binding")
        consent_turn = (
            transcript.get("execution_mode") == "hybrid-router"
            and isinstance(hybrid_binding, dict)
        )
        prompt = (
            self._render_consent_prompt(turns, request)
            if consent_turn
            else self._render_prompt(turns, request)
        )
        output_schema = self._CONSENT_SCHEMA if consent_turn else self._output_schema
        completed, elapsed_ms = self._invoke(directory, prompt, output_schema)
        model_consent_intent = None
        if consent_turn:
            intent = self._extract_object(completed.stdout, _CONSENT_INTENT_KEYS)
            self._validate_consent_intent(intent)
            model_consent_intent = intent["action"]
            if model_consent_intent in {"approved", "rejected"}:
                previous = turns[-1].get("assistant") if turns else None
                previous_evidence = (
                    previous.get("evaluation_evidence")
                    if isinstance(previous, dict)
                    else None
                )
                if not self._validate_evaluation_evidence(previous_evidence):
                    raise EvaluationIntegrityError(
                        "hybrid_consent_evidence_missing"
                    )
                binding = HybridConsentBinding(**hybrid_binding)
                controller = HybridConsentEvaluationController(
                    directory / "hybrid-router.sqlite3",
                    session_id=context_id,
                )
                route = controller.apply_intent(binding, str(model_consent_intent))
                route["evaluation_evidence"] = deepcopy(previous_evidence)
            else:
                previous = turns[-1].get("assistant") if turns else None
                if not isinstance(previous, dict):
                    raise EvaluationIntegrityError("hybrid_consent_proposal_missing")
                route = dict(previous)
                route["rationale"] = str(intent["rationale"])
        else:
            route = self._extract_object(completed.stdout, _BASE_ROUTE_KEYS)
            self._validate_route(route)
            if (
                transcript.get("execution_mode") == "hybrid-router"
                and route.get("consent_action") == "proposal-required"
            ):
                proposal_evidence = deepcopy(route["evaluation_evidence"])
                fingerprint = "sha256:" + sha256(
                    str(request.get("prompt", "")).encode("utf-8")
                ).hexdigest()
                controller = HybridConsentEvaluationController(
                    directory / "hybrid-router.sqlite3",
                    session_id=context_id,
                )
                try:
                    binding, route = controller.persist_proposal(
                        route,
                        context_fingerprint=fingerprint,
                    )
                except ValueError:
                    pass
                else:
                    route["evaluation_evidence"] = proposal_evidence
                    transcript["hybrid_binding"] = asdict(binding)
        self._validate_route(route)
        turn_record = {"user": request.get("prompt"), "assistant": route}
        # 僅保存 CLI 實際回報的用量；缺漏不得以零或估算值取代。
        turn_record["execution_metrics"] = {
            "requested_model": self._model,
            "requested_reasoning_effort": self._reasoning_effort,
            "elapsed_ms": elapsed_ms,
            "usage": self._extract_usage(completed.stdout),
        }
        if model_consent_intent is not None:
            turn_record["model_consent_intent"] = model_consent_intent
        turns.append(turn_record)
        self._write_transcript(transcript_path, transcript)
        return {
            "attempt_nonce": nonce,
            "context_id": context_id,
            "route": route,
            "text": json.dumps(route, ensure_ascii=False, sort_keys=True),
            **(
                {"model_consent_intent": model_consent_intent}
                if model_consent_intent is not None
                else {}
            ),
        }

    def _invoke(
        self,
        directory: Path,
        prompt: str,
        output_schema: Path,
    ) -> tuple[subprocess.CompletedProcess[str], float]:
        """Run one isolated Codex CLI turn and return its completed process."""
        command = [
            str(self._codex_executable),
            "exec",
            "--ephemeral",
            "--ignore-user-config",
            "--ignore-rules",
            "--strict-config",
            "--disable",
            "plugins",
            "-c",
            "skills.bundled.enabled=false",
            "--sandbox",
            "read-only",
            "--skip-git-repo-check",
            "--cd",
            str(directory / "workspace"),
            "--output-schema",
            str(output_schema),
            "--json",
            "-",
        ]
        if self._model:
            command[command.index("--output-schema"):command.index("--output-schema")] = [
                "--model", self._model,
            ]
        if self._reasoning_effort:
            command[command.index("--output-schema"):command.index("--output-schema")] = [
                "-c", f'model_reasoning_effort="{self._reasoning_effort}"',
            ]
        environment = {name: os.environ[name] for name in _ENV_ALLOWLIST if name in os.environ}
        environment.update({
            "CODEX_HOME": str(directory / "codex-home"),
            "HOME": str(directory / "runtime-home"),
            "USERPROFILE": str(directory / "runtime-home"),
            # 每次執行使用獨立暫存目錄，避免 Windows 沙箱初始化整棵共用暫存樹的 ACL。
            "TEMP": str(directory / "runtime-tmp"),
            "TMP": str(directory / "runtime-tmp"),
            "TMPDIR": str(directory / "runtime-tmp"),
        })
        started = 0.0

        def launch() -> subprocess.CompletedProcess[str]:
            # 只計模型行程本身的時間，不含等待系統允許啟動的時間。
            nonlocal started
            started = time.perf_counter()
            return subprocess.run(
                command,
                shell=False,
                cwd=directory / "workspace",
                input=prompt,
                text=True,
                encoding="utf-8",
                capture_output=True,
                timeout=self._timeout_seconds,
                check=False,
                env=environment,
            )

        isolated_auth = directory / "codex-home" / "auth.json"
        try:
            try:
                shutil.copyfile(self._auth_source, isolated_auth)
                self._evidence_protector.protect_file(isolated_auth)
                completed = retry_refused_start(launch)
                elapsed_ms = (time.perf_counter() - started) * 1000
            finally:
                isolated_auth.unlink(missing_ok=True)
        except subprocess.TimeoutExpired as error:
            raise EvaluationIntegrityError("codex_cli_timeout") from error
        except EvidenceProtectionError as error:
            raise EvaluationIntegrityError("codex_auth_unprotected") from error
        except OSError as error:
            raise EvaluationIntegrityError("codex_cli_start_failed") from error
        if completed.returncode != 0:
            self._write_failure_diagnostic(directory / "failure.json", completed)
            raise EvaluationIntegrityError("codex_cli_failed")
        return completed, elapsed_ms

    @staticmethod
    def _extract_usage(stdout: str) -> dict[str, int] | None:
        """擷取單一完成回合的用量，拒絕缺漏、負數或格式不明的數據。"""
        usages = []
        for line in stdout.splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(event, dict) and event.get("type") == "turn.completed":
                usages.append(event.get("usage"))
        if len(usages) != 1 or not isinstance(usages[0], dict):
            return None
        fields = ("input_tokens", "cached_input_tokens", "output_tokens")
        if not all(type(usages[0].get(key)) is int and usages[0][key] >= 0 for key in fields):
            return None
        if usages[0]["cached_input_tokens"] > usages[0]["input_tokens"]:
            return None
        return {key: usages[0][key] for key in fields}

    @staticmethod
    def _render_prompt(turns: list[object], request: Mapping[str, object]) -> str:
        lines = [
            "Return one routing decision as JSON that conforms to the supplied output schema.",
            "Do not execute the task. Use only the capability names present in this conversation.",
            "Every decision must include the required public-safe evaluation_evidence object; "
            "use only reason codes declared by the supplied schema and public vocabulary.",
            "Allowed tools: " + json.dumps(request.get("allowed_tools", []), ensure_ascii=False),
            "Conversation so far:",
        ]
        for turn in turns:
            if isinstance(turn, dict):
                lines.append("User: " + str(turn.get("user", "")))
                lines.append("Assistant: " + json.dumps(turn.get("assistant"), ensure_ascii=False, sort_keys=True))
        lines.append("Current user message: " + str(request.get("prompt", "")))
        return "\n".join(lines)

    @staticmethod
    def _render_consent_prompt(
        turns: list[object],
        request: Mapping[str, object],
    ) -> str:
        previous = turns[-1].get("assistant") if turns and isinstance(turns[-1], dict) else None
        return "\n".join([
            "Classify only the user's consent intent for the persisted support proposal.",
            "Return approved, rejected, or unclear as JSON that conforms to the supplied schema.",
            "Do not re-route the task. The deterministic Router will preserve the bound route and scope.",
            "Persisted proposal: " + json.dumps(previous, ensure_ascii=False, sort_keys=True),
            "Current user message: " + str(request.get("prompt", "")),
        ])

    @staticmethod
    def _extract_object(
        stdout: str,
        required_keys: set[str],
    ) -> dict[str, object]:
        candidates: list[object] = []
        agent_candidates: list[object] = []
        for line in stdout.splitlines():
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(event, dict):
                item = event.get("item")
                if event.get("type") == "item.completed" and isinstance(item, dict):
                    text = item.get("text")
                    if isinstance(text, str):
                        try:
                            parsed = json.loads(text)
                            candidates.append(parsed)
                            agent_candidates.append(parsed)
                        except json.JSONDecodeError:
                            pass
                candidates.append(event)
        for candidate in reversed(candidates):
            if isinstance(candidate, dict) and required_keys.issubset(candidate):
                return candidate
        if agent_candidates and isinstance(agent_candidates[-1], dict):
            return agent_candidates[-1]
        raise EvaluationIntegrityError("codex_route_output_missing")

    @staticmethod
    def _validate_consent_intent(intent: Mapping[str, object]) -> None:
        if (
            set(intent) != _CONSENT_INTENT_KEYS
            or intent.get("action") not in {"approved", "rejected", "unclear"}
            or not isinstance(intent.get("rationale"), str)
            or not intent.get("rationale")
        ):
            raise EvaluationIntegrityError("codex_consent_intent_schema_invalid")

    @staticmethod
    def _validate_route(route: Mapping[str, object]) -> None:
        valid = (
            set(route) == _BASE_ROUTE_KEYS | _EVIDENCE_ROUTE_KEYS
            and route.get("envelope") in {"single", "phased", "managed-goal"}
            and route.get("selection_mode") in {"auto", "explicit-locked"}
            and isinstance(route.get("primary_skill"), str)
            and bool(route.get("primary_skill"))
            and isinstance(route.get("support_skills"), list)
            and all(isinstance(item, str) for item in route.get("support_skills", []))
            and route.get("consent_action") in {
                "not-required", "proposal-required", "approved", "rejected",
            }
            and route.get("goal_relation") in {
                "none", "progress", "status", "steer", "side-question",
            }
            and isinstance(route.get("rationale"), str)
            and bool(route.get("rationale"))
        )
        if valid:
            valid = CodexCliDriver._validate_evaluation_evidence(
                route["evaluation_evidence"]
            )
        if not valid:
            raise EvaluationIntegrityError("codex_route_schema_invalid")

    @staticmethod
    def _validate_evaluation_evidence(value: object) -> bool:
        if not isinstance(value, dict) or set(value) != {
            "classification",
            "authority",
            "profile_explain",
            "activation_status",
            "semantic_candidate_persisted",
        }:
            return False
        classification = value.get("classification")
        authority = value.get("authority")
        profile = value.get("profile_explain")
        def valid_codes(codes: object, allowed: frozenset[str]) -> bool:
            return (
                isinstance(codes, list)
                and len(codes) <= 8
                and len(codes) == len(set(codes))
                and all(isinstance(item, str) and item in allowed for item in codes)
            )

        return bool(
            isinstance(classification, dict)
            and set(classification) == {"source", "reason_codes"}
            and classification.get("source") in _CLASSIFICATION_SOURCES
            and valid_codes(
                classification.get("reason_codes"),
                _CLASSIFICATION_REASON_CODES,
            )
            and isinstance(authority, dict)
            and set(authority) == {"mode", "native_goal_mutated"}
            and authority.get("mode") == "router-local"
            and isinstance(authority.get("native_goal_mutated"), bool)
            and isinstance(profile, dict)
            and set(profile) == {"status", "reason_codes"}
            and profile.get("status") in {"not-requested", "match", "miss"}
            and valid_codes(profile.get("reason_codes"), _PROFILE_REASON_CODES)
            and value.get("activation_status") == "unverified"
            and isinstance(value.get("semantic_candidate_persisted"), bool)
        )

    def _write_transcript(self, path: Path, payload: Mapping[str, object]) -> None:
        path.write_text(
            json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
            encoding="utf-8",
        )
        self._evidence_protector.protect_file(path)

    def _write_failure_diagnostic(
        self,
        path: Path,
        completed: subprocess.CompletedProcess[str],
    ) -> None:
        def sanitize(value: str) -> str:
            bounded = value[-16_384:]
            bounded = _SENSITIVE_FRAGMENT.sub("[REDACTED]", bounded)
            return _UNIX_PATH.sub("[LOCAL_PATH]", _WINDOWS_PATH.sub("[LOCAL_PATH]", bounded))

        path.write_text(json.dumps({
            "returncode": completed.returncode,
            "stderr": sanitize(completed.stderr or ""),
            "stdout": sanitize(completed.stdout or ""),
        }, ensure_ascii=False, sort_keys=True), encoding="utf-8")
        self._evidence_protector.protect_file(path)

    @staticmethod
    def _default_auth_source() -> Path:
        codex_home = os.environ.get("CODEX_HOME")
        return Path(codex_home) / "auth.json" if codex_home else Path.home() / ".codex" / "auth.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Workflow Skill Router Codex CLI evaluation driver", allow_abbrev=False,
    )
    parser.add_argument("--codex-executable", required=True, type=Path)
    parser.add_argument(
        "--output-schema",
        type=Path,
        default=ROOT / "evaluation" / "v2" / "schemas" / "codex-route-output.schema.json",
    )
    parser.add_argument(
        "--attempt-root",
        type=Path,
        default=ROOT / "dist" / "evaluation" / "v2" / "codex-attempts",
    )
    parser.add_argument("--timeout-seconds", type=int, default=120)
    parser.add_argument("--auth-source", type=Path)
    parser.add_argument("--model")
    parser.add_argument("--reasoning-effort", choices=("low", "medium", "high", "xhigh", "max"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    request = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    driver = CodexCliDriver(
        args.codex_executable,
        args.output_schema.resolve(),
        args.attempt_root.resolve(),
        timeout_seconds=args.timeout_seconds,
        auth_source=args.auth_source.resolve() if args.auth_source else None,
        model=args.model,
        reasoning_effort=args.reasoning_effort,
    )
    response = json.dumps(driver.handle(request), ensure_ascii=False, sort_keys=True).encode("utf-8")
    sys.stdout.buffer.write(response + b"\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
