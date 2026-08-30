from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

_BRACKETED_LABEL = re.compile(r"\[[^\]]+\]|【[^】]+】|\([^)]*(?:무료|유료|모집|접수|추측)[^)]*\)")
_YEAR_PREFIX = re.compile(r"^\s*(?:19|20)\d{2}(?:년)?\s*")
_PUNCTUATION = re.compile(r"[^0-9A-Za-z가-힣\s]")
_WHITESPACE = re.compile(r"\s+")


def normalize_title(text: str) -> str:
    value = _BRACKETED_LABEL.sub(" ", text)
    value = _YEAR_PREFIX.sub("", value)
    value = _PUNCTUATION.sub(" ", value)
    return _WHITESPACE.sub(" ", value).strip().casefold()


# 대상 판별. 태그만 돌려주면 "왜 그렇게 됐는지"와 "공개해도 되는지"를 알 수 없어서,
# 태그·신뢰도·근거를 함께 돌려준다.
Confidence = Literal["high", "medium", "review", "rejected"]
GradeTag = Literal[
    "lower_elementary",
    "upper_elementary",
    "all_elementary",
    "elementary_unspecified",
    "family",
    "preschool",
]


@dataclass(frozen=True)
class AudienceDecision:
    grade_tags: frozenset[str]
    confidence: Confidence
    reasons: tuple[str, ...]

    @property
    def publishable(self) -> bool:
        return self.confidence in {"high", "medium"}


# 초등이라고 직접 말하는 신호. 성인·유아 차단을 뚫으려면 이 수준의 근거가 있어야 한다.
# "어린이"만으로는 부족하다("아동, 19일 성인" 같은 제목이 통과해 버린다).
_EXPLICIT_ELEMENTARY = re.compile(r"초등(?:학교|학생)?|초등생|초교생")
# 어린이집은 보육기관이라 제외한다.
_GENERAL_CHILD = re.compile(r"어린이(?!집)|아동|키즈|소년소녀")
_PRESCHOOL_ONLY = re.compile(
    r"영?유아|미취학|유치원|어린이집|만\s*[2-7]\s*세|[2-7]\s*[~～\-]\s*[2-7]\s*세"
)
_ADULT_ONLY = re.compile(
    r"난임|임산부|숲태교|태교|양육자|보호자\s*교육|보육교사|보육교직원|교직원\s*교육|"
    r"성인|어르신|노인|중장년|대학생|시니어"
)
_SECONDARY_SCHOOL = re.compile(r"중고등|중·고등|중학|중등|고등|고교")
_FAMILY_SIGNAL = re.compile(r"가족|동반")

# 숫자 없이 학년대를 말하는 표현. 이 처리를 빠뜨리면 "초등 고학년"이 학년 미상이 된다.
_GRADE_WORD_TAGS = (
    (re.compile(r"저학년"), "lower_elementary"),
    (re.compile(r"고학년"), "upper_elementary"),
    (re.compile(r"전\s*학년|전체\s*학년"), "all_elementary"),
)
_GRADE_RANGE = re.compile(r"(?P<start>\d)\s*(?:~|～|-|–|—|∼)\s*(?P<end>\d)\s*학년")
_GRADE_LIST = re.compile(r"(?:\d\s*,\s*)+\d\s*학년")
_GRADE_OPEN = re.compile(r"(?P<start>\d)\s*학년\s*(?:~|～|-|–|—|∼)\s*(?:성인|일반|누구나)")
_GRADE_SINGLE = re.compile(r"(?<![\d~～\-–—∼,])\s*(?P<grade>\d)\s*학년")


def _tags_for_grades(grades: set[int]) -> set[str]:
    grades = {g for g in grades if 1 <= g <= 6}
    if not grades:
        return set()
    if min(grades) <= 1 and max(grades) >= 6:
        return {"all_elementary"}
    tags: set[str] = set()
    if any(g <= 3 for g in grades):
        tags.add("lower_elementary")
    if any(g >= 4 for g in grades):
        tags.add("upper_elementary")
    return tags


