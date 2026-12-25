# Workflow Skill Router V2 architecture overview

This document gives maintainers one compact map of the V2 trust and execution boundaries. User-facing tutorials live under `site/src/content/docs/`; this page does not duplicate them.

## Decision records

- [ADR 0001: V2-first public surface](../adr/0001-v2-first-public-surface.md) defines the Plugin/MCP-first product, the supported SKILL-only fallback, and the V1 recovery boundary.
- [ADR 0002: Release assets outside Git](../adr/0002-release-assets-outside-git.md) defines source-built packages, provenance, channel behavior, and the separation between product and persisted-schema versions.
- [ADR 0003: Deterministic support consent](../adr/0003-deterministic-support-consent-state-machine.md) moves explicit-lock support decisions from model route rewriting into a persisted fail-closed MCP state machine.
- [ADR 0004: Explainable classification and runtime modes](../adr/0004-explainable-classification-and-runtime-modes.md) freezes classification provenance, local-versus-Host authority, and runtime readiness boundaries.
- [ADR 0007: Run phases that the caller lists](../adr/0007-run-caller-supplied-phases.md) lets a phased plan run without a Profile.
- [ADR 0006: List usable tools and derive bookkeeping fields](../adr/0006-list-usable-tools-and-derive-bookkeeping.md) limits the default tool list and makes session and replay fields optional.

## System context

```mermaid
flowchart LR
    User["Developer"] --> Codex["Codex host"]
    Codex --> Skill["Workflow Router SKILL"]
    Codex --> Plugin["Workflow Router Plugin"]
    Plugin --> MCP["MCP JSON-RPC transport"]
    MCP --> Core["Router core"]
    Core --> Local["Local R0 SQLite state"]
    Core --> Host["Verified host ports"]
    Core --> Eval["Configured evaluation adapter"]
    Host --> Evidence["Authoritative state and evidence stores"]
```

## Containers and authority

| Container | Responsibility | Authority limit |
| --- | --- | --- |
| SKILL fallback | Instruction-only classification, consent policy, usage disclosure | Cannot claim durable state, host exposure, or `hybrid-full` |
| Plugin transport | Loads canonical SKILL, MCP bundle, and Python runtime | Installation does not grant runtime or production permission |
| Router core | Capability merge, envelope policy, phase/Goal state, evidence contracts | Accepts authority only through verified ports and receipts |
| Bundled local R0 control plane | Persists plans, Phase-scoped support proposals, consent transitions, status, and bounded Router-owned work-loop state | Does not validate protected routes or claim Native Goal authority |
| Verified host adapters | Supply authoritative snapshots, scheduler, stores, and activation preflight | Host-owned; model input cannot construct these ports |
| Evaluation adapters | Run sealed fresh attempts and store evidence | Executable configuration is server-owned and quota-gated |

## Runtime Capability Discovery

Discovery merges filesystem metadata, Plugin handshake facts, agent observations, and host evidence without treating them as equally authoritative. The resulting snapshot records availability by risk, provenance, freshness, compatibility, authentication, and content identity. See `site/src/content/docs/concepts/runtime-capability-discovery.md`.

## Routing and state

Classification happens before execution work. Goal status and side questions are control/read-only requests. Native Goal progress or steer establishes the outer `managed-goal` envelope; the Router never mutates native Codex Goal from local state. For a detached request or the current work item, the Router then considers `requested_work_mode`, the deterministic structural analyzer, a deterministic Profile route, and the builtin fallback, in that order.

The analyzer revision is `deterministic-objective-v3`. It records `classification_source` and `classification_reason_codes` so the result is explainable and replayable. It analyzes bounded structural signals; it does not understand every task semantically and never authorizes Skills, tools, or side effects. A semantic adapter may suggest a candidate but cannot directly rewrite a persisted route.

`deterministic-objective-v3` extracts requested actions rather than counting keywords, and ignores nouns, negated actions, and subordinate clauses. Long-running work needs two independent structural signals, such as several repositories plus sessions to resume; a repair or question that only describes such a system stays small. Released `v2.1.x` uses `deterministic-objective-v2`. Existing records retain their original classifier revision on replay. See the [labelled corpus and its limits](../../evaluation/v2/classifier/README.md).

Explicit user-selected SKILLs create a lock; Router-recommended support needs consent only when it falls outside that lock. The phase state machine derives transitions from observations, state versions, plan revisions, evidence digests, and side-effect outcomes.

Support consent uses a narrower local state machine: `pending -> approved | rejected`. The model may classify the user's intent, but it cannot replace the proposal's primary SKILL, support set, Phase scope, Goal revision, plan revision, or context fingerprint during transition.

