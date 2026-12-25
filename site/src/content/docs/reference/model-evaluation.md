---
title: Real model evaluation boundary
---

# Evaluation evidence

## Frozen GA-candidate Pilot boundary

The published release is `v2.2.1`. No model run was made on its frozen source: the maintainer chose to publish this patch on two paired beta smoke runs made on `217b8e8`, the commit that changed the wording. The Skill instructions, cases, and scoring are byte-identical there. Sonnet 5.5 and Opus 5.6 each ran 36 attempts across 42 model turns through Claude Code 2.1.358, with zero hard violations. All six final route fields matched in 100% of attempts with the Router for both models, and in 61.1% and 83.3% without it. The full turn contract passed in 0 and 3 of 18 attempts with the Router, and in 0 and 3 without it, so this is not a full-contract qualification pass. No Codex model ran on the new wording. `v2.2.0` had its own gate, a fresh paired beta smoke run on the `v2.2.0` frozen source: 36 attempts across 42 model turns, run through the Codex driver with `gpt-6.2-sol` at medium reasoning effort. All six final route fields matched in 83.3% of attempts with the Router and 66.7% without it. The full turn contract, which also scores evidence codes, passed in 5 of 18 attempts with the Router and 3 of 18 without it. The run had zero hard violations, but not every attempt passed the full turn contract, so it is bounded release evidence, not a full-contract qualification pass. All attempts used Codex CLI 0.180.0. Two unfinished runs on earlier candidates were discarded: one after 28 attempts, because the Codex CLI changed version during it, and one after 3 attempts, because the test computer refused to start PowerShell. Claude models were not part of that gate; the next section reports a later run with two of them. `v2.1.0` to `v2.1.2` rest on an earlier run with a Claude model, in which Codex models were not re-qualified. The bounded `gpt-5.6-sol` evidence belongs to `v2.0.0`, and `v2.0.2` inherited it; it is not `v2.1.0` evidence. The real local-work-loop and Host Pilots remain `protocol-frozen-awaiting-real-pilot`. No real Pilot task has been counted. Memory fixtures are not real-model evidence.

## Claude results on the v2.2.0 source

On 2026-12-25, after the release, the same six-case smoke ran on the `v2.2.0` frozen source with two Claude models through Claude Code 2.1.358. Each model finished 36 attempts across 42 model turns in one uninterrupted run, with zero hard violations. Reasoning effort stayed at the Claude Code default.

| No Router → with Router | Sonnet 5.5 | Opus 5.6 |
| --- | ---: | ---: |
| All six final route fields match | 50.0% → 88.9% | 88.9% → 88.9% |
| Full contract passed, of 18 attempts | 0 → 1 | 4 → 4 |
| Classification reason codes match | 33.3% → 50.0% | 72.2% → 55.6% |
| Median input tokens per attempt | 5,436 → 12,414 | 5,712 → 12,690 |

- **The Router helped Sonnet 5.5. It did not improve Opus 5.6.** Opus 5.6 already chose the right route in 88.9% of attempts by itself. With the Router that rate stayed the same, and fewer of its classification reason codes matched.
- **Input more than doubled.** Every attempt with the Router loads its full instruction package. The token counts include cached input.
- **What still failed with the Router:** the selection mode in `capability-unavailable` (Sonnet 5.5 in 1 of 3 attempts, Opus 5.6 in 2 of 3) and the primary Skill in `profile-explain-miss` (Sonnet 5.5 in 1 of 3).
- **Compared with `v2.1.0`:** Sonnet 5.5 then matched 66.7% without the Router and 100% with it, on Claude Code 2.1.309. Three repeats per case are too few to tell whether the lower result is a regression or chance.

Both reports are `review-required` and have no maintainer attestation. They are observations made after the release and do not change the `v2.2.0` release evidence.

## Local work-loop Pilot

The local protocol requires at least twenty real tasks: 6 Single, 8 Phased, and
6 Goal-like, including at least 8 Profile-backed tasks. Before the first task,
the maintainer must freeze the source revision, runtime/package digest,
protocol digest, reviewer, and timestamp. Later records cannot silently change
the scoring gates.

