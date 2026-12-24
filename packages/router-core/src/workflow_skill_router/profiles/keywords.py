"""Routing Profile 的目標關鍵字比對。

英數字關鍵字以單字為界：`ui` 不會命中 `build`，`api` 不會命中 `rapid`。常見詞形變化、
camelCase 與 `openapi` 這類複合字仍會命中。中日韓等不以空白分詞的文字維持子字串比對。
"""

from __future__ import annotations

from functools import lru_cache
import re
import unicodedata


_CAMEL_CASE_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
# 產品名稱不是 camelCase 複合字；拆開會讓 `java` 命中 JavaScript。
_UNSPLIT_NAMES = re.compile(r"JavaScript|TypeScript|GitHub|GitLab|YouTube|PowerShell|LinkedIn")
_COMPOUND_PREFIX = r"(?:open|web|micro)?"
_VOWELS = "aeiou"


def matches_any_keyword(keywords: tuple[str, ...], text: str) -> bool:
    """只要任一關鍵字出現在 `text` 就回傳 True。"""

    if not keywords:
        return False
    searchable = _searchable(text)
    return any(_keyword_pattern(keyword).search(searchable) is not None for keyword in keywords)


def _searchable(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text)
    split = _CAMEL_CASE_BOUNDARY.sub(" ", _UNSPLIT_NAMES.sub(lambda match: match.group().lower(), normalized))
    # 換行不會出現在關鍵字裡，可避免跨越兩份文字誤判。
    return f"{normalized}\n{split}".casefold()


@lru_cache(maxsize=2048)
def _keyword_pattern(keyword: str) -> re.Pattern[str]:
    folded = unicodedata.normalize("NFKC", keyword).casefold().strip()
    words = [word for word in re.split(r"[\s_-]+", folded) if word]
    if not words:
        return re.compile(re.escape(folded) or r"(?!)")
    body = r"[ \t_-]*".join(map(re.escape, words[:-1])) + (r"[ \t_-]+" if len(words) > 1 else "")
    prefix = rf"(?<![a-z0-9]){_COMPOUND_PREFIX if len(words[0]) > 2 else ''}" if _is_ascii_word(words[0][0]) else ""
    last = words[-1]
    if not _is_ascii_word(last[-1]):
        return re.compile(prefix + body + re.escape(last))
    return re.compile(rf"{prefix}{body}{_inflected(last)}(?![a-z])")


def _is_ascii_word(character: str) -> bool:
    return character.isascii() and character.isalnum()


def _inflected(word: str) -> str:
    """常見詞形變化；兩個字母以下只接受複數，避免過度命中。"""

    escaped = re.escape(word)
    if len(word) <= 2 or not word[-1].isalpha():
        return rf"{escaped}s?"
    if word.endswith("e"):
        return rf"{escaped[:-1]}(?:e(?:s|d|r|rs|ment|ments)?|ing|ion|ions|or|ors)"
    if word.endswith("y") and word[-2] not in _VOWELS:
        return rf"{escaped[:-1]}(?:y|ying|ies|ied|ier|iers)"
    doubled = rf"{escaped[-1]}?" if word[-1] not in _VOWELS + "wxy" else ""
    return rf"{escaped}(?:s|es|ment|ments|ion|ions|or|ors|{doubled}(?:ed|er|ers|ing|ings))?"


__all__ = ["matches_any_keyword"]
