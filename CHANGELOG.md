# Changelog

All notable changes to Workflow Skill Router are documented here.

## Unreleased

## 2.2.1

### Fixed

- On Windows, the MCP server no longer exits when the `py` launcher runs but the
  operating system refuses to start Python itself. It keeps running, tries again
  on the next tool call, and reports `python-launch-failed`. `v2.2.0` handled only
  a refusal of the launcher.

### Security

- Updated `cross-spawn`, `hono`, and `@hono/node-server` in the Plugin lockfile,
  and Astro, Vite, `css-what`, `domutils`, `postcss-selector-parser`, `semver`,
  and `ws` in the documentation site. This closes all 25 open dependency alerts,
  two of them critical. None of the affected Plugin packages is in the shipped
  MCP bundle.
- The release workflow now stops a new release when `npm audit` reports a High or
  Critical finding for the Plugin. Pull requests show the same check for the
  Plugin and the site.

### Changed

- Promoted reviewed, source-bound `2.2.1` metadata for trusted workflow
  publication. No model run was made on the frozen source; the maintainer
  attestation records that exception and the two earlier runs it rests on.
- Updated `@modelcontextprotocol/sdk` to 1.32.3 and `@cfworker/json-schema` to
  4.1.9 in the shipped MCP bundle. Malformed MCP messages now stop collecting
  validation issues after ten per array or record.
- Updated Astro, Starlight, Lighthouse, and the pinned GitHub Actions.
- Clarified in the Skill instructions that only a Skill the user names locks the
  route. Task requirements, capability lists, Profile matches, and unavailable
  capabilities keep `auto`. With the Router, Sonnet 5.5 and Opus 5.6 then matched
  every final route field in 18 of 18 attempts each, up from 16. The sample is too
  small to credit the wording, and full contract passes did not improve.
- Published Claude results for the `v2.2.0` source. The Router raised the final
  route match of Sonnet 5.5 from 50.0% to 88.9% and left Opus 5.6 at 88.9%.

## 2.2.0

### Changed

- Promoted reviewed, source-bound `2.2.0` metadata for trusted workflow
  publication. The maintainer attestation records a fresh paired Behavior run on
  the frozen source, two discarded earlier runs, and its limits.

- The objective classifier is now `deterministic-objective-v3`. It extracts the
  requested actions (English and Traditional Chinese), ignores nouns, negated
  actions, and subordinate clauses, and separates long-running work from
  requests that only describe a system with stages or dependencies. On 150
  unseen AI-labelled objectives it matches the expected envelope in 82.7%,
  against 44.0% for v2. Existing plans keep their recorded revision and
  envelope on replay. Because automatic classification can now return a
  different envelope for the same text, set `requested_work_mode` when you need
  a fixed one. See `evaluation/v2/classifier/README.md`.
- Routing Profile `objective_keywords` in Latin script now match whole words,
  with common inflections, camelCase parts, and `open`/`web`/`micro` compounds.
  `ui` no longer matches "build" and `api` no longer matches "rapid". Keywords
  in Chinese and other scripts keep substring matching. A Profile that relied
  on a fragment inside a longer word must now list that word.
- **The MCP server lists seven tools by default instead of 20.** The eight
  Memory tools appear once a personal Memory policy or Memory history exists.
  The two verified-Host tools and three evaluation-adapter tools, which always
  fail closed in the bundled runtime, need `WORKFLOW_SKILL_ROUTER_TOOLS=all`.
  Default tool definitions shrink from 44.0 KB to 13.7 KB. Set `all` if a
  client expects the complete list.
- `context`, `idempotency_key`, `correlation_id`, null filters, and the plan
  revision and evidence digest of `evaluate_gate` are optional. An omitted
  session is derived from the workspace, and an exact retry of a command bound
  to a state version replays. Values a caller sends are never changed, so
  existing calls keep working. A `submit` must still state its `check_ids`.
