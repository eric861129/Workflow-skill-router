# Scripts

The release-critical Python scripts use the standard library and run from a fresh clone. Site and MCP reference generation use the pinned Node.js workspaces documented in their package manifests.

## `validate-router.py`

Validates a workflow-skill-router package structure.

```bash
python scripts/validate-router.py starter/v2/workflow-skill-router
```

Public-readiness audit:

```bash
python scripts/validate-router.py --public-readiness .
```

Exit code is non-zero when the V2 SKILL contract, Plugin/MCP surface, governance files, bilingual site entrypoints, or public-tree policy fails.

Private marker strings for local or private CI scans can be injected without committing them:

```bash
WORKFLOW_SKILL_ROUTER_PUBLIC_FORBIDDEN_MARKERS="marker-one;marker-two" python scripts/validate-router.py --public-readiness .
```

## `check-markdown-links.py`

Checks rendered local links and media references in Markdown and MDX files. Fenced code blocks, external URLs, mailto links, and pure anchors are ignored.

```bash
python scripts/check-markdown-links.py .
```

## Measurements

`benchmark-runtime.py` measures start time, tool latency, and tool-definition size. `score-classifier.py` scores the objective classifier against its labelled corpus. Neither calls a model.

`measure-host-tokens.py` runs real Codex sessions and uses your quota, so it needs `--confirm-live-run`. Its published results are in [`evaluation/v2/host-tokens.md`](../evaluation/v2/host-tokens.md).

## Generated V2 contracts

```bash
python scripts/build-v2-demo-data.py --check
node scripts/build-mcp-reference-data.mjs --check
```

These checks reject hand-authored Demo decisions and MCP reference drift.

## `run-v2-benchmark.py`

Runs the V2 paired benchmark harness. Reference-driver output is deterministic contract evidence only; a Behavior run needs explicit quota authorization and trusted review.

```bash
python scripts/run-v2-benchmark.py \
  --suite full \
  --evidence-class reference-driver \
  --adapter-executable python \
  --adapter-arg evaluation/v2/reference_driver.py \
  --repeats 3 \
  --output-dir dist/evaluation/v2/reference
```

## `build-release-artifacts.py`

Builds deterministic Plugin and SKILL archives, channels, checksums, SPDX SBOM, and provenance outside Git.

```bash
python -I -S -B scripts/build-release-artifacts.py --output-dir dist/release-2.0.0-beta.3 --check-determinism
```

Use a version-specific output directory. The builder fails closed before writing if any existing entry is not part of the current generated manifest; it never silently mixes or removes release generations.

## `verify-plugin-distribution-governance.py`

Reads the generated Plugin target's public repository metadata, protected
default branch, branch/tag rulesets, required HOL Scanner check, and dedicated
Release App bypass through explicit GitHub API `GET` requests.

```bash
python scripts/verify-plugin-distribution-governance.py
```

Run it with a maintainer admin token; it then requires the App to be the only
bypass actor. The release workflow runs it with the App's own token and
`--as-release-app`, which accepts `current_user_can_bypass: always` when GitHub
hides `bypass_actors` from that token.

The verifier never installs the App, writes rulesets, dispatches a release, or
repairs the generated target. Those remain separately authorized external
operations.

## CI Usage

The repository validation workflow runs:

```bash
python scripts/validate-router.py --self-test
python scripts/validate-router.py starter/v2/workflow-skill-router
python scripts/validate-router.py --public-readiness .
python scripts/audit-public-readiness.py .
python scripts/check-markdown-links.py .
python scripts/check-doc-parity.py
python scripts/build-v2-demo-data.py --check
node scripts/build-mcp-reference-data.mjs --check
python -m unittest discover -s tests
```
