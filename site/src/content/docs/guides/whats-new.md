---
title: What is new in v2.2
description: Faster planning with fewer tokens, better work-shape detection, staged work without a Profile, and how to upgrade.
---

Workflow Skill Router v2.2.0 is faster, uses fewer tokens when it plans, and is better at judging how large a request is. You also fill in less: a plan needs only an objective.

## Patch v2.2.1

- **Only a Skill you name locks the route.** What the task needs, a list of capabilities, a Profile match, or a capability that is unavailable does not count as naming one. A locked route asks before it adds support, so a wrong lock costs you a question you did not need.
- **A refused Python start on Windows no longer ends the session in one more case.** The `py` launcher could start and then be refused when it opened Python. The server now stays up and tries again on the next tool call.
- **The bundled MCP SDK is updated.** A malformed message no longer builds up a long list of validation errors.

Tools, stored plans, Profiles, and Memory are unchanged from v2.2.0. The rest of this page describes v2.2.0.

## Before and after

| | v2.1.2 | v2.2.0 |
| --- | ---: | ---: |
| Requests given the expected work shape (150 unseen examples) | 44.0% | **82.7%** |
| Input tokens in a real Codex planning session (median of five) | 111,544 | **87,365** |
| Tool definitions listed by default | 44.0 KB | **13.7 KB** |
| Codex Skill instructions | 7.2 KB | **4.5 KB** |
| Claude Code Skill instructions | 8.5 KB | **5.1 KB** |
| What your agent writes to run one plan through its gate | 1.9 KB | **0.7 KB** |
| Create a plan | 8.6 ms | **2.5 ms** |
| Replay a plan | 21.6 ms | **1.4 ms** |
| Get the next work item | 5.0 ms | **0.5 ms** |
| Start the MCP server | 638 ms | **508 ms** |

The token count comes from five sessions per version that planned the same staged task with one model; [every session is listed](https://github.com/eric861129/Workflow-skill-router/blob/main/evaluation/v2/host-tokens.md). The timings come from one Windows 11 computer; yours will differ. AI wrote the labels for the 150 examples, and no person has reviewed them yet. The [corpus and method](https://github.com/eric861129/Workflow-skill-router/blob/main/evaluation/v2/classifier/README.md) are in the repository.

## What changes for you

- **Work shape is detected better.** The Router looks for the actions you asked for, in English and Traditional Chinese, instead of counting keywords. It still uses fixed rules and calls no model.
- **Seven tools are listed by default, not 20.** The eight Memory tools appear once you add a Memory policy.
- **`plan_work` needs only the objective.** Session, policy, and replay fields are filled in, and each result carries what the next call needs.
- **Staged work runs without a Profile.** Your agent can list the phases when it plans, such as design, build, verify. Each opens when the previous one passes its gate. This used to need a [Profile](/Workflow-skill-router/concepts/personal-routing-profiles/), which still takes precedence.
- **Interrupted work continues.** After a restart, `get_next_work` returns the item you had already started.
- **A refused start no longer costs you the session.** If the operating system refuses to start Python, the server stays up and tries again on the next tool call.

## Before you upgrade

Stored plans, Profiles, and Memory need no migration. Check these three defaults:

| If you | Do this |
| --- | --- |
| Use a client that expects all 20 tools | Set `WORKFLOW_SKILL_ROUTER_TOOLS=all` in the MCP server's environment |
| Need the same work mode every time | Set `requested_work_mode`; automatic classification can now give a different answer for the same text |
| Match parts of words in a Profile | List whole words. `ui` no longer matches “build”; Chinese keywords match as before |

To install or update, follow the guide for [Claude Code](/Workflow-skill-router/guides/install-claude-code/), [Codex](/Workflow-skill-router/guides/install-plugin/), or the [standalone Skill](/Workflow-skill-router/guides/install-skill/).

## What has not been shown

The model evaluation covers routing decisions. It does not show that a Skill was activated or that finished work is better. The token comparison covers planning, not doing the work, and a session that never uses the Router costs the same in both versions.

The [changelog](https://github.com/eric861129/Workflow-skill-router/blob/main/CHANGELOG.md) lists every change.