- `get_next_work` returns `state_version` and `required_check_ids`, and reports
  `in-progress` for an item that was started and not finished. It used to
  return `no-ready-work`, so interrupted work could not be found again.
- The Codex and Claude Code `SKILL.md` files are about 40% smaller. They keep
  the decisions a host needs every time and leave the complete rules to the
  routing protocol reference. The `v2.1.x` model evidence does not cover the new
  text; it must be collected again before a release.
- On Windows the Plugin tries `py -3` before `python`, so a computer without
  exactly Python 3.11 no longer spends a failed start and a version probe on
  every session.
- The bundled runtime loads only the modules a command needs, starts the bridge
  without a separate Python version probe, and reuses one database connection.
- `local_control.py` is split into planning, plan records, progress, consent,
  and database modules.

### Added

- `plan_work` accepts `phases`, an ordered list of 2 to 12 phase IDs. Each one
  becomes a work item, so staged work can be executed and resumed without a
  Profile. It used to stop at `decomposition-required`. A matching Profile
  takes precedence. These phases name no Skill unless the user named exactly
  one, so `planned_skill_tree[].primary_skill_id` can be null. See ADR 0007.
- `WORKFLOW_SKILL_ROUTER_TOOLS` chooses the listed tools: `core` for the seven
  planning tools only, `all` for all 20.
- `scripts/benchmark-runtime.py` measures start time, failed starts, tool
  latency, and tool-definition size, optionally against a second runtime.
- `scripts/score-classifier.py` and a 630-objective corpus score the classifier.
- `scripts/measure-host-tokens.py` compares the tokens real Codex sessions use
  with two Plugin versions. In five sessions per version that planned one
  staged task, median input fell from 111,544 to 87,365 tokens and output from
  587 to 500. See `evaluation/v2/host-tokens.md`.

### Fixed

- A temporary Windows process-start denial (`spawn EPERM`) no longer ends the
  MCP server for the whole session, and neither does a bridge that answers too
  late. The server keeps running, starts Python again on the next tool call, and
  returns `bridge-unavailable` with a reason code if that fails. A bridge that
  exits before its handshake is started once more.
- The MCP server ends by itself as soon as the Host disconnects, after answering
  the calls in progress. It used to keep running, with its database open, until
  the Host stopped the process.
- On Windows, the evaluation sets and checks evidence permissions through the
  Windows API instead of starting PowerShell for every file. The rule is the same:
  only the current user and SYSTEM have access. It is much faster and no longer
  stops when the computer refuses to start PowerShell.
- When the computer refuses to start the driver or the model CLI, the evaluation
  waits up to about five minutes before it fails closed. A refused start has run
  nothing, so no model turn is repeated.
- `sync-skill.py` failed before copying anything; it works again.
- The Plugin test builder used a fixed list of test files and silently skipped
  new ones. It now reads the test directory.
- Startup failures now print a public-safe reason code.

## 2.1.2

### Fixed

- `plan_work` now canonicalizes a bare explicit Skill name (`python-test-writer`)
  to `skill:python-test-writer` at the input boundary and rejects any other
  form as a public `invalid-arguments` error with the reason
  `explicit-skill-id-not-canonical`. Before, the bare id was accepted,
  planned, and then rejected on read-back as `LocalWorkGraphCorruption`, so a
  Host session that named a Skill the way the Host lists it got
  `internal-error`. The bridge now maps every `DirectiveAmbiguityError` to
  `invalid-arguments` with its reason code, and the MCP server returns that
  payload as a tool error instead of rethrowing it.

### Added

- Added the host fault lane. `scripts/run-host-fault-suite.py` loads the real
  Plugin into a Claude Code or Codex session, injects one fault per case (the
  MCP server cannot start, the Host denies `plan_work`, `plan_work` fails
  through `evaluation/v2/host-faults/fault_proxy.mjs`, or the Host denies a
  file write after the Router planned the work), and scores the transcript,
  the workspace, and the final JSON against the SKILL contract, including zero
  side effects after a denied write. Reports are
  `host-fault-behavior` evidence and never qualify a release. Two authorized
  runs are recorded (2026-11-01, Claude Code 2.1.309, `claude-sonnet-5-5`, one
  attempt per case, all four cases passed); the Codex command is unexercised.

