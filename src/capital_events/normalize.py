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


# "1~3학년"만 보고 초등으로 단정하면 중·고등 학급 대상 행사가 저학년으로 분류된다.
# 실제로 "[송파책박물관][중고등 1~3학년 학급]"이 lower_elementary로 들어왔다.
_SECONDARY_SCHOOL = re.compile(r"중고등|중·고등|중학|중등|고등|고교")
_ELEMENTARY = re.compile(r"초등")
_GRADE_RANGE = re.compile(r"(\d)\s*(?:~|-|–|—|∼)\s*(\d)\s*학년")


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

    # 학교급이 중·고로 적혀 있으면 학년 범위를 초등으로 읽지 않는다.
    # 초등이 함께 적힌 경우("초등·중등 1~3학년")는 초등도 대상이므로 그대로 본다.
    read_grade_range = not _SECONDARY_SCHOOL.search(compact) or bool(_ELEMENTARY.search(compact))
    if read_grade_range:
        for start_text, end_text in _GRADE_RANGE.findall(text):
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


# 서울 공공서비스예약의 AREANM은 서울 자치구만 오지 않는다. 실측(2026-08-30)에서
# 과천시 16건, 상주시 1건이 나왔다. region을 "서울"로 고정하면 "서울 · 과천시" 같은
# 모순이 생기고, 수도권 밖 행사가 서울로 섞인다.
_SEOUL_DISTRICTS = frozenset(
    ["종로구", "중구", "용산구", "성동구", "광진구", "동대문구", "중랑구", "성북구", "강북구", "도봉구", "노원구", "은평구", "서대문구", "마포구", "양천구", "강서구", "구로구", "금천구", "영등포구", "동작구", "관악구", "서초구", "강남구", "송파구", "강동구"]
)
_INCHEON_DISTRICTS = frozenset(
    ["중구", "동구", "미추홀구", "연수구", "남동구", "부평구", "계양구", "서구", "강화군", "옹진군"]
)
_GYEONGGI_CITIES = frozenset(
    ["수원시", "성남시", "의정부시", "안양시", "부천시", "광명시", "평택시", "동두천시", "안산시", "고양시", "과천시", "구리시", "남양주시", "오산시", "시흥시", "군포시", "의왕시", "하남시", "용인시", "파주시", "이천시", "안성시", "김포시", "화성시", "광주시", "양주시", "포천시", "여주시", "연천군", "가평군", "양평군"]
)


def region_from_district(name: str) -> tuple[str, str]:
    """시군구 이름만 주어졌을 때 수도권 시도를 정한다.

    서울과 인천에 같은 이름의 구가 있어(중구·동구·서구) 서울을 먼저 본다. 서울시가
    운영하는 출처라 서울 자치구일 가능성이 압도적으로 높다.
    """
    district = name.strip()
    if district in _SEOUL_DISTRICTS:
        return "서울", district
    if district in _GYEONGGI_CITIES:
        return "경기", district
    if district in _INCHEON_DISTRICTS:
        return "인천", district
    raise ValueError(f"수도권 시군구가 아닙니다: {name}")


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
