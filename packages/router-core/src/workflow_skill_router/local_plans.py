"""Router-local plan 紀錄：識別、重建與完整性驗證。"""

from __future__ import annotations

import hashlib
import json
import sqlite3

from workflow_skill_router.local_work import (
    LocalWorkGraphCorruption,
    LocalWorkItem,
    build_local_work_items,
    expected_local_check_ids,
    validate_local_work_graph,
)
from workflow_skill_router.profiles.contract import is_canonical_skill_id
from workflow_skill_router.runtime_readiness import CapabilityUnavailable
from workflow_skill_router.schemas.artifacts import canonical_json
from workflow_skill_router.service_models import (
    ClassificationDecisionView,
    PlannedSkillPhase,
    PlanWorkResult,
)


LOCAL_RUNTIME_MODE = "mcp-local-control-plane"


def digest(value: str) -> str:
    return "sha256:" + hashlib.sha256(value.encode("utf-8")).hexdigest()


def stable_id(prefix: str, session_id: str, idempotency_key: str) -> str:
    identity = hashlib.sha256(
        f"{session_id}\0{idempotency_key}".encode("utf-8")
    ).hexdigest()[:32]
    return f"{prefix}:{identity}"


def legacy_plan_request_digest(command, directive, objective_digest: str) -> str:
    """Recreate the beta.1 request digest for idempotent plan replay."""

    document = {
        "actor": command.context.actor,
        "correlation_id": command.correlation_id,
        "explicit_semantics": (
            None if directive.explicit_semantics is None
            else directive.explicit_semantics.value
        ),
        "explicit_skill_ids": list(directive.explicit_skills),
        "goal_binding_id": command.goal_binding_id,
        "objective_digest": objective_digest,
        "requested_work_mode": command.requested_work_mode,
        "runtime_policy_snapshot_id": command.context.runtime_policy_snapshot_id,
        "session_id": command.context.session_id,
    }
    return digest(canonical_json(document))


def planned_tree(row: sqlite3.Row) -> tuple[PlannedSkillPhase, ...]:
    return tuple(
        PlannedSkillPhase(
            phase["phase_id"],
            phase["primary_skill_id"],
            tuple(phase["support_skill_ids"]),
            phase["exit_gate"],
        )
        for phase in json.loads(row["planned_skill_tree_json"])
    )


def planned_skill_ids(row: sqlite3.Row) -> tuple[str, ...]:
    """讀取並驗證持久化的 Skill ID，避免重播時改寫 Router-owned 圖。"""

    try:
        skill_ids = json.loads(row["planned_skill_ids_json"])
    except (TypeError, ValueError, json.JSONDecodeError) as error:
        raise LocalWorkGraphCorruption(
            "local-work-graph-corruption: planned-skill-ids"
        ) from error
    if (
        not isinstance(skill_ids, list)
        or any(not is_canonical_skill_id(skill_id) for skill_id in skill_ids)
        or len(set(skill_ids)) != len(skill_ids)
    ):
        raise LocalWorkGraphCorruption(
            "local-work-graph-corruption: planned-skill-ids"
        )
    return tuple(skill_ids)


def expected_work_items(
    row: sqlite3.Row,
) -> tuple[LocalWorkItem, ...]:
    return build_local_work_items(
        workflow_run_id=row["workflow_run_id"],
        work_graph_id=row["work_graph_id"],
        routing_envelope=row["routing_envelope"],
        goal_binding_id=row["goal_binding_id"],
        planned_skill_tree=planned_tree(row),
        planned_skill_ids=planned_skill_ids(row),
    )


def expected_check_ids(
    row: sqlite3.Row,
) -> dict[str, tuple[str, ...]]:
    return expected_local_check_ids(
        routing_envelope=row["routing_envelope"],
        goal_binding_id=row["goal_binding_id"],
        planned_skill_tree=planned_tree(row),
    )


def plan_result(row: sqlite3.Row) -> PlanWorkResult:
    return PlanWorkResult(
        status="planned-local-control",
        workflow_run_id=row["workflow_run_id"],
        work_graph_id=row["work_graph_id"],
        created_work_items=int(row["created_work_items"]),
        routing_envelope=row["routing_envelope"],
        selection_mode=row["selection_mode"],
        support_consent_required=bool(row["support_consent_required"]),
        planned_skill_ids=tuple(json.loads(row["planned_skill_ids_json"])),
        runtime_mode=LOCAL_RUNTIME_MODE,
        route_source=row["route_source"],
        routing_profile_ids=tuple(json.loads(row["routing_profile_ids_json"])),
        routing_profile_digest=row["routing_profile_digest"],
        matched_profile_rule_id=row["matched_profile_rule_id"],
        planned_skill_tree=planned_tree(row),
        activation_status=row["activation_status"],
        profile_warnings=tuple(json.loads(row["profile_warnings_json"])),
        classification=ClassificationDecisionView(
            source=row["classification_source"],
            confidence=row["classification_confidence"],
            classifier_revision=row["classifier_revision"],
            reason_codes=tuple(
                json.loads(row["classification_reason_codes_json"])
            ),
        ),
    )


