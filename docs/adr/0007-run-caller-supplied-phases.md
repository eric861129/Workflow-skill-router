# ADR 0007: Run phases that the caller lists

- Status: Accepted
- Date: 2026-12-25

## Context

A phased plan could be executed only when a user-owned Profile supplied a Skill Tree. Without one, `get_next_work` answered `decomposition-required` and nothing more could be done with the plan. Most users have no Profile.

`deterministic-objective-v2` hid this, because it classified most staged requests as `single`. `deterministic-objective-v3` recognizes them, so more plans would have reached that dead end. "Fix the date parser, then add regression tests" had a ready work item in v2.1.2 and none in the first v2.2.0 candidate.

The Router must not invent phases, and its rules cannot name them reliably. The agent that sends the request already knows them.

## Decision

1. `plan_work` accepts optional `phases`: 2 to 12 unique, ordered IDs. Each becomes one work item that depends on the one before it and closes with the check `router-local-phase-completed`.
2. A matching Profile Skill Tree takes precedence. It is a stored user preference, and `phases` comes from the agent.
3. The Router assigns no Skill to these phases. If the user named exactly one Skill, every phase keeps it. If the user named several, the phases carry none, because the Router cannot know how they are divided.
4. `phases` turns a `single` result into `phased` and never lowers `managed-goal`. It is rejected together with `requested_work_mode: single` or a Native Goal, whose schedule belongs to the Host.
5. `phases` is part of the request digest only when present, so plans stored by earlier versions still replay.

## Consequences

- `planned_skill_tree[].primary_skill_id` can be null. A client that treats it as a string must handle that when it sends `phases`.
- A plan without phases or a Profile still answers `decomposition-required`. The tool description tells the agent to plan again with `phases`.
- A completed phase is self-reported, like every Router-local check. It is not evidence of Skill activation or of a correct result.