Managed Goal orchestration maintains a dependency graph but never mutates the native Codex Goal directly. It produces host-safe status candidates backed by evidence. See the routing, phase, and Goal concepts in `site/src/content/docs/concepts/`.

### Previous release (`published-v2.0.2`)

`v2.0.2` has 12 tools: **4 always local-ready + 3 Router-owned conditional-local**, 2 verified-Host-required, and 3 configured-adapter-required. The release includes the local work loop, but not the later Adaptive Workflow Memory implementation.

### v2.1.x, v2.2.x, and development branch (`development-main`)

`v2.1.0` adds 8 Memory tools, for 20 total; Memory is default-off. This table describes `v2.1.2`, `v2.2.x`, and the current checkout. Since `v2.2.0` the server lists only the tools an installation can use: the seven planning tools by default, the Memory tools once a personal Memory policy or Memory history exists, and all 20 with `WORKFLOW_SKILL_ROUTER_TOOLS=all`.

| Availability | Tools | Conditions |
| --- | --- | --- |
| `local-ready` (10) | `plan_work`, `propose_support_consent`, `transition_support_consent`, `get_router_status`, `get_memory_status`, `remember_workflow`, `record_route_feedback`, `list_workflow_candidates`, `preview_profile_update`, `purge_workflow_memory` | Local tools still enforce input, policy, and confirmation requirements; readiness is not blanket side-effect authorization. |
| `conditional-local` (5) | `get_next_work`, `record_work_event`, `evaluate_gate`, `transition_profile_update`, `rollback_profile_revision` | Requires a Router-owned graph or a policy-bound local Profile operation; local work-loop calls report `authority_mode=router-local`. `get_next_work` reports `host_goal_mutated=false`; event and gate calls report `host_transition_authorized=false`. |
| `verified-host-required` (2) | `sync_runtime_context`, `validate_route` | Verified Host authority remains mandatory. |
| `configured-adapter-required` (3) | `run_model_evaluation`, `compare_evaluations`, `export_router_artifact` | A configured evaluation adapter and authorization remain mandatory. |

| Condition | `get_next_work` | `record_work_event` | `evaluate_gate` |
| --- | --- | --- | --- |
| Valid Router-owned graph | Router-local result | Router-local report | Router-local advisory gate |
| Native Goal | `verified-host-scheduler` | `verified-event-store` + `activation-receipt-verifier` | `verified-evidence-store` + `gate-authority` |
| Missing graph | `router-owned-work-graph`; create or replay locally | `router-owned-work-graph`; create or replay locally | `router-owned-work-graph`; create or replay locally |
| Corrupt graph | Sanitized `internal-error` | Sanitized `internal-error` | Sanitized `internal-error` |

Fail-closed examples:

- In `v2.0.2`, `v2.1.0`, `v2.1.1`, `v2.1.2`, `v2.2.0`, `v2.2.1`, and development main, Native Goal work returns each tool's verified-Host requirement and leaves Goal state unchanged.
- Missing graphs request local creation or replay; corrupt graphs return only a sanitized `internal-error` correlation.
- A missing activation receipt prevents a Host transition even if a Router-local advisory gate passed.
- A semantic route candidate remains advisory and cannot replace the persisted deterministic route.

## Stores and replay

- SQLite event storage uses append-only workflow events, idempotency keys, and compare-and-swap versions.
- Projections rebuild derived workflow, phase, and Goal views from events.
- Artifacts are content-addressed; restricted evidence requires a verified protector. Evaluation raw/checkpoint artifacts use a pre-protected `restricted/` directory, while only sanitized aggregate diagnostics remain in the public output root.
- Local R0 plans store objective digests, not plaintext objectives.
- Plugin state lives outside the Plugin cache so upgrades do not erase audit history.

## Evaluation boundary

Contract fixtures are T0 compatibility evidence. Behavior and Outcome evidence require fresh isolated attempts through a configured adapter, sealed scoring material, paired manifests, and human/trusted attestation. Reference-driver output never becomes real-model proof. See `site/src/content/docs/concepts/evaluation-evidence.md`.

## Version boundaries

The public Plugin and release packages use product SemVer. Persisted artifacts and runtime contracts use independent schema identifiers. Advancing the product from alpha to beta does not silently rewrite stored data or declare a schema migration; a schema version changes only with an explicit compatibility decision and migration path.

## Focused verification

```powershell
$env:PYTHONPATH = (Resolve-Path "packages/router-core/src").Path
python -m unittest discover -s packages/router-core/tests -v
python -m unittest tests/test_runtime_reproducibility.py tests/test_v2_demo_data.py -v
python scripts/check-doc-parity.py
```