### Changed

- Promoted reviewed, source-bound `2.1.2` metadata for trusted workflow
  publication. The maintainer attestation records the inherited `v2.1.0`
  Behavior evidence and the deterministic gates for this revision.

An explicit Skill id given as `skill:<name>` passes through unchanged and
routes exactly as in `v2.1.1`; only ids that used to fail with
`internal-error` behave differently. Classification, both Router SKILLs, MCP
tool names, readiness classes, and persisted schemas are unchanged; the
`plan_work` `explicit_skill_ids` description gains one sentence stating the
canonical form. This patch inherits the `v2.1.0` Behavior evidence instead of
claiming a new model run.

## 2.1.1

### Security

- Updated `zod` to 4.6.7 in the bundled MCP server, closing
  GHSA-mrhx-c7xc-m3w5 (High): memory exhaustion while validating oversized
  constrained collections. The `v2.1.0` bundle ships `zod` 4.1.12.
- Updated `body-parser` to 2.4.0 and `fast-uri` to 3.1.9 in the Plugin
  lockfile, and `fast-uri` to 3.1.9 in the site lockfile. Neither package is in
  the shipped bundle.

### Changed

- Updated `@modelcontextprotocol/sdk` to 1.32.2 and rebuilt the MCP bundle for
  both Plugins. With `zod` 4.6, nullable strings in tool schemas are emitted
  as `"type": ["string", "null"]`, and Memory `date-time` output fields require
  seconds; the runtime already writes millisecond UTC timestamps.
- The generated Plugin repository's HOL Plugin Scanner workflow now pins
  `actions/checkout` v7.0.1 and `ai-plugin-scanner-action` v1.2.811.
- Promoted reviewed, source-bound `2.1.1` metadata for trusted workflow
  publication. The maintainer attestation records the inherited `v2.1.0`
  Behavior evidence and the deterministic gates for this revision.

### Fixed

- The trusted Plugin distribution job now runs the target governance verifier
  from the dispatch revision with `--as-release-app`, so it no longer fails
  when GitHub hides ruleset bypass actors from the Release App token.
- Windows MCP test cleanup retries a directory removal that briefly fails with
  `EBUSY` while the Python bridge exits.

Routing instructions, classification, MCP tool semantics, and persisted schemas
are unchanged from `v2.1.0`, so this patch inherits the `v2.1.0` Behavior
evidence instead of claiming a new model run.

## 2.1.0

### Added

- Added a Claude Code Plugin in `plugins/claude-code/workflow-skill-router/`
  and a repository marketplace in `.claude-plugin/marketplace.json`. It runs
  the same MCP server and Python runtime as the Codex Plugin with a Claude Code
  version of the Router SKILL. `scripts/sync-claude-plugin.py --check` keeps
  its copied files byte-identical to the canonical sources.
- Added the `WORKFLOW_SKILL_ROUTER_HOST` host setting (`codex` by default, or
  `claude-code`). The Claude Code host reads workspace Profiles and Memory
  policies from `.claude/` before `.codex/`. Unknown values stop the MCP server
  and the Python bridge before any workspace file is read.

### Changed

- Redesigned the documentation site around a tiled board: a rose-grey palette,
  Libre Franklin and Source Serif 4 type, a name-band hero, the nine recorded
  routes set as a departure board with the full MCP trace below, a four-field
  "how a route forms" strip, a tabbed install section for Claude Code, Codex,
  and Skill only, and refreshed docs theme, logo, favicon, and social preview.
  Every flight-recorder test hook and evidence label is unchanged.