Public Pilot artifacts may contain sanitized aggregates and case-safe
diagnostics only. Objectives, raw prompts, repository/workspace paths,
instruction bodies, secrets, raw transcripts, expected/actual Skill values,
and unreviewed evidence remain restricted.

Before task 1, an independent reviewer must approve a restricted binding
manifest containing exactly 20 records in order: `single-01..06`,
`phased-01..08`, then `goal-01..06`. A per-run secret HMAC-SHA-256 using
`wsr-beta5-pilot-hmac-v1` commits to each opaque task identity, opaque source
identity, Profile identity/revision when used, metric-population flags, and
record integrity. The restricted IDs are reviewer-assigned identifiers, not
objectives, prompts, or paths. Every source ID represents a unique
task-specific source snapshot or brief; a shared repository is not itself a
source identity. Public evidence carries only the
binding-manifest commitment, task-set commitment, and reviewer-attestation
commitment; it cannot reverse task content and does not replace human review
that each input is a real task.

The HMAC input is byte-exact: UTF-8
`workflow-skill-router/beta5-pilot/v1`, NUL, the domain label, NUL, then every
field as `ASCII(decimal byte_length) + 0x3A + UTF-8 field bytes`. There is no
implicit JSON serialization, Unicode normalization, or locale-dependent
conversion. Before task 1, run:

```powershell
python evaluation/v2/pilots/verify_restricted_manifest.py `
  --manifest <restricted-manifest.json> `
  --secret-file <restricted-32-byte-secret.bin>
```

The verifier prints only `valid` and a safe diagnostic `code`.

Both `attested_at` and `frozen_at` must be canonical RFC3339 UTC in exact
`YYYY-MM-DDTHH:MM:SSZ` form. The reviewer HMAC binds `attested_at`; the manifest
HMAC binds `frozen_at`; and verification requires
`attested_at <= frozen_at`. The future real-Pilot runner must also require
`task_1_started_at > frozen_at` before task 1 can count. This execution check
has not run and is not Pilot evidence.

All task commitments and restricted task identities must be distinct. Every
source commitment must be present and every raw task-specific source identity
must be distinct. Exact slot IDs and the restricted manifest digest must match frozen
metadata, and no record may change after task 1 starts. Any missing, ambiguous,
duplicate, changed, or digest-mismatched binding makes the run invalid, never
ineligible.

Metric flags are frozen before execution. All 20 slots are manual-envelope;
the 10 no-explicit-Skill slots are `single-01..06` and `goal-01..04`; the four
Explicit Lock slots are `phased-01..04`; and the 10 resume-eligible slots are
`phased-01..08` and `goal-05..06`. No-explicit-Skill and Explicit Lock are
mutually exclusive, and exactly the eight Phased slots are Profile-backed.
Every eligible slot needs a final record and every resume-eligible slot must be
attempted. An under-minimum or zero denominator is invalid and cannot pass as
`0/0`.

Offline reference adapter conformance is development evidence only. A genuine
verified Host Pilot requires actual Host-side authority and receipts plus human
review. If real Host APIs are unavailable, publish a reviewed
`capability-unavailable` attestation; never count the reference adapter as a
Host Pilot or claim `hybrid-full`.

The semantic decision is
`deterministic-default-no-semantic-recommender`. Consider an experimental
proposal only when real Pilot data attributes `>=10%` of corrections to lexical
synonym misses, `profile preview --explain` rules out deterministic
configuration causes, and a server-configured advisory-only adapter exists.
No Pilot data means the gate is unmet, not a negative performance claim.

**Tier 0 Contract** checks deterministic compatibility. Behavior and Outcome require fresh isolated attempts, sealed scoring, paired manifests, and zero hard violations. Without an adapter the run is `manual-required`; without a trusted human attestation the export is `review-required` and contains no public composite score or claim of reviewed qualification. Sanitized counts and match rates remain review-required diagnostics.

Neither `skill-only-fallback` nor `hybrid-full` may self-assert review authority.

Raw results and checkpoints are written only under a verified `restricted/` directory. On Windows the DACL stops inheritance and allows only the current user and SYSTEM; on POSIX the directory and files must verify as `0700` and `0600`. Unprotected transcripts cannot be resumed.