def _classify_grade_tags(text: str) -> set[str]:
    """모든 학년 표현을 검사해 합집합을 만든다.

    하나라도 먼저 걸렸다고 나머지를 건너뛰면 "초등 1~3학년 및 6학년"에서
    6학년이 사라진다.
    """
    if _SECONDARY_SCHOOL.search(text) and not _EXPLICIT_ELEMENTARY.search(text):
        return set()

    tags: set[str] = set()
    for pattern, tag in _GRADE_WORD_TAGS:
        if pattern.search(text):
            tags.add(tag)
    for match in _GRADE_RANGE.finditer(text):
        start, end = int(match.group("start")), int(match.group("end"))
        tags.update(_tags_for_grades(set(range(min(start, end), max(start, end) + 1))))
    for match in _GRADE_LIST.finditer(text):
        tags.update(_tags_for_grades({int(v) for v in re.findall(r"\d", match.group(0))}))
    for match in _GRADE_OPEN.finditer(text):
        tags.update(_tags_for_grades(set(range(int(match.group("start")), 7))))
    for match in _GRADE_SINGLE.finditer(text):
        tags.update(_tags_for_grades({int(match.group("grade"))}))

    if "all_elementary" in tags:
        tags.discard("lower_elementary")
        tags.discard("upper_elementary")
    return tags


def classify_audience(*parts: str) -> AudienceDecision:
    text = " ".join(part for part in parts if part).strip()
    grade_tags = _classify_grade_tags(text)
    explicit = bool(grade_tags & {"lower_elementary", "upper_elementary", "all_elementary"}) or bool(
        _EXPLICIT_ELEMENTARY.search(text)
    )
    family = bool(_FAMILY_SIGNAL.search(text))

    # 성인·교직원 전용은 초등이라고 직접 적혀 있을 때만 통과시킨다.
    if _ADULT_ONLY.search(text) and not explicit:
        return AudienceDecision(frozenset(), "rejected", ("adult_or_staff_only",))

    # 유아 전용을 초등 행사로 공개하지 않는다. 태그는 남겨 나중에 쓸 수 있게 한다.
    if _PRESCHOOL_ONLY.search(text) and not explicit:
        tags = {"preschool"} | ({"family"} if family else set())
        return AudienceDecision(
            frozenset(tags), "review", ("preschool_without_elementary_signal",)
        )

    if family:
        grade_tags.add("family")
    if explicit and not (grade_tags & {"lower_elementary", "upper_elementary", "all_elementary"}):
        grade_tags.add("elementary_unspecified")
    if _GENERAL_CHILD.search(text) and not grade_tags:
        grade_tags.add("elementary_unspecified")

    if grade_tags & {"lower_elementary", "upper_elementary", "all_elementary"}:
        confidence: Confidence = "high"
    elif grade_tags:
        confidence = "medium"
    else:
        return AudienceDecision(frozenset(), "rejected", ("no_audience_signal",))
    return AudienceDecision(frozenset(grade_tags), confidence, ("classified_from_target_text",))


def classify_grade_tags(text: str) -> set[str]:
    """기존 호출부를 위한 얇은 wrapper. 새 코드는 classify_audience를 쓴다."""
    return set(classify_audience(text).grade_tags)


_SEOUL_DISTRICTS = frozenset(
    ["종로구", "중구", "용산구", "성동구", "광진구", "동대문구", "중랑구", "성북구", "강북구", "도봉구", "노원구", "은평구", "서대문구", "마포구", "양천구", "강서구", "구로구", "금천구", "영등포구", "동작구", "관악구", "서초구", "강남구", "송파구", "강동구"]
)
# 2026-07-01 인천형 행정체제 개편 시행: 중구+동구 -> 제물포구, 영종도 -> 영종구,
# 서구 -> 서해구 + 검단구.
_INCHEON_DISTRICTS = frozenset(
    [
        "제물포구",
        "영종구",
        "미추홀구",
        "연수구",
        "남동구",
        "부평구",
        "계양구",
        "서해구",
        "검단구",
        "강화군",
        "옹진군",
    ]
)
# 개편 전 이름. 인천이라는 힌트가 있어도 새 구를 특정할 수 없으므로 시도만 확정한다.
_INCHEON_LEGACY = frozenset(["중구", "동구", "서구"])
_GYEONGGI_CITIES = frozenset(
    ["수원시", "성남시", "의정부시", "안양시", "부천시", "광명시", "평택시", "동두천시", "안산시", "고양시", "과천시", "구리시", "남양주시", "오산시", "시흥시", "군포시", "의왕시", "하남시", "용인시", "파주시", "이천시", "안성시", "김포시", "화성시", "광주시", "양주시", "포천시", "여주시", "연천군", "가평군", "양평군"]
)


class RegionResolutionError(ValueError):
    """지역을 확정할 수 없어 공개하지 않는다."""