- Added a 1024px icon to the Claude Code Plugin for directory listings.
- Added a Claude Code Behavior evaluation driver. It reuses the Codex driver's
  route validation and consent state machine, runs each turn in an isolated
  `claude --print` process without tools, MCP, Skills, or user settings, and
  accepts only explicit `CLAUDE_CODE_OAUTH_TOKEN` or `ANTHROPIC_API_KEY` auth.
- MCP tool and schema descriptions now describe the host generically instead
  of naming only Codex. Codex keeps its existing paths, data directory, and
  routing behavior.
- Promoted reviewed, source-bound `2.1.0` metadata for trusted workflow
  publication. Its Behavior gate ran through the Claude Code driver; the
  maintainer attestation records the model, results, and limits.

## 2.0.2

### Added

- Added a deterministic standalone Plugin repository generated only from the
  canonical source, with guarded local synchronization and source-bound release
  publication.
- Added a GET-only governance verifier for the public generated target, its
  protected `main` branch, HOL Scanner requirement, immutable `v*` tags, and
  dedicated Release App bypass.

### Changed

- Defined the generated Plugin repository as an installation target rather than
  an independent development surface. Scanner or tag failures now require a
  canonical fix and a newly authorized release instead of manual target repair.
- Promoted reviewed, source-bound `2.0.2` metadata for trusted workflow
  publication while preserving immutable V1.3.1 recovery.

## 2.0.1

### Security

- Updated the documentation site from Astro 6.4.7 to Astro 7.1.3 and from Starlight 0.40.0 to 0.41.4, removing the seven Dependabot-reported Astro advisories from the locked site dependency tree.
- Added regression tests for the Astro security floor and the Starlight version that supports Astro 7.

### Compatibility

- Verified the clean dependency tree with Node.js 24, the Starlight `astro ^7.0.2` peer requirement, a successful static site build, and `npm audit` reporting 0 vulnerabilities.
- Kept Router Core routing behavior, MCP tool semantics, persisted schema, and model-evaluation claims unchanged.

## 2.0.0

### Changed

- Established `v2.0.0` as the formal GA release while retaining immutable V1.3.1 recovery and historical published V2 beta.3 provenance.
- Reframed the public product boundary as pre-execution Skill selection, not a substitute for permissions, approvals, sandboxing, Host authority, or production orchestration.
- Replaced prerelease-target metadata with a single `v2_version` release gate and a formal GA-candidate release note.

### Evidence

- The release was published from a reviewed frozen source SHA through the trusted workflow, with maintainer attestation and immutable release artifacts.
- The bounded evaluation evidence remains limited to routing-contract behavior; it does not claim verified Skill activation, token reduction, or task-outcome improvement.

## 2.0.0-beta.5 (prepared, not yet published)

### Added

- Added the Router-owned Local Work Loop: `get_next_work`, `record_work_event`, and `evaluate_gate` are available only as bounded `conditional-local` operations for a validated Router-owned graph.
- Added the verified Host Integration Kit, a reference adapter, capability manifest, and conformance suite without granting bundled local runtime Host authority.
- Added frozen beta.5 Pilot protocols for twenty real local tasks, verified-Host evidence, and the semantic-recommender decision gate.

### Changed

- The prepared product surface now identifies `2.0.0-beta.5` while `latest` remains pinned to V1.3.1 and every public installation link remains on published beta.3.
- The candidate reports **4 always local-ready + 3 Router-owned conditional-local** operations, never `7/12 local-ready`; Explicit Skill Lock, scoped consent, Native Goal protection, and fail-closed authority separation remain unchanged.

### Evidence

- The reference driver and deterministic conformance suites do not prove real-model behavior, Skill activation, task outcome, a completed Pilot, or a verified Host deployment.
- No beta.5 live model evaluation, real Pilot result, maintainer attestation, external prerelease, tag, or channel update is claimed by this prepared candidate.

## 2.0.0-beta.4 (prepared, not yet published)

