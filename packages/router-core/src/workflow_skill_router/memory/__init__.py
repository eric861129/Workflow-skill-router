"""Strict, default-off contracts for Adaptive Workflow Memory."""

from __future__ import annotations

from pathlib import Path

from workflow_skill_router._lazy import lazy_exports


__getattr__, __dir__, __all__ = lazy_exports(__name__, {
    "analytics": (
        "HistorySummary",
        "HistorySummaryQuery",
        "PurgeMemoryCommand",
        "PurgeMemoryResult",
        "RetentionResult",
    ),
    "backtest": ("BacktestSummary", "backtest_profile_update"),
    "candidates": (
        "CandidateEngine",
        "CandidateError",
        "PatternMetrics",
        "WorkflowCandidate",
        "WorkflowPattern",
        "automatic_promotion_reason_codes",
        "decode_workflow_candidate",
    ),
    "feedback": (
        "RecordRouteFeedbackCommand",
        "RecordRouteFeedbackResult",
        "RouteFeedback",
        "RouteFeedbackError",
        "decode_route_feedback",
    ),
    "managed_profiles": (
        "ManagedProfilePathError",
        "VerifiedWorkspaceIdentity",
        "managed_personal_profile_path",
        "managed_workspace_profile_path",
        "verify_workspace_root",
    ),
    "materializer": ("ProfileMaterializationError", "ProfileMaterializer"),
    "migrator": ("MemoryMigration", "MemoryMigrationError", "migrate_memory_store"),
    "models": (
        "AutomaticPromotionNotification",
        "AutomaticPromotionResult",
        "MemoryMode",
        "MemoryPolicy",
        "MemoryPolicyError",
        "MemoryScope",
    ),
    "observations": (
        "MatcherSeed",
        "ObservationEligibility",
        "RouteObservation",
        "RouteObservationError",
        "RouteObservationPhase",
        "build_route_observation",
        "decode_route_observation",
        "evaluate_observation_eligibility",
    ),
    "policy": ("decode_memory_policy", "decode_policy_text", "memory_policy_document"),
    "policy_io": (
        "MemoryPolicyRepository",
        "PolicyLoadResult",
        "PolicySource",
        "default_router_data_dir",
    ),
    "policy_resolver": ("EffectiveMemoryPolicy", "resolution_steps", "resolve_effective_policy"),
    "profile_diff": (
        "ProfileDiffError",
        "SemanticDiffEntry",
        "SemanticProfileDiff",
        "build_profile_document",
        "diff_profiles",
    ),
    "proposals": (
        "ProfileProposalError",
        "ProfileUpdateProposal",
        "create_profile_update_proposal",
        "create_profile_update_proposal_from_document",
        "decode_profile_update_proposal",
        "transition_profile_update",
    ),
    "revisions": (
        "ProfileRevision",
        "ProfileRevisionError",
        "ProfileRevisionStore",
        "ProfileTarget",
        "ProfileWriteAuthority",
        "create_profile_revision",
        "decode_profile_revision",
    ),
    "safe_yaml": ("parse_safe_yaml",),
    "service": (
        "MemoryCommandConflict",
        "RememberWorkflowCommand",
        "RememberWorkflowResult",
        "WorkflowMemoryService",
    ),
    "store": (
        "MEMORY_DATABASE_NAME",
        "MemoryPolicySnapshot",
        "MemoryPolicySnapshotError",
        "MemoryStore",
        "MemoryStoreError",
        "decode_memory_policy_snapshot",
    ),
    "workflow_reader": (
        "CompletedWorkflowPhase",
        "CompletedWorkflowReader",
        "CompletedWorkflowSnapshot",
        "MemoryRequestContext",
        "WorkflowReadError",
    ),
})
__all__ += ["memory_database_path"]


def memory_database_path(data_dir: Path) -> Path:
    """Return the fixed Memory database path without touching the filesystem."""

    from .store import MEMORY_DATABASE_NAME

    return Path(data_dir).expanduser() / "memory" / MEMORY_DATABASE_NAME
