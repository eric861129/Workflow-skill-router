# Tokens in real Codex sessions

On 2026-12-25, ten Codex sessions planned the same staged task: five with the v2.1.2 Plugin and five with the v2.2.0 candidate. Each called `plan_work` and `get_next_work` through the real MCP server and received a ready work item.

| Median of five sessions | v2.1.2 | v2.2.0 candidate | Change |
| --- | ---: | ---: | ---: |
| Input tokens | 111,544 | 87,365 | −22% |
| Input tokens not served from the cache | 13,548 | 7,351 | −46% |
| Output tokens | 587 | 500 | −15% |
| Seconds | 21.2 | 19.5 | −8% |

Codex counts the whole context again on every model request, so most input tokens in both versions are Codex's own instructions, served from the cache.

## Every session

| Version | Input | Not cached | Output | Seconds |
| --- | ---: | ---: | ---: | ---: |
| v2.1.2 | 136,482 | 13,878 | 618 | 23.3 |
| v2.1.2 | 111,544 | 13,548 | 587 | 21.2 |
| v2.1.2 | 135,274 | 13,590 | 657 | 24.9 |
| v2.1.2 | 109,244 | 12,785 | 574 | 20.7 |
| v2.1.2 | 111,492 | 13,522 | 533 | 19.8 |
| v2.2.0 candidate | 87,654 | 7,551 | 501 | 19.5 |
| v2.2.0 candidate | 86,327 | 7,005 | 522 | 19.5 |
| v2.2.0 candidate | 86,609 | 7,102 | 465 | 17.8 |
| v2.2.0 candidate | 87,365 | 7,351 | 500 | 19.7 |
| v2.2.0 candidate | 106,984 | 8,701 | 455 | 19.5 |

Codex CLI 0.177.4, GPT-6.2 Sol, `medium` reasoning, Windows 11. The task was: "Fix the date parser in src/dates.py so it rejects impossible days, then add regression tests."

## What this does not show

- It covers one task, one model, and one client. Other work can cost more or less.
- The sessions only planned the work. The tokens for doing it are not included, and nothing here says that the result is better.
- The read-only sandbox stopped the agent from opening the Skill file in both versions, so the shorter Skill instructions had no effect on these numbers.
- A session that never uses the Router gains nothing. In one session per version that only answered "OK", both versions added the same 84 input tokens, because Codex loads MCP tools on demand.

Repeat it with [`scripts/measure-host-tokens.py`](../../scripts/measure-host-tokens.py). It uses your Codex quota.
