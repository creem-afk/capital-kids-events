from __future__ import annotations

import re


_BRACKETED_LABEL = re.compile(r"\[[^\]]+\]|【[^】]+】|\([^)]*(?:무료|유료|모집|접수)[^)]*\)")
_YEAR_PREFIX = re.compile(r"^\s*(?:19|20)\d{2}(?:년)?\s*")
_PUNCTUATION = re.compile(r"[^0-9A-Za-z가-힣\s]")
_WHITESPACE = re.compile(r"\s+")


def normalize_title(text: str) -> str:
    value = _BRACKETED_LABEL.sub(" ", text)
    value = _YEAR_PREFIX.sub("", value)
    value = _PUNCTUATION.sub(" ", value)
    return _WHITESPACE.sub(" ", value).strip().casefold()


def classify_grade_tags(text: str) -> set[str]:
    compact = re.sub(r"\s+", "", text)
    tags: set[str] = set()

    if "가족" in compact or "동반" in compact:
        tags.add("family")
    if "초등학생" in compact or "초등전학년" in compact:
        tags.add("all_elementary")
    if "저학년" in compact:
        tags.add("lower_elementary")
    if "고학년" in compact:
        tags.add("upper_elementary")

    for start_text, end_text in re.findall(
        r"(?:초등(?:학교)?)?(\d)\s*(?:~|-|–|—|∼)\s*(\d)학년",
        text,
    ):
        start, end = int(start_text), int(end_text)
        if start <= 1 and end >= 6:
            tags.add("all_elementary")
        elif end <= 3:
            tags.add("lower_elementary")
        elif start >= 4:
            tags.add("upper_elementary")
        else:
            tags.add("all_elementary")

    if "all_elementary" in tags:
        tags.discard("lower_elementary")
        tags.discard("upper_elementary")
    return tags


def normalize_region(address: str) -> tuple[str, str]:
    patterns = (
        ("서울", r"서울(?:특별시)?\s+([가-힣]+구)"),
        ("경기", r"경기(?:도)?\s+([가-힣]+(?:시|군))"),
        ("인천", r"인천(?:광역시)?\s+([가-힣]+(?:구|군))"),
    )
    for region, pattern in patterns:
        match = re.search(pattern, address)
        if match:
            return region, match.group(1)
    raise ValueError(f"수도권 주소로 분류할 수 없습니다: {address}")

