"""Bundled R0 控制平面：規劃工作並把其餘工具委派給專責服務。"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime
from functools import cached_property
from pathlib import Path
import re
import sqlite3

from workflow_skill_router.local_consent import LocalConsentService
from workflow_skill_router.local_database import LocalDatabase
from workflow_skill_router.local_plans import (
    LOCAL_RUNTIME_MODE,
    digest,
    expected_work_items,
    legacy_plan_request_digest,
    plan_result,
    stable_id,
    validate_plan_graph,
)
from workflow_skill_router.local_progress import LocalProgressService
from workflow_skill_router.local_work import (
    ROUTER_LOCAL_PHASE_COMPLETION_CHECK_ID,
    LocalWorkGraphCorruption,
    build_local_work_items,
    persist_local_work_graph,
)
from workflow_skill_router.persistence.migrator import migrate
from workflow_skill_router.persistence.sqlite_store import (
    ConcurrencyConflict,
    IdempotencyConflict,
)
from workflow_skill_router.profiles.resolver import (
    ResolvedProfileRoute,
    RoutingMatchContext,
    resolve_layered_profile_route,
)
from workflow_skill_router.profiles.storage import RoutingProfileRepository
from workflow_skill_router.routing.directives import DirectiveAmbiguityError, resolve_directive
from workflow_skill_router.routing.models import (
    DirectiveInput,
    GoalRelation,
    RequestDecision,
    RoutingEnvelope,
    RuntimeMode,
    UserDirective,
)
from workflow_skill_router.routing.profiler import (
    decide_request,
    resolve_classification_source,
)
from workflow_skill_router.routing.task_signal_analyzer import (
    TaskSignalAnalysis,
    analyze_task_signals,
)
from workflow_skill_router.runtime_readiness import CapabilityUnavailable
from workflow_skill_router.schemas.artifacts import canonical_json
from workflow_skill_router.service_models import (
    EvaluateGateResult,
    LocalRecordWorkEventResult,
    NextWorkResult,
    PlannedSkillPhase,
    PlanWorkResult,
    RouterStatusView,
    SupportConsentResult,
)


_ROUTING_IDENTIFIER = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")


@dataclass(frozen=True, slots=True)
class _PlannedRoute:
    """一次規劃的完整路由決定；保存與重播只依賴這份結果。"""

    decision: RequestDecision
    directive: UserDirective
    analysis: TaskSignalAnalysis
    routing_envelope: str
    classification_source: str
    route_source: str = "builtin-default"
    activation_status: str = "not-planned"
    profile_ids: tuple[str, ...] = ()
    profile_digest: str | None = None
    matched_rule_id: str | None = None
    matched_keywords: tuple[str, ...] = ()
    matched_domains: tuple[str, ...] = ()
    matched_tags: tuple[str, ...] = ()
    profile_warnings: tuple[str, ...] = ()
    skill_ids: tuple[str, ...] = ()
    skill_tree: tuple[PlannedSkillPhase, ...] = ()


class LocalControlPlaneService:
    """提供可持久化的 R0 規劃；需主機驗證的執行能力維持關閉。"""

    runtime_profile = "bundled-local-r0"

    def __init__(self, database: Path) -> None:
        self._database = LocalDatabase(database)
        migrate(database)
        self._progress = LocalProgressService(self._database)
        self._consent = LocalConsentService(self._database)

    def keep_database_open(self) -> None:
        """長駐 bridge 啟動時呼叫，避免每次工具呼叫都觸發 checkpoint。"""

        self._database.keep_open()

    def close(self) -> None:
        self._database.close()

    # --- Workflow Memory -------------------------------------------------------

    @cached_property
    def _memory_tools(self):
        # Workflow Memory 預設關閉；第一次呼叫 Memory 工具時才載入，不讓每次啟動都付出成本。
        from workflow_skill_router.memory.service import WorkflowMemoryService
        from workflow_skill_router.memory.tool_api import MemoryToolAdapter

        return MemoryToolAdapter(WorkflowMemoryService(self._database.path))

    def get_memory_status(self, command):
        return self._memory_tools.get_memory_status(command)

    def remember_workflow(self, command):
        return self._memory_tools.remember_workflow(command)

    def record_route_feedback(self, command):
        return self._memory_tools.record_route_feedback(command)

    def list_workflow_candidates(self, command):
        return self._memory_tools.list_workflow_candidates(command)

    def preview_profile_update(self, command):
        return self._memory_tools.preview_profile_update(command)

    def transition_profile_update(self, command):
        return self._memory_tools.transition_profile_update(command)

    def rollback_profile_revision(self, command):
        return self._memory_tools.rollback_profile_revision(command)

    def purge_workflow_memory(self, command):
        return self._memory_tools.purge_workflow_memory(command)

    # --- 規劃 ------------------------------------------------------------------

    def plan_work(self, command) -> PlanWorkResult:
        objective = command.objective.strip()
        if not objective:
            raise ValueError("objective 不得為空")
        if command.expected_state_version != 0:
            raise ConcurrencyConflict(
                f"expected={command.expected_state_version}, actual=0"
            )
        directive = resolve_directive(DirectiveInput(
            text=objective,
            explicit_skill_ids=command.explicit_skill_ids,
            skill_semantics_hint=command.explicit_semantics,
            requested_work_mode_hint=command.requested_work_mode,
        ))
        if command.requested_work_mode is None:
            directive = replace(directive, requested_work_mode=None)
        _validate_routing_context(command.routing_context)
        _validate_phases(command, directive)

        route = self._resolve_route(command, objective, directive)
        objective_digest = digest(objective)
        request_digest = _plan_request_digest(command, directive, objective_digest)
        created_at = datetime.now(UTC).isoformat()
        with self._database.write() as connection:
            plan = connection.execute(
                "SELECT * FROM local_control_plans "
                "WHERE session_id=? AND idempotency_key=?",
                (command.context.session_id, command.idempotency_key),
            ).fetchone()
            if plan is None:
                plan = _create_plan(
                    connection, command, route, objective_digest, request_digest, created_at
                )
            else:
                plan = _replay_plan(
                    connection, plan, command, directive, objective_digest, request_digest, created_at
                )
        return plan_result(plan)

    def _resolve_route(self, command, objective: str, directive: UserDirective) -> _PlannedRoute:
        context = command.routing_context
        analysis = analyze_task_signals(
            objective,
            trusted_domains=context.domains,
            trusted_tags=context.tags,
        )
        goal_relation = (
            GoalRelation.PROGRESS
            if command.goal_binding_id is not None
            else GoalRelation.NONE
        )
        decision = decide_request(
            goal_relation, analysis.signals, directive, RuntimeMode.SKILL_ONLY
        )
        if decision.routing is None:
            raise RuntimeError("planning-routing-profile-unavailable")
        if command.phases and decision.routing.envelope is RoutingEnvelope.SINGLE:
            # 呼叫端已經列出階段，等同要求 phased；managed-goal 的判斷則保留。
            directive = replace(directive, requested_work_mode=RoutingEnvelope.PHASED)
            decision = decide_request(
                goal_relation, analysis.signals, directive, RuntimeMode.SKILL_ONLY
            )
        route = _PlannedRoute(
            decision=decision,
            directive=directive,
            analysis=analysis,
            routing_envelope=decision.routing.envelope.value,
            classification_source=resolve_classification_source(
                goal_relation, directive, decision
            ),
            skill_ids=directive.explicit_skills,
            skill_tree=_caller_phases(command.phases, directive.explicit_skills),
        )
        if directive.explicit_skills:
            # 使用者明確指定的 Skill 永遠優先，不讀取任何 Profile。
            return replace(
                route, route_source="user-explicit", activation_status="intended-unverified"
            )
        workspace_root = (
            None if context.workspace_root is None else Path(context.workspace_root)
        )
        layers = RoutingProfileRepository(self._database.path.parent).load_ranked_layers(
            workspace_root=workspace_root
        )
        resolved = resolve_layered_profile_route(
            layers.layers,
            objective=objective,
            default_work_mode=route.routing_envelope,
            context=RoutingMatchContext(
                domains=context.domains,
                tags=context.tags,
                current_phase_id=context.current_phase_id,
                lock_work_mode=(
                    command.requested_work_mode is not None
                    or command.goal_binding_id is not None
                ),
            ),
        )
        route = replace(route, profile_warnings=layers.warnings)
        return route if resolved is None else _apply_profile(route, resolved)

    # --- 查詢與委派 -------------------------------------------------------------

    def get_router_status(self, query) -> RouterStatusView:
        clauses = ["session_id=?"]
        values: list[object] = [query.context.session_id]
        if query.workflow_run_id is not None:
            clauses.append("workflow_run_id=?")
            values.append(query.workflow_run_id)
        if query.goal_binding_id is not None:
            clauses.append("goal_binding_id=?")
            values.append(query.goal_binding_id)
        with self._database.read() as connection:
            row = connection.execute(
                "SELECT COALESCE(SUM(created_work_items), 0) "
                f"FROM local_control_plans WHERE {' AND '.join(clauses)}",
                tuple(values),
            ).fetchone()
        return RouterStatusView(
            query.goal_binding_id,
            query.workflow_run_id,
            int(row[0]) if row is not None else 0,
            None,
            False,
        )

    def require_local_capability(self, tool_name: str, command) -> None:
        if tool_name in {"transition_profile_update", "rollback_profile_revision"}:
            self._memory_tools.require_local_capability(tool_name, command)
        elif tool_name in {"get_next_work", "record_work_event", "evaluate_gate"}:
            self._progress.require_local_plan(command, tool_name)
        else:
            raise CapabilityUnavailable.for_tool(tool_name)

    def get_next_work(self, query) -> NextWorkResult:
        return self._progress.next_work(query)

    def record_work_event(self, command) -> LocalRecordWorkEventResult:
        return self._progress.record(command)

    def evaluate_gate(self, command) -> EvaluateGateResult:
        return self._progress.evaluate_gate(command)

    def propose_support_consent(self, command) -> SupportConsentResult:
        return self._consent.propose(command)

    def transition_support_consent(self, command) -> SupportConsentResult:
        return self._consent.transition(command)

    def __getattr__(self, name):
        def unavailable(command):
            del command
            raise RuntimeError("verified-runtime-initialization-required")

        return unavailable


def _validate_routing_context(context) -> None:
    for field_name, values in (("domains", context.domains), ("tags", context.tags)):
        if len(values) > 32 or len(set(values)) != len(values):
            raise ValueError(f"routing_context.{field_name} 必須唯一且最多 32 項")
        if any(not _is_routing_identifier(value) for value in values):
            raise ValueError(f"routing_context.{field_name} 含有無效識別值")
    if context.current_phase_id is not None and not _is_routing_identifier(
        context.current_phase_id
    ):
        raise ValueError("routing_context.current_phase_id 格式無效")


def _validate_phases(command, directive: UserDirective) -> None:
    if not command.phases:
        return
    if (
        not 2 <= len(command.phases) <= 12
        or len(set(command.phases)) != len(command.phases)
        or not all(_is_routing_identifier(phase_id) for phase_id in command.phases)
    ):
        raise DirectiveAmbiguityError(
            "phases 必須是 2 到 12 個不重複的識別值", reason="phases-invalid"
        )
    if command.goal_binding_id is not None:
        raise DirectiveAmbiguityError(
            "Native Goal 的工作由 Host 排程", reason="phases-conflict-with-goal"
        )
    if directive.requested_work_mode is RoutingEnvelope.SINGLE:
        raise DirectiveAmbiguityError(
            "single 只有一個工作項目", reason="phases-conflict-with-single"
        )


def _caller_phases(
    phase_ids: tuple[str, ...], explicit_skills: tuple[str, ...]
) -> tuple[PlannedSkillPhase, ...]:
    """把呼叫端列出的階段變成依序執行的 Phase，不替它們推測 Skill。"""

    # 只指定一個 Skill 時它適用於每個階段；指定多個時無從得知分工，留給進入階段時決定。
    primary = explicit_skills[0] if len(explicit_skills) == 1 else None
    return tuple(
        PlannedSkillPhase(phase_id, primary, (), ROUTER_LOCAL_PHASE_COMPLETION_CHECK_ID)
        for phase_id in phase_ids
    )


def _is_routing_identifier(value: object) -> bool:
    return isinstance(value, str) and _ROUTING_IDENTIFIER.fullmatch(value) is not None


def _is_default_routing_context(context) -> bool:
    return (
        context.workspace_root is None
        and not context.domains
        and not context.tags
        and context.current_phase_id is None
    )


def _workspace_digest(context) -> str | None:
    if context.workspace_root is None:
        return None
    return digest(str(Path(context.workspace_root).expanduser().resolve()))


def _apply_profile(route: _PlannedRoute, resolved: ResolvedProfileRoute) -> _PlannedRoute:
    return replace(
        route,
        classification_source=(
            "profile-route"
            if resolved.work_mode != route.routing_envelope
            else route.classification_source
        ),
        routing_envelope=resolved.work_mode,
        route_source=resolved.route_source,
        activation_status=resolved.activation_status,
        profile_ids=resolved.applied_profile_ids,
        profile_digest=resolved.profile_digest,
        matched_rule_id=resolved.matched_rule_id,
        matched_keywords=resolved.matched_objective_keywords,
        matched_domains=resolved.matched_domains,
        matched_tags=resolved.matched_tags,
        skill_ids=resolved.current_skill_ids,
        skill_tree=tuple(
            PlannedSkillPhase(
                phase.phase_id,
                phase.primary_skill_id,
                phase.support_skill_ids,
                phase.exit_gate,
            )
            for phase in resolved.skill_tree
        ),
    )


def _plan_request_digest(command, directive: UserDirective, objective_digest: str) -> str:
    context = command.routing_context
    document = {
        "actor": command.context.actor,
        "correlation_id": command.correlation_id,
        "explicit_semantics": _semantics(directive),
        "explicit_skill_ids": list(directive.explicit_skills),
        "goal_binding_id": command.goal_binding_id,
        "objective_digest": objective_digest,
        "requested_work_mode": command.requested_work_mode,
        "routing_context": {
            "current_phase_id": context.current_phase_id,
            "domains": list(context.domains),
            "tags": list(context.tags),
            "workspace_root_digest": _workspace_digest(context),
        },
        "runtime_policy_snapshot_id": command.context.runtime_policy_snapshot_id,
        "session_id": command.context.session_id,
    }
    if command.phases:
        # 只在有值時加入，舊版寫入的 plan 才能用相同 digest 重播。
        document["phases"] = list(command.phases)
    return digest(canonical_json(document))


def _semantics(directive: UserDirective) -> str | None:
    return None if directive.explicit_semantics is None else directive.explicit_semantics.value


def _create_plan(
    connection: sqlite3.Connection,
    command,
    route: _PlannedRoute,
    objective_digest: str,
    request_digest: str,
    created_at: str,
) -> sqlite3.Row:
    session_id = command.context.session_id
    workflow_run_id = stable_id("workflow", session_id, command.idempotency_key)
    work_graph_id = stable_id("work-graph", session_id, command.idempotency_key)
    items = build_local_work_items(
        workflow_run_id=workflow_run_id,
        work_graph_id=work_graph_id,
        routing_envelope=route.routing_envelope,
        goal_binding_id=command.goal_binding_id,
        planned_skill_tree=route.skill_tree,
        planned_skill_ids=route.skill_ids,
    )
    context = command.routing_context
    record = {
        "plan_id": stable_id("plan", session_id, command.idempotency_key),
        "session_id": session_id,
        "actor": command.context.actor,
        "runtime_policy_snapshot_id": command.context.runtime_policy_snapshot_id,
        "idempotency_key": command.idempotency_key,
        "request_digest": request_digest,
        "workflow_run_id": workflow_run_id,
        "work_graph_id": work_graph_id,
        "goal_binding_id": command.goal_binding_id,
        "objective_digest": objective_digest,
        "routing_envelope": route.routing_envelope,
        "selection_mode": route.decision.routing.skill_policy.value,
        "support_policy": route.directive.support_policy.value,
        "support_consent_required": 0,
        "explicit_skill_ids_json": canonical_json(list(route.directive.explicit_skills)),
        "explicit_semantics": _semantics(route.directive),
        "route_source": route.route_source,
        "routing_profile_ids_json": canonical_json(list(route.profile_ids)),
        "routing_profile_digest": route.profile_digest,
        "matched_profile_rule_id": route.matched_rule_id,
        "planned_skill_ids_json": canonical_json(list(route.skill_ids)),
        "planned_skill_tree_json": canonical_json(
            [phase.to_dict() for phase in route.skill_tree]
        ),
        "activation_status": route.activation_status,
        "profile_warnings_json": canonical_json(list(route.profile_warnings)),
        "classification_source": route.classification_source,
        "classification_confidence": route.analysis.confidence,
        "classifier_revision": route.analysis.classifier_revision,
        "classification_reason_codes_json": canonical_json(list(route.analysis.reason_codes)),
        "routing_domains_json": canonical_json(list(context.domains)),
        "routing_tags_json": canonical_json(list(context.tags)),
        "workspace_identity_digest": _workspace_digest(context),
        "profile_objective_keywords_json": canonical_json(list(route.matched_keywords)),
        "profile_domains_json": canonical_json(list(route.matched_domains)),
        "profile_tags_json": canonical_json(list(route.matched_tags)),
        "created_work_items": len(items),
        "local_work_graph_version": 1,
        "state_version": 1,
        "created_at": created_at,
    }
    connection.execute(
        f"INSERT INTO local_control_plans({','.join(record)}) "
        f"VALUES ({','.join('?' for _ in record)})",
        tuple(record.values()),
    )
    persisted_count = persist_local_work_graph(
        connection,
        session_id=session_id,
        work_graph_id=work_graph_id,
        items=items,
        actor=command.context.actor,
        created_at=created_at,
    )
    connection.execute(
        "UPDATE local_control_plans SET created_work_items=? "
        "WHERE workflow_run_id=? AND local_work_graph_version=1",
        (persisted_count, workflow_run_id),
    )
    plan = connection.execute(
        "SELECT * FROM local_control_plans WHERE workflow_run_id=?",
        (workflow_run_id,),
    ).fetchone()
    if plan is None:
        raise RuntimeError("persisted-plan-unavailable")
    # 寫入後立刻以讀回的內容驗證，確保 commit 的 plan 之後一定能重播。
    validate_plan_graph(connection, plan)
    return plan


def _replay_plan(
    connection: sqlite3.Connection,
    plan: sqlite3.Row,
    command,
    directive: UserDirective,
    objective_digest: str,
    request_digest: str,
    created_at: str,
) -> sqlite3.Row:
    if plan["request_digest"] != request_digest and (
        command.phases
        or not _is_default_routing_context(command.routing_context)
        or plan["request_digest"]
        != legacy_plan_request_digest(command, directive, objective_digest)
    ):
        raise IdempotencyConflict("相同 idempotency key 不得對應不同規劃請求")
    if plan["actor"] != command.context.actor:
        raise LocalWorkGraphCorruption("local-work-graph-corruption: plan-actor")
    if int(plan["local_work_graph_version"]) == 0:
        plan = _upgrade_legacy_plan(connection, plan, created_at)
    validate_plan_graph(connection, plan)
    return plan


def _upgrade_legacy_plan(
    connection: sqlite3.Connection,
    plan: sqlite3.Row,
    created_at: str,
) -> sqlite3.Row:
    """為沒有 work graph 的舊 plan 補上內容；已有殘留資料時視為毀損。"""

    existing_count = connection.execute(
        "SELECT COUNT(*) FROM local_work_items WHERE workflow_run_id=?",
        (plan["workflow_run_id"],),
    ).fetchone()
    if existing_count is None or int(existing_count[0]) != 0:
        raise LocalWorkGraphCorruption("local-work-graph-corruption: legacy-marker")
    persisted_count = persist_local_work_graph(
        connection,
        session_id=plan["session_id"],
        work_graph_id=plan["work_graph_id"],
        items=expected_work_items(plan),
        actor=plan["actor"],
        created_at=created_at,
    )
    connection.execute(
        "UPDATE local_control_plans SET created_work_items=?,"
        "local_work_graph_version=1 WHERE plan_id=? "
        "AND local_work_graph_version=0",
        (persisted_count, plan["plan_id"]),
    )
    upgraded = connection.execute(
        "SELECT * FROM local_control_plans WHERE plan_id=?",
        (plan["plan_id"],),
    ).fetchone()
    if upgraded is None:
        raise LocalWorkGraphCorruption("local-work-graph-corruption: legacy-plan")
    return upgraded


__all__ = ["LOCAL_RUNTIME_MODE", "LocalControlPlaneService"]
