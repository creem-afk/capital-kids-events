import pytest

from capital_events.normalize import (
    RegionResolutionError,
    classify_audience,
    classify_culture_audience,
    classify_grade_tags,
    normalize_region,
    normalize_title,
    region_from_district,
    resolve_region,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("초등 1~3학년", {"lower_elementary"}),
        ("초등학교 4-6학년", {"upper_elementary"}),
        # "초등학생"이라고만 하면 학년을 모르는 것이다. 전 학년으로 단정하면
        # 5~6학년 전용 프로그램까지 같은 태그가 된다.
        ("초등학생 가족", {"elementary_unspecified", "family"}),
        ("어린이 동반 가족", {"family"}),
    ],
)
def test_classifies_elementary_grade_ranges(text, expected):
    """Catches dropping explicit elementary grade or family targeting."""
    assert classify_grade_tags(text) == expected


def test_normalizes_title_for_duplicate_matching():
    """Catches sales labels and years preventing duplicate recognition."""
    assert normalize_title("[무료] 2026 과학 체험!") == "과학 체험"


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("서울특별시 용산구 서빙고로 137", ("서울", "용산구")),
        ("경기도 과천시 상하벌로 110", ("경기", "과천시")),
        ("인천광역시 부평구 산곡동", ("인천", "부평구")),
    ],
)
def test_normalizes_capital_area_region(address, expected):
    """Catches losing district information used by the region filter."""
    assert normalize_region(address) == expected


def test_rejects_non_capital_region():
    """Catches assigning an unsupported region to the public feed."""
    with pytest.raises(ValueError, match="수도권"):
        normalize_region("부산광역시 해운대구")



def test_normalize_title_drops_inferred_marker():
    """(추측) 접두어가 중복 제거 키를 갈라놓는 걸 잡는다."""
    assert normalize_title("(추측) 어린이 인형극") == normalize_title("어린이 인형극")


@pytest.mark.parametrize(
    "title",
    ["쿠바 살사 워크숍", "성인을 위한 밀도있는 과학교실", "생애주기 프로그램(중장년) 어른을 위한 말 공부"],
)
def test_culture_realm_keywords_do_not_publish(title):
    """분야명이 "교육/체험"이라 분야 전체가 통과하던 걸 잡는다."""
    assert not classify_culture_audience(title, "교육/체험").publishable


@pytest.mark.parametrize(
    ("title", "realm"),
    [("키즈 마티네 콘서트", "음악/콘서트"), ("[초등 학급단체] 코드명 괴도", "교육/체험"), ("연희 도깨비", "아동/가족")],
)
def test_culture_strong_signals_publish(title, realm):
    decision = classify_culture_audience(title, realm)
    assert decision.strength == "strong"
    assert decision.publishable


def test_culture_weak_signal_is_not_auto_published():
    """'체험'만 있는 건은 대상 근거가 약하다. 정확도를 수집량보다 우선한다."""
    decision = classify_culture_audience("국립기상박물관 9월 체험교육 프로그램", "교육/체험")
    assert decision.strength == "weak"
    assert not decision.publishable


def test_region_conflict_between_hint_and_address_fails():
    """개편 전 인천 중구를 서울 중구로 읽으면 안 된다."""
    with pytest.raises(RegionResolutionError):
        resolve_region("중구", address="인천광역시 중구 신포로")


def test_region_from_address_when_district_blank():
    assert resolve_region("", region_hint="인천", address="인천광역시 제물포구 신포로 1") == (
        "인천",
        "제물포구",
    )


def test_same_name_district_with_explicit_hint():
    assert resolve_region("중구", region_hint="서울") == ("서울", "중구")


def test_region_from_district_maps_outside_seoul():
    """서울 출처가 과천시 행사를 '서울 · 과천시'로 표시하던 걸 잡는다."""
    assert region_from_district("종로구") == ("서울", "종로구")
    assert region_from_district("과천시") == ("경기", "과천시")
    assert region_from_district("부평구") == ("인천", "부평구")
    with pytest.raises(ValueError):
        region_from_district("상주시")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("초등학생 5~6학년", {"upper_elementary"}),
        ("초등학교 3~4학년", {"lower_elementary", "upper_elementary"}),
        ("초등학교 1, 2, 3학년", {"lower_elementary"}),
        ("초등 1~6학년", {"all_elementary"}),
        ("초등 6학년~성인", {"upper_elementary"}),
    ],
)
def test_audience_keeps_grade_detail(text, expected):
    """'초등학생'이라는 낱말 하나로 5~6학년 전용까지 전 학년으로 뭉개지던 걸 잡는다."""
    assert set(classify_audience(text).grade_tags) == expected


