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


@dataclass(frozen=True)
class AudienceDecision:
    grade_tags: frozenset[str]
    confidence: Confidence
    reasons: tuple[str, ...]

    @property
    def publishable(self) -> bool:
        return self.confidence in {"high", "medium"}


# 성인만 대상인 신호. 난임부부 정원 프로그램·숲태교·양육자 교육이 "가족"이라는 낱말
# 하나로 초등 가족행사에 섞여 공개되고 있었다(실측 7건).
_ADULT_ONLY = re.compile(
    r"난임|임산부|숲태교|태교|양육자|보호자교육|성인전용|어르신|노인|중장년|대학생|시니어"
)
# 초등·어린이가 대상임을 직접 말하는 신호
# 유아(5~7세)는 여기 넣지 않는다. 넣으면 "유아 단체 교육 5~7세"까지
# "초등 대상(학년 미상)"이 된다(실측 50건). 유아 행사는 '가족' 표기가 있을 때만
# 가족행사로 통과한다.
_CHILD_SIGNAL = re.compile(r"초등|초등생|초교생|어린이|아동|키즈|소년소녀")
# 학교급이 중·고로 적힌 경우. 초등이 함께 없으면 학년 범위를 초등으로 읽지 않는다.
_SECONDARY_SCHOOL = re.compile(r"중고등|중·고등|중학|중등|고등|고교")
_ELEMENTARY = re.compile(r"초등")
_FAMILY_SIGNAL = re.compile(r"가족|동반")

_GRADE_RANGE = re.compile(r"(\d)\s*(?:~|-|–|—|∼)\s*(\d)\s*학년")
# "6학년~성인"처럼 위쪽이 학년이 아닌 범위
_GRADE_OPEN_RANGE = re.compile(r"(\d)\s*학년\s*(?:~|-|–|—|∼)\s*(?:성인|일반|누구나)")
# "1, 2, 3학년"처럼 쉼표로 나열
_GRADE_LIST = re.compile(r"((?:\d\s*,\s*)+\d)\s*학년")
_GRADE_SINGLE = re.compile(r"(?<![\d~\-–—∼,])\s*(\d)\s*학년")

_LOWER = "lower_elementary"
_UPPER = "upper_elementary"
_ALL = "all_elementary"
_UNSPECIFIED = "elementary_unspecified"


def _tag_for_grades(grades: set[int]) -> str | None:
    if not grades:
        return None
    low = any(g <= 3 for g in grades)
    high = any(g >= 4 for g in grades)
    if low and high:
        return _ALL if min(grades) <= 1 and max(grades) >= 6 else None
    return _LOWER if low else _UPPER


def _grade_tags_from_text(text: str, compact: str) -> tuple[set[str], list[str]]:
    """학년 표기를 태그로 옮긴다. 표기가 여러 형태라 각각 처리한다."""
    tags: set[str] = set()
    reasons: list[str] = []
    if _SECONDARY_SCHOOL.search(compact) and not _ELEMENTARY.search(compact):
        return tags, ["중·고등 대상이라 학년 범위를 읽지 않음"]

    for start_text, end_text in _GRADE_RANGE.findall(text):
        low, high = int(start_text), int(end_text)
        grades = set(range(min(low, high), max(low, high) + 1))
        tag = _tag_for_grades(grades)
        if tag:
            tags.add(tag)
        else:
            # 3~4학년처럼 저·고학년에 걸치면 둘 다 대상이다.
            tags.update({_LOWER, _UPPER})
        reasons.append(f"학년 범위 {low}~{high}")

    for listed in _GRADE_LIST.findall(text):
        grades = {int(n) for n in re.findall(r"\d", listed)}
        tag = _tag_for_grades(grades)
        tags.update({_LOWER, _UPPER} if tag is None else {tag})
        reasons.append(f"학년 나열 {listed}")

    for single in _GRADE_OPEN_RANGE.findall(text):
        tags.add(_LOWER if int(single) <= 3 else _UPPER)
        reasons.append(f"{single}학년 이상")

    if not tags:
        for single in _GRADE_SINGLE.findall(text):
            tags.add(_LOWER if int(single) <= 3 else _UPPER)
            reasons.append(f"단일 학년 {single}")

    if {_LOWER, _UPPER} <= tags:
        # 저·고학년을 모두 포함하지만 "전 학년"이라는 뜻은 아니다. 화면에서는 둘 다 보인다.
        reasons.append("저·고학년 모두 포함")
    return tags, reasons