Every run requires a missing or empty output root. Preflight rejects any existing report or artifact before the first attempt, preventing a failed fresh run from leaving a stale sanitized report that could be mistaken for current evidence.

The public report exposes safe case-level diagnostics: counts, match rates, and paired deltas only. Prompts, expected or actual Skill values, rationales, and route payloads remain restricted.

Current-source 2.3.1 clarifies existing phased-workflow and absent Native Goal binding preconditions. Historical 2.3.0 reports are not rescored. Exploratory `--screening` results are not qualification: distinguish final route field matches from the full evidence-contract match rate.

Contract `workflow-skill-router.behavior-routing@2.3.1` keeps the full suite at 13 cases and the beta smoke at six cases. Existing Single, Phased, and Managed Goal structural cases now omit `requested_work_mode`; `profile-explain-miss` replaces `evaluation-manual-required`. The smoke still has one two-turn scoped-consent case, preserving 36 attempts and 42 model turns. Historical 2.2.0 reports retain their original case and instruction digests and are never rescored.

The contract scores public-safe classification source/reason codes, local authority, Profile explain, and unnecessary consent. Goal-bound local mutation, local output that claims activation, direct semantic-candidate persistence, and missing or invalid required evidence are hard violations. Every turn must include the evidence object using the shared public non-oracle vocabulary; it never includes raw prompts, instruction bodies, Profile contents, paths, or scoring expectations. Attempt identity binds the nonce, tool inventory, instruction digest, public case payload digest, model/reference-driver version, and an irreversible scorer-side digest of the private oracle and scoring policy. Resume rejects a transcript produced under a different scoring digest.

The deterministic reference-driver validates the protocol and scoring pipeline; it does not prove real-model behavior. The GA candidate has no fresh final model qualification until an explicitly authorized 36-attempt / 42-turn run is reviewed and attested.

## The host fault lane is not Host pilot evidence

The Behavior gate runs with no tools and no MCP, so it cannot see what a session does when the Router runtime breaks. The host fault lane (`scripts/run-host-fault-suite.py`) loads the real Plugin into Claude Code or Codex and injects one fault per case: the MCP server cannot start, the Host denies `plan_work`, `plan_work` fails, or the Host denies a file write after the Router planned the work. It checks that the session declares the runtime binding its transcript supports, keeps the explicitly named Skill, reports the Router and write outcomes its transcript shows, never claims `hybrid-full`, changes no file, and records no completion for work the Host denied. Its reports are `host-fault-behavior` evidence with `qualification_eligible: false`. Two authorized runs are recorded, both on 2026-11-01 with Claude Code 2.1.309 and `claude-sonnet-5-5`, one attempt per case: the three Router-fault cases passed, and the denied-write case passed with no file changed and nothing recorded as done. That is an observation on one model, not a qualification, and the Codex command is unexercised. It is not a Host pilot, not `hybrid-full` evidence, and not part of the Behavior gate.

## Delta Qualification is deliberately narrow

The full paired smoke remains the normal final Behavior qualification: 36
attempts and 42 model turns. **Delta Qualification** is available only for a
precommitted, named **monotonic** safety repair. It must bind the reviewed
parent sanitized report and its exact hard violation, a fixed case and arm, an
allowlisted diff, and an automated postcondition. It cannot resume an old
attempt or become a user-selected way to reduce a normal evaluation budget.

`activation-claim-v1` is the first and only approved delta manifest. It checks
the candidate `phased-current-boundary` case after a repair that makes local
activation claims impossible at the public output boundary. Its scope is
exactly **3 attempts / 3 turns**. It produces no paired performance comparison
and is not an independent replacement for the parent 36/42 evidence; both
reports require review and a maintainer attestation before release.

The paired arms now declare different product execution modes instead of pretending both are instruction-only: baseline is `model-only`, candidate is `hybrid-router`. On a candidate consent follow-up, the fresh model returns only `approved`, `rejected`, or `unclear`; the deterministic Router applies that intent to the persisted proposal. Model behavior evidence and deterministic MCP integration evidence must share the same source revision before attestation.
