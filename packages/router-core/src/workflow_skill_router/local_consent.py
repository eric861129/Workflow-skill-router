"""Router-local 輔助 Skill 同意流程：提案、核准與拒絕。"""

from __future__ import annotations

from datetime import UTC, datetime
import json
import re
import sqlite3

from workflow_skill_router.local_database import LocalDatabase
from workflow_skill_router.local_plans import LOCAL_RUNTIME_MODE, digest, stable_id
from workflow_skill_router.persistence.sqlite_store import (
    ConcurrencyConflict,
    IdempotencyConflict,
)
from workflow_skill_router.routing.consent import ConsentPolicyError
from workflow_skill_router.schemas.artifacts import canonical_json
from workflow_skill_router.service_models import SupportConsentResult


_SHA256 = re.compile(r"sha256:[0-9a-f]{64}")


class LocalConsentService:
    """每個提案都綁定 scope、revision 與 context；任一項漂移即失效。"""

    def __init__(self, database: LocalDatabase) -> None:
        self._database = database

    def propose(self, command) -> SupportConsentResult:
        support_skills = tuple(sorted(command.support_skill_ids))
        if not command.phase_id.strip() or not command.scope_anchor_id.strip():
            raise ConsentPolicyError("support proposal 必須綁定目前 Phase scope")
        if not command.primary_skill_id.strip():
            raise ConsentPolicyError("primary SKILL 不得為空")
        if not support_skills:
            raise ConsentPolicyError("support proposal 至少需要一個輔助 SKILL")
        if len(support_skills) > 3:
            raise ConsentPolicyError("每個 scope 最多三個不同的輔助 SKILL")
        if len(set(support_skills)) != len(support_skills):
            raise ConsentPolicyError("同一 capability 不可重複提案")
        if command.primary_skill_id in support_skills:
            raise ConsentPolicyError("primary SKILL 不可同時列為 support")
        if _SHA256.fullmatch(command.context_fingerprint) is None:
            raise ConsentPolicyError("context fingerprint 格式無效")

        request_document = {
            "actor": command.context.actor,
            "context_fingerprint": command.context_fingerprint,
            "goal_revision": command.goal_revision,
            "phase_id": command.phase_id,
            "plan_revision": command.plan_revision,
            "primary_skill_id": command.primary_skill_id,
            "runtime_policy_snapshot_id": command.context.runtime_policy_snapshot_id,
            "scope_anchor_id": command.scope_anchor_id,
            "session_id": command.context.session_id,
            "support_skill_ids": list(support_skills),
            "workflow_run_id": command.workflow_run_id,
        }
        request_digest = digest(canonical_json(request_document))
        now = datetime.now(UTC).isoformat()

        with self._database.write() as connection:
            existing = connection.execute(
                "SELECT * FROM local_support_consent_proposals "
                "WHERE session_id=? AND idempotency_key=?",
                (command.context.session_id, command.idempotency_key),
            ).fetchone()
            if existing is not None:
                if existing["request_digest"] != request_digest:
                    raise IdempotencyConflict(
                        "相同 idempotency key 不得對應不同 support proposal"
                    )
                return _consent_result(existing, replayed=True)

            plan = connection.execute(
                "SELECT * FROM local_control_plans "
                "WHERE workflow_run_id=? AND session_id=?",
                (command.workflow_run_id, command.context.session_id),
            ).fetchone()
            if plan is None:
                raise ConsentPolicyError("找不到目前 session 的 routing plan")
            if int(plan["state_version"]) != command.expected_state_version:
                raise ConcurrencyConflict(
                    f"expected={command.expected_state_version}, actual={plan['state_version']}"
                )
            if command.plan_revision != 1:
                raise ConcurrencyConflict(
                    f"expected_plan_revision={command.plan_revision}, actual=1"
                )
            planned_skills = tuple(json.loads(plan["explicit_skill_ids_json"]))
            if (
                plan["selection_mode"] != "explicit-locked"
                or plan["support_policy"] != "ask"
                or command.primary_skill_id not in planned_skills
            ):
                raise ConsentPolicyError(
                    "只有 explicit-locked 且允許詢問支援的 plan 可建立 proposal"
                )
            if plan["goal_binding_id"] is None and command.goal_revision is not None:
                raise ConsentPolicyError("非 Goal plan 不可帶 goal revision")
            if plan["goal_binding_id"] is not None and command.goal_revision is None:
                raise ConsentPolicyError("Goal plan 必須綁定 goal revision")
            duplicate = connection.execute(
                "SELECT status FROM local_support_consent_proposals "
                "WHERE workflow_run_id=? AND scope_anchor_id=? "
                "AND goal_revision IS ? AND plan_revision=? AND primary_skill_id=? "
                "AND support_skill_ids_json=? AND context_fingerprint=? LIMIT 1",
                (
                    command.workflow_run_id,
                    command.scope_anchor_id,
                    command.goal_revision,
                    command.plan_revision,
                    command.primary_skill_id,
                    canonical_json(list(support_skills)),
                    command.context_fingerprint,
                ),
            ).fetchone()
            if duplicate is not None:
                raise ConsentPolicyError(
                    "相同 scope 與 material context 的 support set 不得重複提案"
                )

            proposal_id = stable_id(
                "support-proposal",
                command.context.session_id,
                command.idempotency_key,
            )
            connection.execute(
                "INSERT INTO local_support_consent_proposals("
                "proposal_id,session_id,idempotency_key,request_digest,workflow_run_id,"
                "phase_id,scope_anchor_id,goal_binding_id,goal_revision,plan_revision,"
                "routing_envelope,selection_mode,primary_skill_id,support_skill_ids_json,"
                "context_fingerprint,status,decision_ref,state_version,actor,created_at,decided_at"
                ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', NULL, 1, ?, ?, NULL)",
                (
                    proposal_id,
                    command.context.session_id,
                    command.idempotency_key,
                    request_digest,
                    command.workflow_run_id,
                    command.phase_id,
                    command.scope_anchor_id,
                    plan["goal_binding_id"],
                    command.goal_revision,
                    command.plan_revision,
                    plan["routing_envelope"],
                    plan["selection_mode"],
                    command.primary_skill_id,
                    canonical_json(list(support_skills)),
                    command.context_fingerprint,
                    command.context.actor,
                    now,
                ),
            )
            stored = connection.execute(
                "SELECT * FROM local_support_consent_proposals WHERE proposal_id=?",
                (proposal_id,),
            ).fetchone()
        if stored is None:
            raise RuntimeError("persisted-support-proposal-unavailable")
        return _consent_result(stored, replayed=False)

    def transition(self, command) -> SupportConsentResult:
        if command.action not in {"approve", "reject"}:
            raise ConsentPolicyError("consent action 必須是 approve 或 reject")
        if _SHA256.fullmatch(command.current_context_fingerprint) is None:
            raise ConsentPolicyError("current context fingerprint 格式無效")
        request_document = {
            "action": command.action,
            "actor": command.context.actor,
            "current_context_fingerprint": command.current_context_fingerprint,
            "current_goal_revision": command.current_goal_revision,
            "current_phase_id": command.current_phase_id,
            "current_plan_revision": command.current_plan_revision,
            "current_scope_anchor_id": command.current_scope_anchor_id,
            "proposal_id": command.proposal_id,
            "runtime_policy_snapshot_id": command.context.runtime_policy_snapshot_id,
            "session_id": command.context.session_id,
        }
        request_digest = digest(canonical_json(request_document))
        now = datetime.now(UTC).isoformat()

        with self._database.write() as connection:
            replay = connection.execute(
                "SELECT * FROM local_support_consent_transitions "
                "WHERE session_id=? AND idempotency_key=?",
                (command.context.session_id, command.idempotency_key),
            ).fetchone()
            if replay is not None:
                if replay["request_digest"] != request_digest:
                    raise IdempotencyConflict(
                        "相同 idempotency key 不得對應不同 consent transition"
                    )
                stored = connection.execute(
                    "SELECT * FROM local_support_consent_proposals WHERE proposal_id=?",
                    (replay["proposal_id"],),
                ).fetchone()
                if stored is None:
                    raise RuntimeError("persisted-consent-transition-unavailable")
                return _consent_result(stored, replayed=True)

            proposal = connection.execute(
                "SELECT * FROM local_support_consent_proposals "
                "WHERE proposal_id=? AND session_id=?",
                (command.proposal_id, command.context.session_id),
            ).fetchone()
            if proposal is None:
                raise ConsentPolicyError("support proposal 不存在或不屬於目前 session")
            if int(proposal["state_version"]) != command.expected_state_version:
                raise ConcurrencyConflict(
                    f"expected={command.expected_state_version}, actual={proposal['state_version']}"
                )
            current_binding = (
                command.current_phase_id,
                command.current_scope_anchor_id,
                command.current_goal_revision,
                command.current_plan_revision,
                command.current_context_fingerprint,
            )
            proposal_binding = (
                proposal["phase_id"],
                proposal["scope_anchor_id"],
                proposal["goal_revision"],
                int(proposal["plan_revision"]),
                proposal["context_fingerprint"],
            )
            if current_binding != proposal_binding:
                raise ConcurrencyConflict("consent proposal 已因 scope、revision 或 context 漂移而失效")
            if proposal["status"] != "pending":
                raise ConcurrencyConflict("consent proposal 已完成，不可再次轉移")

            status = "approved" if command.action == "approve" else "rejected"
            decision_ref = stable_id(
                "consent-grant" if status == "approved" else "consent-rejection",
                command.context.session_id,
                command.idempotency_key,
            )
            changed = connection.execute(
                "UPDATE local_support_consent_proposals "
                "SET status=?,decision_ref=?,state_version=2,decided_at=? "
                "WHERE proposal_id=? AND state_version=1 AND status='pending'",
                (status, decision_ref, now, command.proposal_id),
            ).rowcount
            if changed != 1:
                raise ConcurrencyConflict("consent proposal compare-and-swap 失敗")
            connection.execute(
                "INSERT INTO local_support_consent_transitions("
                "transition_id,session_id,idempotency_key,request_digest,proposal_id,"
                "action,decision_ref,resulting_state_version,actor,created_at"
                ") VALUES (?, ?, ?, ?, ?, ?, ?, 2, ?, ?)",
                (
                    stable_id(
                        "consent-transition",
                        command.context.session_id,
                        command.idempotency_key,
                    ),
                    command.context.session_id,
                    command.idempotency_key,
                    request_digest,
                    command.proposal_id,
                    command.action,
                    decision_ref,
                    command.context.actor,
                    now,
                ),
            )
            stored = connection.execute(
                "SELECT * FROM local_support_consent_proposals WHERE proposal_id=?",
                (command.proposal_id,),
            ).fetchone()
        if stored is None:
            raise RuntimeError("persisted-consent-transition-unavailable")
        return _consent_result(stored, replayed=False)


def _consent_result(row: sqlite3.Row, *, replayed: bool) -> SupportConsentResult:
    status = row["status"]
    proposed_support = tuple(json.loads(row["support_skill_ids_json"]))
    return SupportConsentResult(
        status="proposal-required" if status == "pending" else status,
        proposal_id=row["proposal_id"],
        workflow_run_id=row["workflow_run_id"],
        phase_id=row["phase_id"],
        routing_envelope=row["routing_envelope"],
        selection_mode=row["selection_mode"],
        primary_skill=row["primary_skill_id"],
        support_skills=proposed_support if status != "rejected" else (),
        consent_action="proposal-required" if status == "pending" else status,
        goal_relation="progress" if row["goal_binding_id"] is not None else "none",
        decision_ref=row["decision_ref"],
        state_version=int(row["state_version"]),
        replayed=replayed,
        runtime_mode=LOCAL_RUNTIME_MODE,
    )


__all__ = ["LocalConsentService"]