def validate_plan_graph(
    connection: sqlite3.Connection,
    plan: sqlite3.Row,
) -> tuple[LocalWorkItem, ...]:
    """依持久化的 plan 重建預期內容，並與實際 work graph 完整比對。"""

    return validate_local_work_graph(
        connection,
        workflow_run_id=plan["workflow_run_id"],
        work_graph_id=plan["work_graph_id"],
        expected_count=int(plan["created_work_items"]),
        expected_items=expected_work_items(plan),
        session_id=plan["session_id"],
        expected_actor=plan["actor"],
        expected_check_ids_by_phase=expected_check_ids(plan),
        expected_plan_revision=int(plan["state_version"]),
    )


# 工具無法在本機 plan 上執行時的公開說明：
# (沒有 plan, 尚未升級的舊 plan, Goal 需要的能力, Goal 的替代做法)
_LOCAL_PLAN_CONDITIONS = {
    "get_next_work": (
        "Create or replay a Router-owned local work graph in this session.",
        "Replay or create the Router-owned local work graph before scheduling.",
        ("verified-host-scheduler",),
        "Continue this native Goal through the verified host scheduler.",
    ),
    "record_work_event": (
        "Create or replay a Router-owned local work graph in this session "
        "before reporting local progress.",
        "Replay or create the Router-owned local work graph before "
        "reporting local progress.",
        ("verified-event-store", "activation-receipt-verifier"),
        "Retain the observation locally and report it only through a verified host.",
    ),
    "evaluate_gate": (
        "Create or replay a Router-owned local work graph in this session "
        "before evaluating a local gate.",
        "Replay or create the Router-owned local work graph before "
        "evaluating a local gate.",
        ("verified-evidence-store", "gate-authority"),
        "Keep the gate pending until verified evidence and state are available.",
    ),
}


def load_local_plan(
    connection: sqlite3.Connection,
    request,
    tool_name: str,
) -> tuple[sqlite3.Row, tuple[LocalWorkItem, ...]]:
    """讀取屬於目前 session 的 plan，驗證 work graph，並拒絕 Host 擁有的 Goal。"""

    missing, legacy, goal_capabilities, goal_fallback = _LOCAL_PLAN_CONDITIONS[tool_name]
    plan = connection.execute(
        "SELECT * FROM local_control_plans WHERE workflow_run_id=? "
        "AND session_id=? AND actor=? AND runtime_policy_snapshot_id=?",
        (
            request.workflow_run_id,
            request.context.session_id,
            request.context.actor,
            request.context.runtime_policy_snapshot_id,
        ),
    ).fetchone()
    if plan is None:
        raise CapabilityUnavailable.for_local_condition(
            tool_name,
            required_capabilities=("router-owned-work-graph",),
            fallback_action=missing,
        )
    graph_version = int(plan["local_work_graph_version"])
    if graph_version != 1:
        graph_rows = connection.execute(
            "SELECT "
            "(SELECT COUNT(*) FROM local_work_items WHERE workflow_run_id=?)"
            "+(SELECT COUNT(*) FROM local_work_transitions WHERE workflow_run_id=?)",
            (plan["workflow_run_id"], plan["workflow_run_id"]),
        ).fetchone()
        if graph_version != 0 or int(graph_rows[0]) != 0:
            raise LocalWorkGraphCorruption("local-work-graph-corruption: version-marker")
        raise CapabilityUnavailable.for_local_condition(
            tool_name,
            required_capabilities=("router-owned-work-graph",),
            fallback_action=legacy,
        )
    items = validate_plan_graph(connection, plan)
    if plan["goal_binding_id"] is not None:
        raise CapabilityUnavailable.for_local_condition(
            tool_name,
            required_capabilities=goal_capabilities,
            fallback_action=goal_fallback,
        )
    return plan, items


__all__ = [
    "LOCAL_RUNTIME_MODE",
    "digest",
    "expected_check_ids",
    "expected_work_items",
    "legacy_plan_request_digest",
    "load_local_plan",
    "plan_result",
    "planned_skill_ids",
    "planned_tree",
    "stable_id",
    "validate_plan_graph",
]
