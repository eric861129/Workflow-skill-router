import { MEMORY_TOOL_NAMES } from "./memory-tool-schemas.js";
import { TOOL_INPUT_SHAPES } from "./tool-schemas.js";
import { TOOL_OUTPUT_SCHEMAS } from "./tool-output-schemas.js";


export const PUBLIC_TOOL_NAMES = [
  "sync_runtime_context", "plan_work", "propose_support_consent",
  "transition_support_consent", "get_next_work", "validate_route",
  "record_work_event", "evaluate_gate", "get_router_status",
  "run_model_evaluation", "compare_evaluations", "export_router_artifact",
  ...MEMORY_TOOL_NAMES,
] as const;

type PublicToolName = typeof PUBLIC_TOOL_NAMES[number];
type RuntimeRequirement =
  | "local-r0"
  | "conditional-local"
  | "verified-host"
  | "configured-adapter";

const TITLES: Record<PublicToolName, string> = {
  get_memory_status: "Get Workflow Memory Status",
  remember_workflow: "Remember Completed Workflow",
  record_route_feedback: "Record Typed Route Feedback",
  list_workflow_candidates: "List Workflow Memory Candidates",
  preview_profile_update: "Preview Bound Profile Update",
  transition_profile_update: "Apply Reviewed Profile Decision",
  rollback_profile_revision: "Propose Profile Revision Rollback",
  purge_workflow_memory: "Purge Explicit Workflow Memory Scope",

  sync_runtime_context: "Sync Runtime Capabilities",
  plan_work: "Plan Routed Work",
  propose_support_consent: "Propose Scoped Support",
  transition_support_consent: "Apply Support Consent",
  get_next_work: "Get Next Work Item",
  validate_route: "Validate Proposed Route",
  record_work_event: "Record Work Observation",
  evaluate_gate: "Evaluate Phase Gate",
  get_router_status: "Get Router Status",
  run_model_evaluation: "Run Sealed Model Evaluation",
  compare_evaluations: "Compare Evaluation Runs",
  export_router_artifact: "Export Reviewed Router Artifact",
};

const DESCRIPTIONS: Record<PublicToolName, string> = {
  get_memory_status: "Read the effective Workflow Memory policy (off by default) and a path-free history summary. Never creates or migrates Memory state.",
  remember_workflow: "Record one completed local Workflow under the current opt-in Memory policy, using only its retained routing context. May rebuild Candidates; never promotes Profiles or activates Skills.",
  record_route_feedback: "Record typed feedback on an existing Observation from the same Workflow session. Accepts no free text, raw objective, or Profile content.",
  list_workflow_candidates: "Read sanitized, Workspace-isolated Candidate evidence summaries with a result limit and truncation marker. Never rebuilds Candidates.",
  preview_profile_update: "Build a read-only Profile preview with semantic Diff, canonical JSON, Backtest, and Proposal Digest. Persists nothing; approval must bind this exact preview.",
  transition_profile_update: "Approve or reject the exact bound Profile preview. Local writes are versioned and atomic; workspace-file targets require verified Host write authority and otherwise fail closed.",
  rollback_profile_revision: "Create a reviewable rollback Proposal from a stored Revision. Writes no Profile: approve it with transition_profile_update; workspace files still require verified Host authority.",
  purge_workflow_memory: "Permanently delete an explicitly confirmed local Memory scope bound to the current summary Digest. Works after capture is disabled and never deletes user-owned Profiles; unsupported scopes return scope-not-available.",

  sync_runtime_context: "Synchronize a verified Host capability snapshot before routing or resuming. Requires verified-host authority; fails closed in the bundled local runtime.",
  plan_work: "Create or replay a durable Single, Phased, or Managed Goal plan by deterministic automatic classification, plus an optional deterministic Profile from user-owned configuration. Only objective is required. Returns the envelope, its sources, and planned Skill intent; activation remains unverified until Runtime Discovery supplies evidence. Explicit Skill Lock and consent still apply. Does not activate Skills, change a native Host Goal, or grant deployment or production authority.",
  propose_support_consent: "Persist one concrete Phase-scoped support Skill set for an explicit-locked plan before asking the user. Binds route, scope, revisions, and context.",
  transition_support_consent: "Apply the user's approve or reject decision to a persisted support proposal. Rejects stale scope, stale revisions, and conflicting replays.",
  get_next_work: "Return the ready or in-progress item of a Router-owned work graph with the state_version and required_check_ids for the next call (authority_mode=router-local, host_goal_mutated=false). Call it first when resuming. On decomposition-required with a null work_item nothing is executable: do not invent work_item_id or phase_id, or call record_work_event/evaluate_gate for it. Phased or Managed Goal execution needs a matching user-owned Profile Skill Tree, loaded through plan_work.routing_context with a trusted workspace root; otherwise report the limitation and stay advisory. Native Goal scheduling requires verified-host-scheduler; unsafe branches fail closed.",
  validate_route: "Validate a concrete route and proposed support against current policy, consent, risk, and runtime evidence. Requires verified-host snapshots and activation authority.",
  record_work_event: "Append user-or-agent-reported-local progress to a Router-owned work graph (host_transition_authorized=false). Native Goal work requires verified-event-store and activation-receipt-verifier. A missing graph asks for local creation or replay; unsafe branches fail closed.",
  evaluate_gate: "Evaluate a Phase gate of a Router-owned work graph from persisted local check IDs only (host_transition_authorized=false). A local pass is not Skill activation, Native Goal completion, deployment, or production approval. Native Goal gates require verified-evidence-store and gate-authority; unsafe branches fail closed.",
  get_router_status: "Read durable Router plan counts and native Goal status candidates from the bundled local control plane. Never changes the Host Goal.",
  run_model_evaluation: "Run fresh attempts of a sealed case through a server-configured adapter. Consumes quota, requires configured-adapter authority, and never accepts executable paths.",
  compare_evaluations: "Compare authorized baseline and candidate runs without fabricating missing metrics. Requires configured evidence; stays review-required until attested.",
  export_router_artifact: "Export a sanitized artifact from a validated comparison and optional trusted attestation. Requires configured-adapter evidence; cannot self-approve publication.",
};