REGION_DISTRICTS: dict[str, frozenset[str]] = {
    "서울": _SEOUL_DISTRICTS,
    "경기": _GYEONGGI_CITIES,
    "인천": _INCHEON_DISTRICTS,
}


def region_from_district(name: str) -> tuple[str, str]:
    """이름만 주어졌을 때. 새 코드는 resolve_region을 쓴다."""
    return resolve_region(name)


def resolve_region(
    district: str,
    *,
    region_hint: str | None = None,
    address: str = "",
) -> tuple[str, str]:
    """지역을 확정한다. 확정할 수 없으면 임의로 서울로 단정하지 않고 예외를 낸다.

    서울 출처라고 무조건 서울로 두면 과천시 행사가 "서울 · 과천시"가 된다(실측 16건).
    반대로 시군구가 비어 있다고 조용히 버리면 왜 빠졌는지 알 수 없다(실측 19건).
    """
    name = district.strip()
    hint = (region_hint or "").strip()

    addressed = None
    if address.strip():
        try:
            addressed = normalize_region(address)
        except ValueError:
            addressed = None

    named: tuple[str, str] | None = None
    if hint and name:
        table = {"서울": _SEOUL_DISTRICTS, "경기": _GYEONGGI_CITIES, "인천": _INCHEON_DISTRICTS}
        if name in table.get(hint, frozenset()):
            named = (hint, name)
        elif hint == "인천" and name in _INCHEON_LEGACY:
            named = ("인천", "")
    if named is None and name:
        matches = [
            region
            for region, table in (
                ("서울", _SEOUL_DISTRICTS),
                ("경기", _GYEONGGI_CITIES),
                ("인천", _INCHEON_DISTRICTS),
            )
            if name in table
        ]
        if len(matches) == 1:
            named = (matches[0], name)

    if named and addressed:
        if named[0] != addressed[0]:
            raise RegionResolutionError("region_hint_conflicts_with_address")
        if named[1] and addressed[1] and named[1] != addressed[1]:
            raise RegionResolutionError("district_conflicts_with_address")
        return addressed[0], addressed[1] or named[1]
    if addressed:
        return addressed
    if named and named[1]:
        return named

    raise RegionResolutionError(f"지역을 확정할 수 없습니다: district={district!r} address={address!r}")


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



# 제목에 이 낱말이 있으면 대상이 분명하다.
CultureAudienceStrength = Literal["strong", "weak", "rejected"]


@dataclass(frozen=True)
class CultureAudienceDecision:
    strength: CultureAudienceStrength
    reasons: tuple[str, ...]

    @property
    def publishable(self) -> bool:
        # 정확도를 수집량보다 우선한다. weak는 자동 공개하지 않는다.
        return self.strength == "strong"


_CULTURE_STRONG = re.compile(r"초등|초등생|초교생|어린이(?!집)|아동|키즈|가족|인형극|동화|그림책|주니어")
_CULTURE_WEAK = re.compile(r"체험|교육|워크숍")
_CULTURE_STRONG_REALM = {"아동/가족"}


def classify_culture_audience(title: str, realm_name: str = "") -> CultureAudienceDecision:
    """문화포털에는 관람대상 필드가 없어 제목·분야로만 판단한다.

    분야명에 일반 낱말을 매칭하면 안 된다. 분야 하나가 "교육/체험"이라
    그 분야 전체가 통과한다.
    """
    text = title.strip()
    if _ADULT_ONLY.search(text):
        return CultureAudienceDecision("rejected", ("adult_or_staff_only",))
    if _PRESCHOOL_ONLY.search(text) and not _EXPLICIT_ELEMENTARY.search(text):
        return CultureAudienceDecision("rejected", ("preschool_without_elementary_signal",))
    if realm_name.strip() in _CULTURE_STRONG_REALM:
        return CultureAudienceDecision("strong", ("child_family_realm",))
    if _CULTURE_STRONG.search(text):
        return CultureAudienceDecision("strong", ("strong_family_or_child_signal",))
    if _CULTURE_WEAK.search(text):
        return CultureAudienceDecision("weak", ("generic_experience_signal",))
    return CultureAudienceDecision("rejected", ("no_audience_signal",))


def region_from_parts(area: str, sigungu: str) -> tuple[str, str]:
    """시도명과 시군구명이 따로 오는 출처용 지역 분류."""
    region = area.strip()
    if region not in {"서울", "경기", "인천"}:
        raise ValueError(f"수도권이 아닙니다: {area}")
    return region, sigungu.strip()