### Added

- Added deterministic no-hint classification evidence for Single, Phased, and Managed Goal work plus public-safe `profile preview --explain` miss evidence.
- Added sealed Contract 2.3.0 dimensions for envelope source, classification reasons, local authority, Profile explain, and unnecessary consent.
- Added hard-violation detection for native Goal mutation by local output, false local activation claims, and direct semantic-candidate persistence.
- Added mandatory bounded evidence, a shared public non-oracle reason-code vocabulary, and attestation-blocking failures for missing or invalid evidence.

### Changed

- Bound every evaluation attempt nonce to the tool inventory, instruction digest, public case payload, configured model or reference-driver version, and an irreversible scoring-spec digest covering the private oracle and scoring policy.
- Kept the full suite at 13 cases and beta smoke at six cases with one two-turn consent case; `profile-explain-miss` replaces `evaluation-manual-required` to preserve the frozen 36-attempt / 42-turn beta budget.
- Prepared local Plugin and Skill-only beta.4 metadata while keeping `latest` on V1.3.1 and the published V2 installation links on beta.3 until review and publication occur.

### Evidence

- Contract 2.3.0 reference-driver results are deterministic Tier 0 Contract evidence only. They do not prove real-model behavior, Skill activation, or task Outcome.
- No beta.4 live model evaluation or external prerelease publication is claimed by this source preparation.

## 2.0.0-beta.3

### Security

- Eliminated the privileged `workflow_run` checkout from Pages deployment; the trusted `main` revision now deploys only after deterministic artifacts, core contracts, and site visual gates pass in the same workflow.
- Updated Lighthouse's scoped Sentry dependency to the patched OpenTelemetry 2.x line and added a lockfile regression test for `GHSA-8988-4f7v-96qf`.

### Changed

- Published a new immutable prerelease snapshot so source, Plugin, Skill-only, checksums, SBOM, and `latest-v2` all describe the security-hardened revision.
- Preserved V1.3.1 on stable `latest` and retained beta.1 model evaluation as historical evidence; beta.3 does not claim a new behavior evaluation.

## 2.0.0-beta.2

### Added

- Added strict Personal and Workspace Routing Profiles so users can own repeatable Skill Trees without forking the Plugin or bypassing Runtime Capability Discovery.
- Added packaged personal and workspace examples, deterministic validate/install/list/preview commands, workspace trust-root binding, and current-Phase-only route selection.

### Fixed

- Closed MCP workspace junction and symlink escapes by authorizing canonical existing directories instead of lexical paths.
- Prevented linked Profile directories and linked install sources from writing outside the Router data directory.
- Preserved beta.1 explicit Skill intent and idempotent replay when migration `0005` adds Profile planning fields.
- Separated beta.1 real-model evidence from beta.2 Profile claims across the homepage, documentation, release notes, and Blog.
- Aligned public beta copy with the released 12-tool, four-local-ready Runtime profile and reviewed 36-attempt evaluation evidence.

### Changed

- Clarified that Skill-only Profile loading requires Host filesystem access and remains advisory `skill-only-fallback`.
- Kept the public MCP surface at twelve tools and the bundled local-ready surface at four tools.
- Prioritized immutable release installs for normal Plugin and Skill-only users while keeping contributor checkout instructions separate.
- Pointed Plugin metadata directly at the canonical documentation URL and clarified the beta roadmap status.

## 2.0.0-beta.1

### Added

- Rebuilt the project around the V2 hybrid architecture: deterministic Router Core, installable Plugin/MCP runtime, and a standalone SKILL-only package.
- Added runtime capability discovery, task-size-aware phase routing, explicit user-specified SKILL consent rules, durable local state, and inspectable execution traces.
- Added sealed model-evaluation adapters, reproducible benchmark manifests, evidence classifications, and a review gate that separates fixtures from real model behavior.
- Added a bilingual V2-first documentation site, interactive trace demo, Plugin and SKILL-only installation guides, and automated accessibility, visual, smoke, and Lighthouse checks.
- Added V2 community governance, focused issue forms, CodeQL, OpenSSF Scorecard, immutable Action pins, deterministic release artifacts, SBOM output, and GitHub build-provenance attestations.

