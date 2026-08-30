from __future__ import annotations

import re

_BRACKETED_LABEL = re.compile(r"\[[^\]]+\]|【[^】]+】|\([^)]*(?:무료|유료|모집|접수|추측)[^)]*\)")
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



_FAMILY_HINT = re.compile(
    r"어린이|아동|키즈|유아|가족|초등|인형극|동화|그림책|주니어|체험"
)
_NOT_FOR_CHILDREN = re.compile(r"시니어|어르신|노인|성인전용|청소년")


def looks_family_friendly(text: str) -> bool:
    """관람대상 필드가 없는 출처를 제목·분야만으로 느슨하게 거른다.

    문화포털 API(period2/detail2)에는 관람대상 항목이 아예 없다. 정확한 학년 판정은
    불가능하므로 어린이·가족 관련 낱말이 있으면 통과시키고, 성인 대상이 명시된 것만 뺀다.
    """
    compact = re.sub(r"\s+", "", text)
    if _NOT_FOR_CHILDREN.search(compact):
        return False
    return bool(_FAMILY_HINT.search(compact))


def region_from_parts(area: str, sigungu: str) -> tuple[str, str]:
    """시도명과 시군구명이 따로 오는 출처용 지역 분류."""
    region = area.strip()
    if region not in {"서울", "경기", "인천"}:
        raise ValueError(f"수도권이 아닙니다: {area}")
    return region, sigungu.strip()
