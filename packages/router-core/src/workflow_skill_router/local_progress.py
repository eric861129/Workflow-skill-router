"""Router-local work graph 的排程、進度回報與 exit gate。

這裡的證據一律是 `user-or-agent-reported-local`；不授權任何 Host 狀態轉移。
"""

from __future__ import annotations

from datetime import UTC, datetime
import json
import re
import sqlite3

from workflow_skill_router.local_database import LocalDatabase
from workflow_skill_router.local_plans import (
    expected_check_ids,
    load_local_plan,
    validate_plan_graph,
)
from workflow_skill_router.local_work import (
    LocalWorkGraphCorruption,
    append_local_transition,
    local_evidence_digest,
    local_transition_target,
    next_ready_local_work_item,
    replay_local_transition,
)
from workflow_skill_router.persistence.sqlite_store import (
    ConcurrencyConflict,
    IdempotencyConflict,
)
from workflow_skill_router.service_models import (
    EvaluateGateResult,
    LocalRecordWorkEventResult,
    NextWorkResult,
)
from workflow_skill_router.workflow.local_observations import (
    LOCAL_PROGRESS_TRANSITIONS,
    LocalObservationPolicyError,
    LocalProgressObservation,
)


_ROUTING_IDENTIFIER = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_SHA256 = re.compile(r"sha256:[0-9a-f]{64}")


