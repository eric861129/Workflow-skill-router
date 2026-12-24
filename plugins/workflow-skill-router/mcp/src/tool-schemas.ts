import { z } from "zod";
import { MEMORY_INPUT_SHAPES } from "./memory-tool-schemas.js";
export { MEMORY_INPUT_SCHEMAS } from "./memory-tool-schemas.js";


const context = z.object({
  session_id: z.string().min(1).describe("Stable session ID."),
  actor: z.string().min(1).describe("Requesting user or Host actor."),
  runtime_policy_snapshot_id: z.string().min(1).describe("Host policy snapshot ID."),
}).strict().describe("Host-supplied request context.");

const mutation = {
  context,
  expected_state_version: z.number().int().nonnegative().describe("Expected state version (compare-and-swap)."),
  idempotency_key: z.string().min(1).describe("Stable key; reuse it only to replay the same command."),
  correlation_id: z.string().min(1).describe("Public-safe trace ID."),
};
const sha256Fingerprint = z.string().regex(
  /^sha256:[0-9a-f]{64}$/,
  "Must be a lowercase SHA-256 fingerprint.",
);
const control = { context };
// 與 Core codec 的六種 observation 對齊，避免模型猜測欄位或混用本機與 Host 證據。
const workObservation = z.union([
  z.object({
    work_item_id: z.string(),
    transition: z.enum(["start", "submit", "pause", "resume", "fail"]),
    check_ids: z.array(z.string()),
    reported_outcome: z.string().nullable(),
  }).strict().describe("Router-local progress; check_ids lists checks actually completed."),
  z.object({ capability_id: z.string(), activation_receipt_ref: z.string() }).strict(),
  z.object({ gate_id: z.string(), evidence_kind: z.string(), evidence_receipt_ref: z.string() }).strict(),
  z.object({ action_digest: z.string(), intent_receipt_ref: z.string() }).strict(),
  z.object({ intent_id: z.string(), action_digest: z.string(), outcome_receipt_ref: z.string() }).strict(),
  z.object({ reason_code: z.string(), blocker_ref: z.string() }).strict(),
]).describe("Exactly one shape. Receipt-bearing shapes still require verified Host authority.");
const agentSnapshot = z.object({
  schema_id: z.string().describe("Snapshot schema ID."),
  schema_version: z.string().describe("Snapshot schema version."),
  artifact_kind: z.string().describe("Artifact discriminator."),
  runtime_revision: z.string().describe("Host-observed runtime revision."),
  capabilities: z.array(z.object({
    canonical_id: z.string().describe("Canonical capability ID."),
    kind: z.string().describe("Skill, Plugin, MCP tool, or app."),
    display_name: z.string().describe("Display name."),
    exposure: z.string().describe("How the runtime exposes it."),
    aliases: z.array(z.string()).describe("Other observed IDs."),
  }).strict()).describe("Directly observed capabilities."),
}).strict();
const routingIdentifier = z.string().regex(/^[a-z0-9][a-z0-9._-]{0,63}$/);
const routingIdentifiers = z.array(routingIdentifier).max(32)
  .refine((values) => new Set(values).size === values.length, "Routing identifiers must be unique.");
const routingContext = z.object({
  workspace_root: z.string().min(1).nullable().describe(
    "Authorized workspace root whose Profile may load: .codex/workflow-skill-router.json for Codex, or .claude/ before .codex/ for Claude Code.",
  ),
  domains: routingIdentifiers.describe("Domain IDs for Profile matching."),
  tags: routingIdentifiers.describe("Task tags for Profile matching."),
  current_phase_id: routingIdentifier.nullable().describe(
    "Current Phase; only its Primary and support Skills become current intent.",
  ),
}).strict();
export const PLAN_WORK_INPUT_SCHEMA = z.object({
  ...mutation,
  objective: z.string().min(1).describe("The outcome the user asked for, in their own words."),
  goal_binding_id: z.string().nullable().describe("Native Goal this request progresses or steers, else null."),
  requested_work_mode: z.enum(["single", "phased", "managed-goal"]).nullable().describe("Envelope requested by the user; null classifies automatically."),
  explicit_skill_ids: z.array(z.string()).describe("Skills the user named, protected by Explicit Skill Lock; [] plans automatically. Use skill:<name> or a bare Skill name; other forms are rejected."),
  explicit_semantics: z.enum(["use", "only", "all"]).nullable().describe("How named Skills constrain routing; null without a lock."),
  routing_context: routingContext.optional().describe(
    "Optional Profile matching context; grants no authority.",
  ),
}).strict().superRefine((value, context) => {
  if (value.explicit_skill_ids.length === 0 && value.explicit_semantics !== null) {
    context.addIssue({
      code: "custom",
      path: ["explicit_semantics"],
      message: "explicit_semantics requires at least one explicit_skill_id.",
    });
  }
});