const RUNTIME_REQUIREMENTS: Record<PublicToolName, RuntimeRequirement> = {
  get_memory_status: "local-r0",
  remember_workflow: "local-r0",
  record_route_feedback: "local-r0",
  list_workflow_candidates: "local-r0",
  preview_profile_update: "local-r0",
  transition_profile_update: "conditional-local",
  rollback_profile_revision: "conditional-local",
  purge_workflow_memory: "local-r0",

  sync_runtime_context: "verified-host",
  plan_work: "local-r0",
  propose_support_consent: "local-r0",
  transition_support_consent: "local-r0",
  get_next_work: "conditional-local",
  validate_route: "verified-host",
  record_work_event: "conditional-local",
  evaluate_gate: "conditional-local",
  get_router_status: "local-r0",
  run_model_evaluation: "configured-adapter",
  compare_evaluations: "configured-adapter",
  export_router_artifact: "configured-adapter",
};

const READ_ONLY = new Set<PublicToolName>([
  "get_memory_status", "list_workflow_candidates", "preview_profile_update",
  "get_next_work",
  "get_router_status",
  "compare_evaluations",
]);

// The local planning loop. The other tools need opt-in Workflow Memory, a verified Host,
// or a configured evaluation adapter, so a default local install cannot use them.
const CORE_TOOL_NAMES = new Set<PublicToolName>([
  "plan_work", "get_next_work", "record_work_event", "evaluate_gate", "get_router_status",
  "propose_support_consent", "transition_support_consent",
]);

export const TOOLSET_ENVIRONMENT_VARIABLE = "WORKFLOW_SKILL_ROUTER_TOOLS";

/**
 * Advertises only tools this installation can use, because every definition costs context in
 * every session. `all` advertises every public tool and `core` only the local planning loop.
 */
export function selectToolDefinitions(
  toolset: string | undefined,
  { memoryInUse = false }: { memoryInUse?: boolean } = {},
) {
  const mode = toolset?.trim().toLowerCase();
  if (mode === "all") return TOOL_DEFINITIONS;
  const memory = new Set<string>(memoryInUse && mode !== "core" ? MEMORY_TOOL_NAMES : []);
  return TOOL_DEFINITIONS.filter(({ name }) => CORE_TOOL_NAMES.has(name) || memory.has(name));
}

export const TOOL_DEFINITIONS = PUBLIC_TOOL_NAMES.map((name) => ({
  name,
  title: TITLES[name],
  description: DESCRIPTIONS[name],
  inputSchema: TOOL_INPUT_SHAPES[name],
  outputSchema: TOOL_OUTPUT_SCHEMAS[name].shape,
  annotations: {
    readOnlyHint: READ_ONLY.has(name),
    destructiveHint: name === "purge_workflow_memory",
    idempotentHint: true,
    openWorldHint: name === "run_model_evaluation",
  },
  runtimeRequirement: RUNTIME_REQUIREMENTS[name],
}));