class LocalProgressService:
    def __init__(self, database: LocalDatabase) -> None:
        self._database = database

    def require_local_plan(self, command, tool_name: str) -> None:
        with self._database.read() as connection:
            load_local_plan(connection, command, tool_name)

    def next_work(self, query) -> NextWorkResult:
        state_version: int | None = None
        required_check_ids: tuple[str, ...] = ()
        with self._database.read() as connection:
            plan, items = load_local_plan(connection, query, "get_next_work")
            status, work_item = next_ready_local_work_item(items)
            if work_item is not None:
                # 直接附上下一次呼叫需要的值，呼叫端不必猜測版本或檢查項目。
                row = connection.execute(
                    "SELECT state_version FROM local_work_items WHERE work_item_id=?",
                    (work_item.work_item_id,),
                ).fetchone()
                state_version = int(row["state_version"])
                required_check_ids = expected_check_ids(plan).get(work_item.phase_id, ())
        refresh_requirements = (
            ("local-work-graph-decomposition-required",)
            if status == "decomposition-required"
            else ()
        )
        return NextWorkResult(
            status=status,
            refresh_requirements=refresh_requirements,
            work_item=work_item,
            authority_mode="router-local",
            host_goal_mutated=False,
            state_version=state_version,
            required_check_ids=required_check_ids,
        )

    def record(self, command) -> LocalRecordWorkEventResult:
        observation = command.observation
        if (
            not isinstance(observation, LocalProgressObservation)
            or command.activation_receipt_ref is not None
        ):
            raise LocalObservationPolicyError(
                "router-local-recording-rejects-formal-or-receipt-observation"
            )
        if (
            isinstance(command.expected_state_version, bool)
            or not isinstance(command.expected_state_version, int)
            or not isinstance(observation.work_item_id, str)
            or not isinstance(observation.transition, str)
            or not isinstance(observation.check_ids, tuple)
        ):
            raise LocalObservationPolicyError("invalid-local-progress-command")
        if observation.transition not in LOCAL_PROGRESS_TRANSITIONS:
            raise LocalObservationPolicyError("unknown-local-transition")
        if (
            not observation.work_item_id.strip()
            or len(observation.check_ids) > 32
            or len(set(observation.check_ids)) != len(observation.check_ids)
            or any(
                not isinstance(check_id, str)
                or _ROUTING_IDENTIFIER.fullmatch(check_id) is None
                for check_id in observation.check_ids
            )
            or (
                observation.reported_outcome is not None
                and (
                    not isinstance(observation.reported_outcome, str)
                    or not observation.reported_outcome.strip()
                    or len(observation.reported_outcome) > 2048
                )
            )
        ):
            raise LocalObservationPolicyError("invalid-local-progress-observation")

        now = datetime.now(UTC).isoformat()
        with self._database.write() as connection:
            plan, items = load_local_plan(connection, command, "record_work_event")
            item = next(
                (candidate for candidate in items
                 if candidate.work_item_id == observation.work_item_id),
                None,
            )
            if item is None or item.workflow_run_id != command.workflow_run_id:
                raise LocalObservationPolicyError("local-work-item-cross-workflow")
            if item.phase_id != command.phase_id:
                raise LocalObservationPolicyError("local-work-item-phase-drift")

            required_check_ids = expected_check_ids(plan).get(item.phase_id, ())
            unknown_check_ids = set(observation.check_ids) - set(required_check_ids)
            if unknown_check_ids:
                raise LocalObservationPolicyError("unknown-local-check-id")
            if observation.transition != "submit" and observation.check_ids:
                raise LocalObservationPolicyError(
                    "local-checks-only-accepted-on-submit"
                )
            satisfied_dependency_ids: tuple[str, ...] = ()
            if observation.transition == "start":
                status_by_id = {
                    candidate.work_item_id: candidate.status
                    for candidate in items
                }
                if any(
                    status_by_id.get(dependency_id) != "completed"
                    for dependency_id in item.dependency_ids
                ):
                    raise LocalObservationPolicyError(
                        "local-work-item-dependencies-incomplete"
                    )
                satisfied_dependency_ids = item.dependency_ids
            document: dict[str, object] = {
                "kind": "local-progress",
                "work_item_id": observation.work_item_id,
                "transition": observation.transition,
                "check_ids": list(observation.check_ids),
                "reported_outcome": observation.reported_outcome,
                "satisfied_dependency_ids": list(satisfied_dependency_ids),
                "authority_mode": "router-local",
                "evidence_class": "user-or-agent-reported-local",
                "host_transition_authorized": False,
            }
            replay = replay_local_transition(
                connection,
                session_id=command.context.session_id,
                actor=command.context.actor,
                workflow_run_id=command.workflow_run_id,
                work_item_id=observation.work_item_id,
                expected_state_version=command.expected_state_version,
                idempotency_key=command.idempotency_key,
                observation_document=document,
            )
            if replay is None:
                row = connection.execute(
                    "SELECT status,state_version FROM local_work_items "
                    "WHERE work_item_id=? AND workflow_run_id=?",
                    (observation.work_item_id, command.workflow_run_id),
                ).fetchone()
                if row is None:
                    raise LocalObservationPolicyError("local-work-item-unavailable")
                if int(row["state_version"]) != command.expected_state_version:
                    raise ConcurrencyConflict(
                        f"expected={command.expected_state_version}, actual={row['state_version']}"
                    )
                to_status = local_transition_target(
                    row["status"], observation.transition
                )
                replay = append_local_transition(
                    connection,
                    session_id=command.context.session_id,
                    actor=command.context.actor,
                    workflow_run_id=command.workflow_run_id,
                    work_item_id=observation.work_item_id,
                    transition_kind=observation.transition,
                    from_status=row["status"],
                    to_status=to_status,
                    expected_state_version=command.expected_state_version,
                    idempotency_key=command.idempotency_key,
                    observation_document=document,
                    created_at=now,
                )
                validate_plan_graph(connection, plan)
        return LocalRecordWorkEventResult(
            event_ids=(replay.transition_id,),
            resulting_state_version=replay.resulting_state_version,
            replayed=replay.replayed,
            authority_mode="router-local",
            evidence_class="user-or-agent-reported-local",
            host_transition_authorized=False,
        )

    def evaluate_gate(self, command) -> EvaluateGateResult:
        if (
            isinstance(command.expected_state_version, bool)
            or not isinstance(command.expected_state_version, int)
            or isinstance(command.expected_plan_revision, bool)
            or not isinstance(command.expected_plan_revision, int | None)
            or not isinstance(command.evidence_refs, tuple)
            or not isinstance(command.expected_evidence_digest, str | None)
            or (
                command.expected_evidence_digest is not None
                and _SHA256.fullmatch(command.expected_evidence_digest) is None
            )
        ):
            raise LocalObservationPolicyError("invalid-local-gate-command")
        if command.evidence_refs:
            raise LocalObservationPolicyError(
                "router-local-gate-rejects-formal-evidence-refs"
            )
        now = datetime.now(UTC).isoformat()
        with self._database.write() as connection:
            plan, items = load_local_plan(connection, command, "evaluate_gate")
            persisted_plan_revision = int(plan["state_version"])
            # 省略 plan revision 或 evidence digest 時，仍由必填的 expected_state_version 防止漂移：
            # 每次提交檢查都會推進 state version。
            if command.expected_plan_revision not in (None, persisted_plan_revision):
                raise ConcurrencyConflict(
                    "expected_plan_revision="
                    f"{command.expected_plan_revision}, actual={persisted_plan_revision}"
                )
            matching = tuple(
                item for item in items if item.phase_id == command.phase_id
            )
            if len(matching) != 1:
                raise LocalObservationPolicyError("local-gate-phase-drift")
            item = matching[0]
            required_check_ids = expected_check_ids(plan).get(item.phase_id, ())
            if not required_check_ids:
                raise LocalObservationPolicyError("local-exit-gate-unconfigured")
            existing_replay = connection.execute(
                "SELECT observation_json FROM local_work_transitions "
                "WHERE session_id=? AND idempotency_key=?",
                (command.context.session_id, command.idempotency_key),
            ).fetchone()
            replay = None
            if existing_replay is not None:
                if existing_replay["observation_json"] is None:
                    raise IdempotencyConflict(
                        "相同 idempotency key 不得對應不同 Router-local gate"
                    )
                try:
                    document = json.loads(existing_replay["observation_json"])
                except (TypeError, ValueError, json.JSONDecodeError) as error:
                    raise LocalWorkGraphCorruption(
                        "local-work-graph-corruption: gate-replay"
                    ) from error
                if (
                    not isinstance(document, dict)
                    or document.get("kind") != "local-gate"
                    or document.get("work_item_id") != item.work_item_id
                    or document.get("phase_id") != command.phase_id
                    or tuple(document.get("required_check_ids", ()))
                    != required_check_ids
                    or command.expected_plan_revision
                    not in (None, document.get("expected_plan_revision"))
                    or command.expected_evidence_digest
                    not in (None, document.get("evidence_digest"))
                ):
                    raise IdempotencyConflict(
                        "相同 idempotency key 不得對應不同 Router-local gate"
                    )
                replay = replay_local_transition(
                    connection,
                    session_id=command.context.session_id,
                    actor=command.context.actor,
                    workflow_run_id=command.workflow_run_id,
                    work_item_id=item.work_item_id,
                    expected_state_version=command.expected_state_version,
                    idempotency_key=command.idempotency_key,
                    observation_document=document,
                )
            if replay is None:
                persisted_check_ids = _persisted_check_ids(
                    connection, item.work_item_id
                )
                evidence_digest = local_evidence_digest(persisted_check_ids)
                if command.expected_evidence_digest not in (None, evidence_digest):
                    raise ConcurrencyConflict("local-evidence-digest-changed")
                failures = tuple(
                    f"missing-local-check:{check_id}"
                    for check_id in required_check_ids
                    if check_id not in persisted_check_ids
                )
                passed = not failures
                document = {
                    "kind": "local-gate",
                    "work_item_id": item.work_item_id,
                    "phase_id": item.phase_id,
                    "required_check_ids": list(required_check_ids),
                    "persisted_check_ids": list(persisted_check_ids),
                    "passed": passed,
                    "failures": list(failures),
                    "evidence_digest": evidence_digest,
                    "expected_plan_revision": persisted_plan_revision,
                    "authority_mode": "router-local",
                    "evidence_class": "user-or-agent-reported-local",
                    "host_transition_authorized": False,
                }
                row = connection.execute(
                    "SELECT status,state_version FROM local_work_items "
                    "WHERE work_item_id=? AND workflow_run_id=?",
                    (item.work_item_id, command.workflow_run_id),
                ).fetchone()
                if row is None:
                    raise LocalObservationPolicyError("local-work-item-unavailable")
                if int(row["state_version"]) != command.expected_state_version:
                    raise ConcurrencyConflict(
                        f"expected={command.expected_state_version}, actual={row['state_version']}"
                    )
                if row["status"] != "verifying":
                    raise LocalObservationPolicyError(
                        "local-gate-requires-verifying-item"
                    )
                replay = append_local_transition(
                    connection,
                    session_id=command.context.session_id,
                    actor=command.context.actor,
                    workflow_run_id=command.workflow_run_id,
                    work_item_id=item.work_item_id,
                    transition_kind="gate-pass" if passed else "gate-fail",
                    from_status="verifying",
                    to_status="completed" if passed else "verifying",
                    expected_state_version=command.expected_state_version,
                    idempotency_key=command.idempotency_key,
                    observation_document=document,
                    created_at=now,
                )
                validate_plan_graph(connection, plan)
        stored = replay.observation_document
        return EvaluateGateResult(
            status="evaluated-local",
            passed=bool(stored["passed"]),
            failures=tuple(stored["failures"]),
            evidence_digest=str(stored["evidence_digest"]),
            resulting_state_version=replay.resulting_state_version,
            replayed=replay.replayed,
        )


def _persisted_check_ids(
    connection: sqlite3.Connection,
    work_item_id: str,
) -> tuple[str, ...]:
    rows = connection.execute(
        "SELECT observation_json FROM local_work_transitions "
        "WHERE work_item_id=? AND observation_json IS NOT NULL "
        "ORDER BY resulting_state_version",
        (work_item_id,),
    ).fetchall()
    check_ids: list[str] = []
    for row in rows:
        try:
            document = json.loads(row["observation_json"])
        except (TypeError, ValueError, json.JSONDecodeError) as error:
            raise LocalWorkGraphCorruption(
                "local-work-graph-corruption: local-check-observation"
            ) from error
        if (
            isinstance(document, dict)
            and document.get("kind") == "local-progress"
            and document.get("transition") == "submit"
        ):
            check_ids.extend(document["check_ids"])
    return tuple(sorted(set(check_ids)))


__all__ = ["LocalProgressService"]
