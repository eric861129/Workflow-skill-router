---
title: Troubleshooting V2
description: Diagnose installation, runtime readiness, routing, state, and evaluation failures without bypassing safety boundaries.
---

## Start with `doctor`

```powershell
python plugins/workflow-skill-router/runtime/workflow_skill_router.pyz doctor
```

Confirm the runtime profile, telemetry state, Python version, content preflight result, state path, and per-tool readiness. `bundled-local-r0` truthfully means local planning and status—not full Host orchestration.

## Plugin does not appear

```powershell
codex plugin list
```

For a normal installation, ensure the marketplace is pinned to `v2.2.1`, reinstall `workflow-skill-router@workflow-skill-router`, and restart Codex. For a contributor checkout, ensure the marketplace points at the repository root before reinstalling.

## Plugin startup fails

If the error says that the Python Runtime is unavailable and the MCP server cannot start, the Plugin does not automatically fall back to Skill-only mode. Install or choose the standalone Skill-only mode yourself after the startup error.

This message is reserved for a confirmed Python discovery failure; an OS spawn error alone is not treated as proof that Python is unavailable.

If the error instead says that MCP startup failed, treat it as a state-path, filesystem-permission, or Plugin-installation problem—not a Python diagnosis. Check the configured local state directory, its permissions, and the Plugin installation, then retry.

Since `v2.2.0` the server also prints a reason code:

| Reason code | What to do |
| --- | --- |
| `python-3.11-unavailable` | Install Python 3.11 or later, or set `WORKFLOW_SKILL_ROUTER_PYTHON`. |
| `host-unsupported` | Set `WORKFLOW_SKILL_ROUTER_HOST` to `codex` or `claude-code`, or remove it. |
| `spawn-eperm`, `spawn-eacces` | The operating system or security software refused to start Python. The server keeps running and tries again on the next tool call; if it repeats, check the security software's log. |
| `python-launch-failed` | The Windows `py` launcher ran but could not start Python, usually for the same reason as `spawn-eperm`. The server keeps running and tries again on the next tool call; if it repeats, run `py -0p` to check that the listed Python still exists. Added in `v2.2.1`. |
| `bridge-startup-timeout` | Python started but did not answer in time, usually because the computer is busy. The server tries again on the next tool call. |
| `filesystem-…`, `state-path-inside-plugin` | Choose a writable state directory outside the Plugin with `WORKFLOW_SKILL_ROUTER_DATA_DIR`. |
| `bridge-restarted`, `bridge-readiness-failed` | Python started but the Router did not. Read the Python error printed above the message, then reinstall the Plugin. |

A tool call that still cannot start Python returns `bridge-unavailable` with one of these codes.

If the Runtime crashes after startup, requests in that bridge generation return an error and a retry may be necessary. This is not a high-availability guarantee.

## Skill-only does not trigger

Verify that the folder directly contains `SKILL.md`:

```powershell
$Router = Join-Path $env:USERPROFILE ".codex\skills\workflow-skill-router"
Test-Path (Join-Path $Router "SKILL.md")
Get-Content -Encoding UTF8 (Join-Path $Router "SKILL.md") | Select-Object -First 8
```

Start a new task after installation. Skill-only must declare `skill-only-fallback`; it cannot expose MCP tools by itself.

## Tool returns `capability-unavailable`

This is a typed, expected result. Read `runtime_requirement`, `required_capabilities`, and `fallback_action`. Do not fabricate Host authority or relabel the tool as local-ready.

In `v2.0.2`, `v2.1.0`, `v2.1.1`, `v2.1.2`, `v2.2.0`, `v2.2.1`, and development main, `get_next_work`, `record_work_event`, and `evaluate_gate` are `conditional-local` only when a validated Router-owned graph exists and no Native Goal authority is present. They return Router-local scheduling, reported local progress, or an advisory local gate; they do not verify Skill activation or authorize a Host transition. A missing graph returns `router-owned-work-graph` so the caller can create or replay that local graph. A corrupt graph returns a public-safe `internal-error`, never an invented Host fallback. Native Goal work uses its tool-specific verified-host capabilities instead.

`validate_route` remains `verified-host-required` in every branch. `sync_runtime_context` also requires verified Host authority, while evaluation tools require a configured adapter.

## Explicit Skill Lock asks too often

Consent is required only when the user explicitly named SKILLs and the Router proposes support outside that lock. If no SKILL was named, the Router should auto-route the minimal justified set and declare it before execution.

## State or resume problems

Check `WORKFLOW_SKILL_ROUTER_DATA_DIR` and the platform default in [Local State](/Workflow-skill-router/reference/local-state/). A state directory inside the Plugin installation/cache boundary is rejected. Stop active Router processes before inspecting or removing a reviewed state file.

## Evaluation will not run

Live execution requires an operator-configured absolute executable path and `--confirm-live-run`. A dry-run or fixture is not Behavior evidence. A corrected live run also requires explicit quota authorization; do not retry an old superseded run and present it as current proof.

## Site or docs validation fails

```powershell
python scripts/check-doc-parity.py
python scripts/check-markdown-links.py .
node scripts/build-mcp-reference-data.mjs --check
Set-Location site
npm run build
```

Fix source contracts or source docs. Do not hand-edit generated MCP reference data or release archives.

## Report an issue

Include the operating system, runtime profile, exact command, sanitized error, and whether you used Plugin or Skill-only. Exclude tokens, raw model traces, private paths, customer names, and internal repository data.
