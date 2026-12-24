"""Score the deterministic objective classifier against labelled objectives.

This measures the local classifier only. It does not run a model, does not measure
Skill activation, and is not model-behaviour evidence.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "evaluation" / "v2" / "classifier"
SOURCE = ROOT / "packages" / "router-core" / "src"
ENVELOPES = ("single", "phased", "managed-goal")


def load_rows(split: str) -> list[dict]:
    text = (CORPUS / f"{split}-objectives.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def load_classifier(runtime: Path):
    """從 Core 原始碼目錄或任何版本的 `.pyz` 載入分類流程。"""

    sys.path.insert(0, str(runtime))
    from dataclasses import replace

    from workflow_skill_router.routing.directives import resolve_directive
    from workflow_skill_router.routing.models import DirectiveInput, GoalRelation, RuntimeMode
    from workflow_skill_router.routing.profiler import decide_request
    from workflow_skill_router.routing.task_signal_analyzer import analyze_task_signals

    def classify(objective: str) -> tuple[str, str]:
        # 與 plan_work 相同：沒有 Profile、沒有指定 Skill，也沒有 work mode 提示。
        directive = replace(
            resolve_directive(DirectiveInput(
                text=objective,
                explicit_skill_ids=(),
                skill_semantics_hint=None,
                requested_work_mode_hint=None,
            )),
            requested_work_mode=None,
        )
        analysis = analyze_task_signals(objective)
        decision = decide_request(
            GoalRelation.NONE, analysis.signals, directive, RuntimeMode.SKILL_ONLY
        )
        return decision.routing.envelope.value, analysis.classifier_revision

    return classify


def score(classify, rows: list[dict]) -> dict:
    confusion: Counter[tuple[str, str]] = Counter()
    revisions = set()
    for row in rows:
        envelope, revision = classify(row["objective"])
        revisions.add(revision)
        confusion[(row["expected"], envelope)] += 1
    correct = sum(count for (expected, actual), count in confusion.items() if expected == actual)
    return {
        "classifier_revision": "/".join(sorted(revisions)),
        "objectives": len(rows),
        "correct": correct,
        "accuracy": round(correct / len(rows), 4),
        "confusion": {
            expected: {actual: confusion[(expected, actual)] for actual in ENVELOPES}
            for expected in ENVELOPES
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runtime", type=Path, default=SOURCE, help="Core source directory or .pyz")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if not args.runtime.exists():
        parser.error(f"runtime not found: {args.runtime}")
    classify = load_classifier(args.runtime.resolve())
    report = {}
    for split in ("tuning", "test"):
        rows = load_rows(split)
        for name in sorted({row["set"] for row in rows}):
            report[f"{split}/{name}"] = score(classify, [row for row in rows if row["set"] == name])
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    for name, result in report.items():
        print(f"{name:18s} {result['correct']:3d}/{result['objectives']} = {result['accuracy']:.1%}"
              f"  ({result['classifier_revision']})")
        for expected, row in result["confusion"].items():
            print(f"    {expected:13s} " + "  ".join(f"{key}={value}" for key, value in row.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