### Changed

- CI now validates deterministic local contracts without Codex credentials or live model quota.
- V1 remains a pinned compatibility surface; V1 gallery, evaluator, metrics, and starter-generation tooling are no longer accepted as V2 public proof.
- Release automation accepts only full `v2.*` version tags and builds every published artifact from the tagged source revision.
- Removed the reviewed 225-file V1, generated-download, duplicate-media, sample-catalog, and obsolete evaluator surface while preserving immutable V1.3.1 recovery.
- Removed the separately reviewed 27-file residual set covering superseded issue forms, migrated internal plans, V1 CLI goldens, retired generators, and the orphaned Route Gallery component.

## v1.3.1

- Removed hard-coded private markers from public validator source and added environment-based marker injection for local/private scans.
- Made public-readiness scan validator source and added self-tests for validator self-scan coverage.
- Added a standard-library Markdown/MDX local link checker and wired it into CI.
- Replaced heavy showcase GIF embedding with MP4/WebM demo assets, a poster image, and GIF fallback links.
- Regenerated social preview assets for the documentation site and GitHub repository settings.
- Added dependency governance notes for the monitored Lighthouse development-tooling audit advisory.
- Added v1.3.1 launch checklist and ready-to-post community announcement drafts.

## v1.3.0

- Added a public-safe Routing Gallery generated from root-level `route-cases/*.json`.
- Added route case validation and generated gallery/evaluation data.
- Expanded the routing benchmark from 30 to 80 scenarios across API, frontend, database, docs, release, connector, simple task, and anti-over-routing boundaries.
- Added routing metrics history and a documentation site trend page for release-level metrics.
- Added Playwright site smoke tests and key visual regression snapshots.
- Added disabled-by-default Plausible-compatible analytics hooks and transparent README CTA redirect pages.
- Added route case contribution guidance, an issue template, and monthly release cadence documentation.
- Updated README proof, package CTA links, roadmap, CI validation, and release documentation for the v1.3.0 quality gate.

## v1.2.0

- Added a complete Blank Router walkthrough from install to validation.
- Added Troubleshooting and FAQ coverage for install paths, PowerShell, Python, zip extraction, validator errors, and public-readiness checks.
- Added Claude, Cursor, and Gemini adapter notes for non-Codex instruction surfaces.
- Added a 60-second demo GIF and connected it from README and the documentation site showcase.
- Calibrated the public onboarding links across README, Quickstart, and the Starlight sidebar.

## v1.1.2

- Synced the patch release target with the latest `main` branch.
- Added README package selector guidance for Blank Router, Reference Template, and Full source archive.
- Added release asset smoke testing for downloadable zip packages and manifest contents.
- Added the documentation site build to the main validation workflow.

## v1.1.1

- Added public launch showcase material for before/after routing examples.
- Added anti-over-routing guidance for keeping routes small and reviewable.
- Added forward-test records for real agent routing usage.
- Completed sample skill metadata coverage to reduce scanner warnings.
- Improved release packaging with clearer download comparison and release-note workflow.
- Added a clean installable Reference Template package.
- Updated the documentation site dependency baseline.

## v1.1.0

See the immutable V1.1.0 tag and GitHub Release for the original notes.

- Added routing evaluation scenarios, predictions, and generated reports.
- Added dependency-free skill inventory scanner.
- Added CI quality gates for validation, scanning, routing evaluation, and unit tests.

## v1.0.0

See the immutable V1.0.0 tag and GitHub Release for the original notes.

- Introduced the Codex-ready Workflow Skill Router starter.
- Added the template skill catalog and downloadable starter packages.
- Added English and Traditional Chinese documentation site.
