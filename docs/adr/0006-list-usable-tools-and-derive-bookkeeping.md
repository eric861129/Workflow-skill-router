# ADR 0006: List usable tools and derive bookkeeping fields

- Status: Accepted
- Date: 2026-12-25

## Context

Every MCP tool definition takes context in every session, whether or not the tool can be used. The bundled runtime listed 20 tools, or 44.0 KB. Five of them always fail closed there, because they need a verified Host or an evaluation adapter. Eight belong to Workflow Memory, which is off until the user adds a policy.

Each call also asked the agent for values that it does not know. It had to invent a session, a policy snapshot, an idempotency key, and a correlation ID, and it had to compute a SHA-256 digest before it could evaluate a gate. An agent that reused an invented key by mistake got a conflict, and one that forgot its session could not continue its plan.

## Decision

1. The server lists the seven planning tools by default. It adds the Memory tools when a personal Memory policy or Memory history exists, so stored data can always be inspected and purged. `WORKFLOW_SKILL_ROUTER_TOOLS=all` lists every public tool, and `core` never adds Memory.
2. Listing a tool is not an authorization. Policy, consent, authority, and readiness checks are unchanged, and `doctor` still reports all 20 tools.
3. Bookkeeping fields are optional at the MCP boundary only. The Router Core still receives complete commands. A value that the caller sends is never changed.
4. An omitted session is a hash of the trusted workspace roots, so a later process can continue the same plan. Separate sessions in one workspace share it; a plan is still addressed by its `workflow_run_id`.
5. An omitted idempotency key is derived from the content only when the command is bound to a state version, because then an identical command is a retry. A new plan, or a Memory command without that binding, gets a new key.
6. Claims about work are never filled in. `submit` must state its `check_ids`, `evaluate_gate` must state the state version, and consent still needs an explicit decision.

## Consequences

- A client that expects all 20 tools must set `WORKFLOW_SKILL_ROUTER_TOOLS=all`.
- A user who adds a Memory policy must restart the session before the Memory tools appear.
- Gate evaluation without a digest relies on the state version alone. Every recorded submit advances that version, so evidence cannot change unnoticed.
- Callers that send every field, including `v2.1.x` callers, behave as before.
