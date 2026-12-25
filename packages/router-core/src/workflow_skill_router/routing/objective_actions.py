"""從任務目標找出使用者真正要求的動作，並排除名詞、否定與補述子句。"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from functools import cache
import re

from . import objective_lexicon as lexicon


@dataclass(frozen=True, slots=True)
class ActionOccurrence:
    family: str
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class ActionScan:
    actions: tuple[ActionOccurrence, ...]
    ignored_negation: bool


@dataclass(frozen=True, slots=True)
class _Token:
    text: str
    start: int
    end: int
    kind: str  # word、cjk、number 或 mark


_TOKEN = re.compile(
    r"(?P<word>[a-z][a-z0-9_]*(?:[.'’/-][a-z0-9_]+)*)"
    r"|(?P<cjk>[\u3400-\u9fff]+)"
    r"|(?P<number>\d+(?:\.\d+)*)"
    r"|(?P<mark>[^\s])"
)
_CHINESE_CLAUSE = re.compile(r"[^,.;:!?。，；：！？、\n()]+")
_BOUNDARY_MARKS = frozenset(",.;:!?()[]-–—>→•*/、。，；：！？\"'")


@cache
def _pattern(expression: str) -> re.Pattern[str]:
    return re.compile(expression)


def scan_actions(objective: str) -> ActionScan:
    """回傳依位置排序、未被否定的動作。`objective` 必須已正規化為小寫。"""

    found: list[ActionOccurrence] = []
    negated = False
    for occurrence, is_negated in (*_english_actions(objective), *_chinese_actions(objective)):
        if is_negated:
            negated = True
        else:
            found.append(occurrence)
    return ActionScan(tuple(sorted(found, key=lambda item: (item.start, item.end))), negated)


# --- English -----------------------------------------------------------------

def _english_actions(objective: str) -> Iterator[tuple[ActionOccurrence, bool]]:
    tokens = [
        _Token(match.group().replace("’", "'"), match.start(), match.end(), match.lastgroup or "mark")
        for match in _TOKEN.finditer(objective)
    ]
    previous_negated_at = -1
    seen_action = False
    for index, token in enumerate(tokens):
        if token.kind != "word":
            continue
        if seen_action and (joiner := _deliverable_joiner(tokens, index)):
            for family in _artifact_families(tokens, index + joiner) or (lexicon.IMPLEMENT,):
                yield ActionOccurrence(family, token.start, token.end), False
            continue
        families = _english_families(tokens, index)
        if not families:
            continue
        # 「do not test or document」的第二個動詞沿用前一個否定。
        inherits = previous_negated_at >= 0 and _continues_negation(tokens, previous_negated_at, index)
        negated = inherits or _is_english_negated(tokens, index)
        if negated:
            previous_negated_at = index
        seen_action = True
        for family in families:
            yield ActionOccurrence(family, token.start, token.end), negated
    if not seen_action:
        yield from ((item, False) for item in _english_deliverable_list(tokens))


def _english_deliverable_list(tokens: list[_Token]) -> Iterator[ActionOccurrence]:
    """「Wireframes, implementation and test coverage for X」：沒有動詞的交付清單。"""

    families = _artifact_families(tokens, 0)
    if len(families) > 1:
        for position, family in enumerate(families):
            yield ActionOccurrence(family, tokens[position].start, tokens[position].end)


def _deliverable_joiner(tokens: list[_Token], index: int) -> int:
    for words in lexicon.ENGLISH_DELIVERABLE_JOINERS:
        if tuple(token.text for token in tokens[index:index + len(words)]) == words:
            # plus、along with 只有接著已知產物時才是新的交付項目。
            if words[0] in {"followed", "follow"} or _artifact_families(tokens, index + len(words)):
                return len(words)
    return 0


def _english_families(tokens: list[_Token], index: int) -> tuple[str, ...]:
    word = tokens[index].text
    phrasal = _phrasal_family(tokens, index)
    if phrasal is not None:
        return (phrasal,) if _is_imperative(tokens, index, noun_like=False) else ()
    if word in lexicon.ENGLISH_VERBS:
        noun_like = word in lexicon.ENGLISH_NOUN_VERBS
        return (lexicon.ENGLISH_VERBS[word],) if _is_imperative(tokens, index, noun_like=noun_like) else ()
    if word in lexicon.ENGLISH_GENERIC_VERBS:
        if not _is_imperative(tokens, index, noun_like=False):
            return ()
        artifacts = _artifact_families(tokens, index + 1)
        default = lexicon.ENGLISH_GENERIC_VERBS[word]
        return artifacts or (() if default is None else (default,))
    return _inflected_family(tokens, index)


def _phrasal_family(tokens: list[_Token], index: int) -> str | None:
    if index + 1 < len(tokens):
        compound = lexicon.ENGLISH_COMPOUND_VERBS.get((tokens[index].text, tokens[index + 1].text))
        if compound is not None:
            return compound
    for verb, particles, family in lexicon.ENGLISH_PHRASAL_VERBS:
        if tokens[index].text != verb:
            continue
        for start in range(index + 1, min(index + 7, len(tokens))):
            if tokens[start].kind == "mark":
                break
            if tuple(item.text for item in tokens[start:start + len(particles)]) == particles:
                return family
    return None


def _is_imperative(tokens: list[_Token], index: int, *, noun_like: bool) -> bool:
    following = tokens[index + 1] if index + 1 < len(tokens) else None
    if noun_like and following is not None and following.text in lexicon.ENGLISH_NOUN_FOLLOWERS:
        return False
    if index == 0:
        return True
    previous = tokens[index - 1]
    if previous.kind == "cjk":
        if _pattern(lexicon.CHINESE_LEAD_IN).search(previous.text):
            return True
        return not noun_like and not previous.text.endswith(tuple("的個這那次有在用"))
    if previous.kind == "mark":
        if previous.text not in _BOUNDARY_MARKS:
            return False
        return not (noun_like and _is_noun_list(tokens, index))
    if previous.kind == "number":
        return False
    if previous.text in lexicon.ENGLISH_LEAD_WORDS:
        return not (noun_like and _is_noun_list(tokens, index))
    if previous.text in lexicon.ENGLISH_NEGATORS:
        return True
    before = tokens[index - 2].text if index >= 2 else ""
    if previous.text == "to":
        return before in lexicon.ENGLISH_INFINITIVE_HEADS
    if previous.text in {"me", "us"}:
        return before in {"help", "let"}
    if previous.text in {"you", "we", "i"}:
        return before in lexicon.ENGLISH_MODALS and not _is_subordinate(tokens, index)
    if previous.text in lexicon.ENGLISH_MODALS:
        return before in {"we", "i", "you"} and not _is_subordinate(tokens, index)
    return False


def _is_subordinate(tokens: list[_Token], index: int) -> bool:
    for token in reversed(tokens[max(0, index - 6):index]):
        if token.kind == "mark" or token.text in {"and", "then"}:
            return False
        if token.text in lexicon.ENGLISH_SUBORDINATORS:
            return True
    return False


_LIST_JOINERS = frozenset({",", "and", "or", "/", "&"})


def _is_noun_list(tokens: list[_Token], index: int) -> bool:
    """辨識「the lint, test, and build configs」這類共用中心語的名詞並列。"""

    if tokens[index - 1].text not in _LIST_JOINERS:
        return False
    first = index - 1
    while first > 0 and (
        tokens[first].text in _LIST_JOINERS or tokens[first].text in lexicon.ENGLISH_NOUN_MODIFIERS
    ):
        first -= 1
    if tokens[first].text not in lexicon.ENGLISH_DETERMINERS or first == index - 2:
        return False
    cursor = index + 1
    while cursor < len(tokens) and (
        tokens[cursor].text in _LIST_JOINERS or tokens[cursor].text in lexicon.ENGLISH_NOUN_MODIFIERS
    ):
        cursor += 1
    if cursor >= len(tokens) or tokens[cursor].kind != "word":
        return False
    head = tokens[cursor].text
    return head not in lexicon.ENGLISH_DETERMINERS and head not in lexicon.ENGLISH_OBJECT_STOPS


def _artifact_families(tokens: list[_Token], start: int) -> tuple[str, ...]:
    """依受詞的中心語判斷產物；支援「tests and docs」這種並列受詞。"""

    families: list[str] = []
    phrase: list[str] = []
    for token in (*tokens[start:start + 16], None):
        ends_object = token is None or token.text in lexicon.ENGLISH_OBJECT_STOPS or token.kind in {"mark", "cjk"}
        if not ends_object and token.text not in {"and", "plus"}:
            phrase.append(token.text)
            continue
        family = _artifact_family(phrase)
        if family is None:
            break
        if family not in families:
            families.append(family)
        if ends_object and (token is None or token.text != ","):
            break
        phrase = []
    return tuple(families)


def _artifact_family(phrase: list[str]) -> str | None:
    if phrase and phrase[-1] in {"first", "second", "third"}:
        phrase = phrase[:-1]
    if not phrase:
        return None
    compound = lexicon.ENGLISH_ARTIFACT_PHRASES.get(tuple(phrase[-2:]))
    return compound or lexicon.ENGLISH_ARTIFACTS.get(phrase[-1])


def _inflected_family(tokens: list[_Token], index: int) -> tuple[str, ...]:
    word = tokens[index].text
    if word.endswith("ing"):
        family = _stem_family(word[:-3])
        if family is None or index == 0:
            return ()
        lead = tokens[index - 1].text
        if lead in {"me", "us"} and index >= 2:
            lead = tokens[index - 2].text
        if lead in lexicon.ENGLISH_GERUND_LEADS:
            return (family,)
        return ()
    if word.endswith(("ed", "ilt", "itten")):
        family = _stem_family({"built": "build", "written": "write"}.get(word, word[:-2]))
        if family is None or not _is_requested_result(tokens, index):
            return ()
        return (family,)
    return ()


def _stem_family(stem: str) -> str | None:
    for candidate in (stem, stem + "e", stem[:-1] if stem[-2:-1] == stem[-1:] else stem):
        if candidate in lexicon.ENGLISH_VERBS:
            return lexicon.ENGLISH_VERBS[candidate]
    return None


def _is_requested_result(tokens: list[_Token], index: int) -> bool:
    """「I need the export built and then documented」：過去分詞是要求的結果。"""

    following = tokens[index + 1] if index + 1 < len(tokens) else None
    if following is not None and following.kind == "word" and following.text not in {"and", "then", *lexicon.ENGLISH_OBJECT_STOPS}:
        return False
    for token in reversed(tokens[:index]):
        if token.text in {".", ";", "!", "?"}:
            return False
        if token.text in lexicon.ENGLISH_PASSIVE_REQUESTS:
            return True
    return False


def _is_english_negated(tokens: list[_Token], index: int) -> bool:
    for token in reversed(tokens[max(0, index - 3):index]):
        if token.kind == "mark" or token.text in {"and", "but", "then", "just"}:
            return False
        if token.text in lexicon.ENGLISH_NEGATORS:
            return True
    return False


def _continues_negation(tokens: list[_Token], negated: int, index: int) -> bool:
    between = tokens[negated + 1:index]
    return bool(between) and between[-1].text in {"or", "and"} and all(
        token.kind == "word" and token.text not in {"then", "but", "just"} for token in between
    )


# --- 繁體中文 -----------------------------------------------------------------

def _chinese_actions(objective: str) -> Iterator[tuple[ActionOccurrence, bool]]:
    if _pattern(r"[\u3400-\u9fff]").search(objective) is None:
        return
    for clause in _CHINESE_CLAUSE.finditer(objective):
        accepted_end = -1
        text = clause.group()
        for start, end, family in _chinese_candidates(text):
            # 「規劃遷移」「規劃釋出」的後一個動作是前一個動作的受詞。
            if start <= accepted_end:
                continue
            if not _is_chinese_action(text, start, end):
                continue
            accepted_end = end
            yield (
                ActionOccurrence(family, clause.start() + start, clause.start() + end),
                _is_chinese_negated(text[:start]),
            )
    yield from _chinese_deliverable_list(objective)


def _chinese_deliverable_list(objective: str) -> Iterator[tuple[ActionOccurrence, bool]]:
    items: list[ActionOccurrence] = []
    start = 0
    for separator in (*_pattern(lexicon.CHINESE_LIST_SEPARATOR).finditer(objective), None):
        stop = len(objective) if separator is None else separator.start()
        segment = objective[start:stop].rstrip()
        for family, expression in lexicon.CHINESE_LIST_ITEMS.items():
            if (match := _pattern(expression).search(segment)) and not _is_chinese_negated(segment[:match.start()]):
                items.append(ActionOccurrence(family, start + match.start(), start + match.end()))
        start = stop if separator is None else separator.end()
    # 單一項目多半只是名詞，兩種以上不同交付才是清單。
    if len({item.family for item in items}) > 1:
        yield from ((item, False) for item in items)


def _chinese_candidates(clause: str) -> list[tuple[int, int, str]]:
    candidates: list[tuple[int, int, str]] = []
    for family, expression in lexicon.CHINESE_VERBS.items():
        candidates += [(item.start(), item.end(), family) for item in _pattern(expression).finditer(clause)]
    for family, expression in lexicon.CHINESE_NOUN_VERBS.items():
        candidates += [
            (item.start(), item.end(), family)
            for item in _pattern(expression).finditer(clause)
            if _is_chinese_verb_position(clause, item.start(), item.end())
        ]
    generic = _chinese_generic_actions(clause)
    # 「加上測試」「更新文件」由產物決定階段，優先於同位置的一般動作。
    claimed = {item[0] for item in generic}
    return sorted([item for item in candidates if item[0] not in claimed] + generic)


def _is_chinese_verb_position(clause: str, start: int, end: int) -> bool:
    before = clause[:start]
    return _pattern(lexicon.CHINESE_NOUN_FOLLOWER).search(clause[end:]) is None and (
        _pattern(lexicon.CHINESE_LEAD_IN).search(before) is not None or _is_chinese_negated(before)
    )


def _chinese_generic_actions(clause: str) -> list[tuple[int, int, str]]:
    actions: list[tuple[int, int, str]] = []
    verbs = list(_pattern(lexicon.CHINESE_GENERIC_VERB).finditer(clause))
    for position, verb in enumerate(verbs):
        limit = verbs[position + 1].start() if position + 1 < len(verbs) else len(clause)
        tail = clause[verb.end():limit]
        families = {
            family: matches[-1]
            for family, expression in lexicon.CHINESE_ARTIFACTS.items()
            if (matches := [
                item for item in _pattern(expression).finditer(tail)
                if not tail[item.end():].startswith(("的", "檔", "庫", "站"))
            ])
        }
        if not families and verb.group() in {"整理", "寫", "撰寫"} and _pattern(lexicon.CHINESE_PROCESS_NOTES).search(tail):
            actions.append((verb.start(), verb.end(), lexicon.DOCUMENT))
        # 範圍涵蓋到產物為止，中間的「部署」「建置」是修飾語，不是另一個動作。
        begin = verb.start()
        for family, artifact in sorted(families.items(), key=lambda item: item[1].start()):
            actions.append((begin, verb.end() + artifact.end(), family))
            begin = verb.end() + artifact.end() + 1
        if not families and (default := lexicon.CHINESE_GENERIC_DEFAULT.get(verb.group())):
            if not any(item[0] == verb.start() for item in actions):
                actions.append((verb.start(), verb.end(), default))
    return actions


def _is_chinese_action(clause: str, start: int, end: int) -> bool:
    before, after = clause[:start], clause[end:]
    if before.rstrip().endswith("的") or _pattern(lexicon.CHINESE_MODIFIER_FOLLOWER).search(after):
        return False
    if _pattern(lexicon.CHINESE_HOW_CLAUSE).search(before):
        return False
    if _pattern(lexicon.CHINESE_ROUTINE_OBJECT).search(after):
        return False
    return not (after.startswith(("後", "之後", "完")) and _pattern(lexicon.CHINESE_PAST_CLAUSE).search(clause))


def _is_chinese_negated(before: str) -> bool:
    return bool(
        _pattern(lexicon.CHINESE_NEGATION).search(before)
        or _pattern(lexicon.CHINESE_COORDINATED_NEGATION).search(before)
    )


__all__ = ["ActionOccurrence", "ActionScan", "scan_actions"]