export const TOOL_INPUT_SHAPES = {
  ...MEMORY_INPUT_SHAPES,
  sync_runtime_context: z.object({
    ...mutation,
    intent: z.object({
      host_snapshot_ref: z.string().nullable().describe("Verified Host snapshot, or null."),
      plugin_handshake_ref: z.string().nullable().describe("Verified Plugin handshake, or null."),
      agent_runtime_snapshot: agentSnapshot.describe("Agent-observed runtime capabilities."),
    }).strict().describe("Runtime Discovery inputs."),
  }).strict().shape,
  plan_work: PLAN_WORK_INPUT_SCHEMA.shape,
  propose_support_consent: z.object({
    ...mutation,
    workflow_run_id: z.string().min(1).describe("Explicit-locked workflow plan."),
    phase_id: z.string().min(1).describe("Current Phase the proposal is scoped to."),
    scope_anchor_id: z.string().min(1).describe("Scope anchor of the current Phase."),
    goal_revision: z.number().int().nonnegative().nullable().describe("Native Goal revision, or null."),
    plan_revision: z.number().int().positive().describe("Current plan revision."),
    primary_skill_id: z.string().min(1).describe("User-locked primary Skill."),
    support_skill_ids: z.array(z.string().min(1)).min(1).max(3).describe("Distinct supporting Skills for this Phase."),
    context_fingerprint: sha256Fingerprint.describe("Context fingerprint; a change invalidates consent."),
  }).strict().shape,
  transition_support_consent: z.object({
    ...mutation,
    proposal_id: z.string().min(1).describe("Support proposal being decided."),
    action: z.enum(["approve", "reject"]).describe("The user's decision."),
    current_phase_id: z.string().min(1).describe("Current Phase."),
    current_scope_anchor_id: z.string().min(1).describe("Current scope anchor."),
    current_goal_revision: z.number().int().nonnegative().nullable().describe("Native Goal revision, or null."),
    current_plan_revision: z.number().int().positive().describe("Current plan revision."),
    current_context_fingerprint: sha256Fingerprint.describe("Current context fingerprint."),
  }).strict().shape,
  get_next_work: z.object({
    ...control,
    workflow_run_id: z.string().min(1).describe("Workflow run ID."),
  }).strict().shape,
  validate_route: z.object({
    ...mutation,
    route_proposal: z.record(z.string(), z.unknown()).describe("Complete route proposal."),
    capability_snapshot_id: z.string().min(1).describe("Verified capability snapshot."),
    policy_revision: z.number().int().nonnegative().describe("Expected routing policy revision."),
  }).strict().shape,
  record_work_event: z.object({
    ...mutation,
    workflow_run_id: z.string().min(1).describe("Workflow run ID."),
    phase_id: z.string().min(1).describe("Phase ID."),
    observation: workObservation,
    activation_receipt_ref: z.string().nullable().describe("Single-use activation receipt; null for router-local progress."),
  }).strict().shape,
  evaluate_gate: z.object({
    ...mutation,
    workflow_run_id: z.string().min(1).describe("Workflow run ID."),
    phase_id: z.string().min(1).describe("Phase ID."),
    expected_plan_revision: z.number().int().nonnegative().describe("Current plan revision."),
    expected_evidence_digest: z.string().min(1).describe("For router-local work: sha256: plus the SHA-256 of this compact, sorted-key UTF-8 JSON: {\"evidence_class\":\"user-or-agent-reported-local\",\"persisted_check_ids\":[...sorted persisted check IDs...]}. Check IDs come from the Profile phase exit_gate, or router-local-single-completed for Single work without a Profile. Never invent evidence or use a command-output hash."),
    evidence_refs: z.array(z.string()).describe("Evidence references; [] for router-local gates."),
  }).strict().shape,
  get_router_status: z.object({
    ...control,
    goal_binding_id: z.string().nullable().describe("Native Goal filter, or null."),
    workflow_run_id: z.string().nullable().describe("Workflow run filter, or null."),
  }).strict().shape,
  run_model_evaluation: z.object({
    ...control,
    authorization_ref: z.string().min(1).describe("Authorization selecting a configured adapter."),
    sealed_case_ref: z.string().min(1).describe("Sealed evaluation package."),
    repeats: z.number().int().min(1).describe("Fresh attempts per case."),
    idempotency_key: z.string().min(1).describe("Stable replay key."),
    correlation_id: z.string().min(1).describe("Public-safe trace ID."),
  }).strict().shape,
  compare_evaluations: z.object({
    ...control,
    authorization_ref: z.string().min(1).describe("Authorization for this comparison."),
    baseline_run_id: z.string().min(1).describe("Completed baseline run."),
    candidate_run_id: z.string().min(1).describe("Completed candidate run."),
    idempotency_key: z.string().min(1).describe("Stable replay key."),
    correlation_id: z.string().min(1).describe("Public-safe trace ID."),
  }).strict().shape,
  export_router_artifact: z.object({
    ...control,
    authorization_ref: z.string().min(1).describe("Authorization for this export."),
    comparison_ref: z.string().min(1).describe("Validated comparison."),
    export_kind: z.string().min(1).describe("Sanitized export format."),
    attestation_ref: z.string().nullable().describe("Trusted attestation, or null for review-required output."),
    idempotency_key: z.string().min(1).describe("Stable replay key."),
    correlation_id: z.string().min(1).describe("Public-safe trace ID."),
  }).strict().shape,
} as const;
