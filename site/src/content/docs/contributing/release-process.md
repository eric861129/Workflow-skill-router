---
title: Release Process
description: Build deterministic assets, review evidence, and promote channels without editing generated files.
---

## 1. Validate source

```powershell
$env:PYTHONPATH = (Resolve-Path "packages/router-core/src").Path
python -m unittest discover -s packages/router-core/tests -v
python -m unittest discover -s tests -v
python scripts/check-markdown-links.py .
```

## 2. Build deterministic assets

```powershell
$Version = (Get-Content -Raw -Encoding UTF8 release/version.json | ConvertFrom-Json).v2_version
$Output = Join-Path "dist" "release-$Version"
python -I -S -B scripts/build-release-artifacts.py --output-dir $Output --provenance-mode test --check-determinism
```

The builder reads sorted allowlists, normalizes ZIP metadata, emits checksums, SBOM, provenance, and channel documents, and rejects missing or unsafe paths. Edit source or allowlists; never patch generated archives.

The output directory may be reused only when every existing entry belongs to the current generated manifest. Any stale, unexpected, symlinked, or otherwise unmanifested path stops the build before writes. Use a version-specific directory; the builder never silently cleans mixed release generations.

## 3. Review evidence

- Contract fixtures and compatibility tests pass.
- Deterministic fixtures, the reference driver, and Pilot preparation do not constitute current behavior-model evidence.
- A formal GA release requires fresh final behavior-model evidence. The paired run must target the exact frozen candidate SHA, complete trusted review, report zero hard violations, and receive a maintainer attestation before promotion. Contract fixtures, the reference driver, and Pilot preparation cannot satisfy this requirement.
- Public artifacts contain no raw traces, local paths, or untrusted scores.
- Plugin and Skill-only install smoke tests pass from extracted release assets.

## 4. Promote through the trusted release dispatch

Plugin development and distribution policy have one canonical source:
`eric861129/Workflow-skill-router`. The standalone
`eric861129/workflow-skill-router-plugin` repository is a generated installation
target, not a second development branch. Do not open implementation changes
there or manually repair generated files, branch history, or tags.

Before dispatching a release, verify both live GitHub governance contracts:

```powershell
python scripts/verify-remote-governance.py --repo eric861129/Workflow-skill-router
python scripts/verify-plugin-distribution-governance.py
```

This command is read-only and does not change GitHub configuration. A pass confirms the captured configuration meets the checked-in contract; it is not a live release-workflow rehearsal and does not prove the Release GitHub App bypass has been successfully exercised. A failure means the remote settings have not been proven and blocks the release checklist.

The generated-target verifier has the same read-only boundary.
Installing the App or applying/changing rulesets is privileged external work;
follow the maintainer guide in
`docs/governance/remote-release-governance.md`.

The `Release V2` workflow runs only through a `workflow_dispatch` from the trusted default branch. It requires the exact confirmation `CREATE_V2_RELEASE`, but that string is not a publication bypass. The workflow first checks out the trusted dispatch revision and reads both `release_lifecycle` and `release_source_revision` from that revision's `release/version.json`. Only `reviewed-attested-publishable` is executable; `prepared-local-candidate` fails the resolve-source job before any preflight, tag, asset attestation, or GitHub Release publication begins. The frozen source revision must also be reachable from that same trusted checkout.

The formal GA promotion procedure is exact:

1. **Build and freeze a candidate SHA.** Finalize source, release copies, versioned notes, allowlists, and deterministic assets, then record that candidate commit SHA.
2. **Run required evidence and review against that exact SHA.** Run required CI, extracted-asset smoke checks, governance review, and the paired final Behavior gate against the frozen candidate, not a later branch head. Record the reviewed maintainer attestation with that exact SHA.
3. **Create a trusted metadata-only promotion commit.** On the default branch, update `release/version.json` so `release_source_revision` names the reviewed candidate SHA and `release_lifecycle` is `reviewed-attested-publishable`. Do not rebuild or re-evaluate the metadata commit as though it were the frozen source.
4. **Dispatch `Release V2`.** The workflow re-reads the candidate metadata, release notes, builder, and allowlists with read-only Git object inspection before it emits outputs or starts preflight.

An already-reviewed unchanged candidate can be promoted through steps 3 and 4 without rebuilding or re-evaluating it, provided every required evidence record remains bound to that exact SHA. Do not reuse evidence from another source revision or treat `CREATE_V2_RELEASE` as approval.

The three-platform preflight and release build check out that frozen revision, not the branch that dispatches the workflow. Only after they pass does the workflow mint a scoped Release GitHub App token, create or verify the annotated V2 tag with that token, prove that the remote tag resolves to the same frozen revision, attest the assets, and publish the non-prerelease GitHub Release. A retry is valid only when the existing tag already resolves to that same revision.

Before the generated Plugin target is synchronized, the distribution job uses its separate least-privilege App token to run the live, GET-only target-governance verifier. That token needs **Administration: read** solely for this fail-closed verification, alongside Actions read, Contents write, and Workflows write. Workflows write is needed only because the generated target includes its Scanner workflow and must be able to update that checked-in file atomically. It then synchronizes `main`, waits for the exact target Scanner result, creates or verifies the immutable target tag, and creates or verifies a matching non-draft target GitHub Release. Only an explicit GitHub API `404` permits target Release creation; authentication, network, or server failures remain failures. Ruleset drift, missing App bypass, a Scanner failure, a mismatched tag, or a mismatched target Release stops the job.

Do not manually push a `v2.*` tag. Protect that tag pattern so that only the scoped Release GitHub App token minted by the release job is the authorized creator; otherwise an older workflow stored at a frozen source revision could run before the trusted dispatch has completed its checks. This repository contract cannot configure the live ruleset for you, so verify that protection separately before release.

The generated target follows the same fail-closed rule. A target Scanner
failure stops publication before `v*` tag creation. A missing or mismatched
target tag also fails the release; the workflow never rewrites it. Diagnose the
canonical source, deterministic builder, or live governance prerequisite, make
the fix in the canonical repository, review a new candidate, and rerun only
through an authorized dispatch. Never bypass the Scanner or manually repair,
push, delete, or retag the generated target.

`v2.2.1` is the published GA snapshot. The maintainer published it without a model run on its frozen source; its attestation records that exception to the evidence rule above. Earlier releases and historical prereleases retain their own evidence. Resolve `latest` and `latest-v2` from reviewed channel metadata rather than treating a development checkout as a release. Tag creation, non-prerelease GitHub Release publication, channel promotion, Pages deployment, and push are separate authorized actions; local validation does none of them automatically.

## 5. Preserve V1 recovery

V1 remains recoverable from immutable `v1.3.1`. Legacy files leave the primary branch only after exact manifest review and the manual cleanup gate.