@pytest.mark.parametrize("text", ["초등생 이상", "초교생 대상", "유아(만5세이상), 초등학생"])
def test_audience_marks_unknown_grade(text):
    """학년을 안 적은 초등 행사를 전 학년으로 단정하지 않는다."""
    decision = classify_audience(text)
    assert "elementary_unspecified" in decision.grade_tags
    assert decision.publishable


@pytest.mark.parametrize(
    "text",
    [
        "우장산 녹색복지센터 헤아림, 토닥정원애 들다 (난임부부)",
        "숲태교, 기다림",
        "[양육자] <ON가족 행복 키움소> 양육자 교육",
        "서울둘레길 15코스 정원처방(청년,청소년,어르신 및 가족 누구나)",
        "중고등 1~3학년 학급",
    ],
)
def test_audience_rejects_adult_only(text):
    """'가족'이라는 낱말 하나로 성인 전용 프로그램이 공개되던 걸 잡는다(실측 7건)."""
    decision = classify_audience(text)
    assert not decision.publishable
    assert decision.grade_tags == frozenset()


INCHEON_2026 = [
    "제물포구", "영종구", "미추홀구", "연수구", "남동구", "부평구",
    "계양구", "서해구", "검단구", "강화군", "옹진군",
]


@pytest.mark.parametrize("district", INCHEON_2026)
def test_incheon_2026_districts(district):
    """2026-07-01 인천형 행정체제 개편(중구+동구→제물포구, 서구→서해구+검단구)."""
    assert resolve_region(district)[0] == "인천"


@pytest.mark.parametrize("legacy", ["중구", "동구", "서구"])
def test_incheon_legacy_names_are_rejected(legacy):
    """개편 전 이름으로는 새 구를 특정할 수 없다. 구가 빈 채로 공개하지 않는다."""
    with pytest.raises(RegionResolutionError):
        resolve_region(legacy, region_hint="인천")


def test_resolve_region_never_guesses_seoul():
    """서울 출처라고 아무거나 서울로 단정하면 '서울 · 과천시'가 된다."""
    assert resolve_region("과천시", region_hint="서울") == ("경기", "과천시")
    with pytest.raises(RegionResolutionError):
        resolve_region("", region_hint="서울", address="중부공원여가센터")
    with pytest.raises(RegionResolutionError):
        resolve_region("상주시", region_hint="서울")


def test_resolve_region_falls_back_to_address():
    assert resolve_region("", region_hint="서울", address="서울특별시 중구 세종대로") == ("서울", "중구")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("초등 고학년 대상", {"upper_elementary"}),
        ("초등 저학년 대상", {"lower_elementary"}),
        ("초등 전 학년", {"all_elementary"}),
        ("초등고학년", {"upper_elementary"}),
        # 하나가 걸렸다고 나머지를 건너뛰면 6학년이 사라진다.
        ("초등 1~3학년 및 6학년", {"lower_elementary", "upper_elementary"}),
        ("초등 고학년~성인", {"upper_elementary"}),
    ],
)
def test_grade_word_expressions(text, expected):
    """숫자 없는 학년대 표현을 빠뜨려 '초등 고학년'이 학년 미상이 되던 회귀를 잡는다."""
    decision = classify_audience(text)
    assert expected <= set(decision.grade_tags)
    assert decision.publishable


@pytest.mark.parametrize(
    "text",
    [
        "(도봉구) 발바닥공원 힐링센터 원예치유프로그램(성인)",
        "(도봉구) 발바닥공원 힐링센터 평일프로그램(성인)",
        "영등포구보건소 보육교사 심폐소생술 교육(법정의무교육)",
        "(성인) 가족 프로그램",
        "어린이집 보육교사 법정의무교육",
        "고등 1~3학년",
    ],
)
def test_adult_and_staff_programs_are_not_publishable(text):
    """실제 라이브에 새어 나갔던 성인·보육교사 프로그램."""
    assert not classify_audience(text).publishable


@pytest.mark.parametrize(
    "text",
    [
        "유치원 및 어린이집 단체 5~7세",
        "유아 6~7세 미취학 프로그램",
        "한강 생태 유아 놀이 프로그램 모집",
        "[노원구, 노원골 유아숲체험원] 시설체험",
    ],
)
def test_preschool_only_is_not_published_as_elementary(text):
    """유아 전용을 초등 행사로 공개하지 않는다. 태그는 preschool로 남긴다."""
    decision = classify_audience(text)
    assert not decision.publishable
    assert "preschool" in decision.grade_tags
    assert not (decision.grade_tags & {"lower_elementary", "upper_elementary", "all_elementary"})
