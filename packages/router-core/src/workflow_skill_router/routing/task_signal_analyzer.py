"""以確定性規則分析任務結構訊號，不涉及任何權限或執行行為。"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
import re
import unicodedata

from workflow_skill_router.routing.models import TaskSignals

from . import objective_lexicon as lexicon
from .objective_actions import ActionOccurrence, scan_actions


_CLASSIFIER_REVISION = "deterministic-objective-v3"
_MAX_OBJECTIVE_LENGTH = 4096
_STRONG_TAGS = {
    "cross-repo": "cross-repository-signal",
    "resumable": "resumable-signal",
    "milestone": "milestone-signal",
    "dependency-dag": "dependency-signal",
}
_NUMBERED_STAGE_PATTERN = re.compile(r"(?:^|[\s;,(])(\d{1,2})[.)、](?!\d)")


@cache
def _pattern(expression: str) -> re.Pattern[str]:
    return re.compile(expression)


@dataclass(frozen=True, slots=True)
class TaskSignalAnalysis:
    """任務結構分析結果；僅供既有路由分析使用。"""

    signals: TaskSignals
    confidence: str
    classifier_revision: str
    reason_codes: tuple[str, ...]


def analyze_task_signals(
    objective: str,
    *,
    trusted_domains: tuple[str, ...] = (),
    trusted_tags: tuple[str, ...] = (),
) -> TaskSignalAnalysis:
    """以確定性結構訊號分析任務，不檢查環境也不授與任何權限。"""
    normalized_objective = _normalize_objective(objective)
    normalized_domains = _normalize_values(trusted_domains)
    normalized_tags = _normalize_values(trusted_tags)

    reason_codes: list[str] = []
    scan = scan_actions(normalized_objective)
    positive_actions = scan.actions
    if scan.ignored_negation:
        reason_codes.append("negated-action-ignored")

    distinct_stages, numbered_action_entries = _count_distinct_stages(
        normalized_objective,
        positive_actions,
    )
    if distinct_stages > 1:
        if numbered_action_entries > 1 or (
            _count_sequence_breaks(normalized_objective, positive_actions) > 0
        ):
            reason_codes.append("multi-stage-sequence")
        else:
            reason_codes.append("multi-action-family")

    domain_count = max(1, len(normalized_domains))
    if domain_count > 1:
        reason_codes.append("trusted-multi-domain")

    strong_evidence = _find_strong_evidence(normalized_objective, normalized_tags)
    for tag, reason_code in _STRONG_TAGS.items():
        if tag in strong_evidence:
            reason_codes.append(reason_code)

    managed_goal = len(strong_evidence) >= 2 and _is_long_running_work(
        normalized_objective, normalized_tags
    )
    if managed_goal:
        reason_codes.append("managed-goal-evidence")

    signals = TaskSignals(
        domain_count=domain_count,
        distinct_stages=distinct_stages,
        milestone_count=2 if managed_goal and "milestone" in strong_evidence else 1,
        resumable=managed_goal and "resumable" in strong_evidence,
        cross_repo=managed_goal and "cross-repo" in strong_evidence,
        dependency_dag=managed_goal and "dependency-dag" in strong_evidence,
    )
    if not reason_codes:
        reason_codes.append("single-default")
    elif not managed_goal and distinct_stages == 1 and domain_count == 1:
        reason_codes.append("single-default")

    return TaskSignalAnalysis(
        signals=signals,
        confidence=_confidence(distinct_stages, domain_count, managed_goal),
        classifier_revision=_CLASSIFIER_REVISION,
        reason_codes=tuple(reason_codes),
    )


def _normalize_objective(objective: str) -> str:
    normalized = unicodedata.normalize("NFKC", objective).strip()
    if not normalized:
        raise ValueError("任務目標不可為空白")
    if len(normalized) > _MAX_OBJECTIVE_LENGTH:
        raise ValueError("任務目標不可超過 4096 個字元")
    return normalized.casefold()


def _normalize_values(values: tuple[str, ...]) -> frozenset[str]:
    return frozenset(
        unicodedata.normalize("NFKC", value).strip().casefold()
        for value in values
        if unicodedata.normalize("NFKC", value).strip()
    )


def _count_distinct_stages(
    objective: str,
    positive_actions: tuple[ActionOccurrence, ...],
) -> tuple[int, int]:
    families = {action.family for action in positive_actions}
    numbered_action_entries = _count_numbered_action_entries(objective, positive_actions)
    sequenced = 1 + _count_sequence_breaks(objective, positive_actions)
    return max(1, len(families), numbered_action_entries, sequenced), numbered_action_entries


def _count_sequence_breaks(
    objective: str,
    positive_actions: tuple[ActionOccurrence, ...],
) -> int:
    """計算相鄰動作之間有幾處明確的先後順序。"""
    sequence = _pattern(f"{lexicon.ENGLISH_SEQUENCE}|{lexicon.CHINESE_SEQUENCE}")
    return sum(
        sequence.search(objective, left.end, right.start) is not None
        for left, right in zip(positive_actions, positive_actions[1:])
    )


def _count_numbered_action_entries(
    objective: str,
    positive_actions: tuple[ActionOccurrence, ...],
) -> int:
    markers: list[re.Match[str]] = []
    for marker in _NUMBERED_STAGE_PATTERN.finditer(objective):
        # 只接受 1、2、3… 的連續編號，避免把版本或數量當成步驟。
        if int(marker.group(1)) == len(markers) + 1:
            markers.append(marker)
    count = 0
    for index, marker in enumerate(markers):
        entry_end = markers[index + 1].start() if index + 1 < len(markers) else len(objective)
        if any(marker.end() <= action.start < entry_end for action in positive_actions):
            count += 1
    return count


def _find_strong_evidence(objective: str, tags: frozenset[str]) -> frozenset[str]:
    evidence = {
        tag
        for tag, expression in lexicon.STRUCTURAL_SIGNALS.items()
        if tag in tags or any(
            not _is_negated_structure(objective, match.start())
            for match in _pattern(expression).finditer(objective)
        )
    }
    named = set(_pattern(lexicon.NAMED_REPOSITORY).findall(objective))
    if len(named - lexicon.NAMED_REPOSITORY_FILLERS) > 1:
        evidence.add("cross-repo")
    return frozenset(evidence)


def _is_long_running_work(objective: str, tags: frozenset[str]) -> bool:
    """排除只是在描述既有系統的局部工作。

    「修正兩個服務互相等待造成的死結」提到多個服務與相依，但工作本身只有一步。
    """

    if _pattern(lexicon.LOCAL_CHANGE_HEAD).search(objective) is None:
        return True
    work = _pattern(lexicon.DESCRIBED_SYSTEM).sub(" ", objective)
    evidence = _find_strong_evidence(work, tags)
    # 局部工作必須自己說明要跨多次進行或分段驗收，光是範圍廣或有相依並不足夠。
    return len(evidence) >= 2 and not evidence.isdisjoint({"resumable", "milestone"})


def _is_negated_structure(objective: str, start: int) -> bool:
    return _pattern(lexicon.STRUCTURAL_NEGATION).search(objective[max(0, start - 48):start]) is not None


def _confidence(distinct_stages: int, domain_count: int, managed_goal: bool) -> str:
    if managed_goal or distinct_stages >= 3:
        return "high"
    if distinct_stages > 1 or domain_count > 1:
        return "medium"
    return "low"