def classify_audience(text: str) -> AudienceDecision:
    compact = re.sub(r"\s+", "", text)
    child = bool(_CHILD_SIGNAL.search(compact))
    reasons: list[str] = []

    if _ADULT_ONLY.search(compact) and not child:
        return AudienceDecision(frozenset(), "rejected", ("성인 전용 대상 표기",))

    tags, grade_reasons = _grade_tags_from_text(text, compact)
    reasons.extend(grade_reasons)

    if _FAMILY_SIGNAL.search(compact):
        tags.add("family")
        reasons.append("가족 대상 표기")

    if child and not (tags - {"family"}):
        # 초등·어린이라고만 하고 학년을 적지 않은 경우. "초등학생"만으로 전 학년이라
        # 단정하면 5~6학년 전용 프로그램까지 전 학년으로 뭉개진다.
        tags.add(_UNSPECIFIED)
        reasons.append("초등·어린이 대상이나 학년 미상")

    if not tags:
        return AudienceDecision(frozenset(), "rejected", ("초등 가족 대상 근거 없음",))

    if tags - {"family", _UNSPECIFIED}:
        confidence: Confidence = "high"
    elif child or "family" in tags:
        confidence = "medium"
    else:
        confidence = "review"
    return AudienceDecision(frozenset(tags), confidence, tuple(reasons))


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

    if hint and name:
        table = {"서울": _SEOUL_DISTRICTS, "경기": _GYEONGGI_CITIES, "인천": _INCHEON_DISTRICTS}
        if name in table.get(hint, frozenset()):
            return hint, name
        if hint == "인천" and name in _INCHEON_LEGACY:
            # 개편 전 이름이라 새 구를 특정할 수 없다. 시도만 확정한다.
            return "인천", ""

    if name:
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
            return matches[0], name

    if address.strip():
        try:
            return normalize_region(address)
        except ValueError:
            pass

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
_FAMILY_CORE = re.compile(r"어린이|아동|키즈|유아|가족|초등|인형극|동화|그림책|주니어")
# '체험'은 신호가 약하다. 제외어가 없을 때만 인정한다.
_FAMILY_WEAK = re.compile(r"체험")
_NOT_FOR_CHILDREN = re.compile(r"시니어|어르신|노인|성인|중장년|청소년|대학생")
# 분야명 자체가 대상을 말해주는 경우.
_FAMILY_REALM = {"아동/가족"}


def looks_family_friendly(title: str, realm: str = "") -> bool:
    """관람대상 필드가 없는 출처를 제목·분야로 느슨하게 거른다.

    문화포털 API(period2/detail2)에는 관람대상 항목이 아예 없다. 정확한 학년 판정은
    불가능하므로 제목의 어린이·가족 낱말이나 분야명으로만 고른다.

    **분야명(realm)에 일반 낱말을 매칭하면 안 된다.** 문화포털의 분야 하나가
    "교육/체험"이라, 제목과 분야를 이어붙여 '체험'을 찾으면 그 분야 전체가 통과한다.
    실제로 그렇게 걸린 82건 중 59건이 성인 인문학 강좌·요가·단원 모집이었다.
    """
    compact = re.sub(r"\s+", "", title)
    if _FAMILY_CORE.search(compact):
        return True
    if realm.strip() in _FAMILY_REALM:
        return True
    if _NOT_FOR_CHILDREN.search(compact):
        return False
    return bool(_FAMILY_WEAK.search(compact))


def region_from_parts(area: str, sigungu: str) -> tuple[str, str]:
    """시도명과 시군구명이 따로 오는 출처용 지역 분류."""
    region = area.strip()
    if region not in {"서울", "경기", "인천"}:
        raise ValueError(f"수도권이 아닙니다: {area}")
    return region, sigungu.strip()
