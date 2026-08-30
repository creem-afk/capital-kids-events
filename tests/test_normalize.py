import pytest

from capital_events.normalize import (
    RegionResolutionError,
    classify_audience,
    classify_grade_tags,
    looks_family_friendly,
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
        ("어린이 동반 가족", {"elementary_unspecified", "family"}),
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


def test_family_filter_ignores_realm_keywords():
    """분야명 '교육/체험' 때문에 그 분야 전체가 통과하던 걸 잡는다."""
    assert not looks_family_friendly("쿠바 살사 워크숍", "교육/체험")
    assert not looks_family_friendly("성인을 위한 밀도있는 과학교실", "교육/체험")
    assert not looks_family_friendly("생애주기 프로그램(중장년) 어른을 위한 말 공부", "교육/체험")


def test_family_filter_keeps_explicit_signals():
    """제목에 대상이 분명한 건과 아동/가족 분야는 통과한다."""
    assert looks_family_friendly("키즈 마티네 콘서트", "음악/콘서트")
    assert looks_family_friendly("[초등 학급단체] 코드명 괴도", "교육/체험")
    assert looks_family_friendly("연희 도깨비", "아동/가족")


def test_family_filter_accepts_weak_experience_signal():
    """대상이 안 적힌 체험교육은 느슨하게 통과시킨다(오탐 감수)."""
    assert looks_family_friendly("국립기상박물관 9월 체험교육 프로그램", "교육/체험")


def test_grade_tags_reject_secondary_school_ranges():
    """'중고등 1~3학년'이 초등 저학년으로 분류되던 걸 잡는다."""
    assert classify_grade_tags("[송파책박물관][중고등 1~3학년 학급]") == set()
    assert classify_grade_tags("중학교 1~3학년") == set()
    assert classify_grade_tags("고등 1~3학년") == set()


def test_grade_tags_keep_elementary_ranges():
    """초등이 함께 적히면 학년 범위를 그대로 읽는다."""
    assert classify_grade_tags("초등 1~3학년") == {"lower_elementary"}
    assert classify_grade_tags("초등 4~6학년") == {"upper_elementary"}
    assert classify_grade_tags("초등 1~6학년") == {"all_elementary"}
    assert classify_grade_tags("초등·중등 1~3학년") == {"lower_elementary"}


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
def test_incheon_legacy_names_do_not_pin_a_district(legacy):
    """개편 전 이름으로는 새 구를 특정할 수 없다. 시도만 확정하고 구는 비운다."""
    assert resolve_region(legacy, region_hint="인천") == ("인천", "")


def test_resolve_region_never_guesses_seoul():
    """서울 출처라고 아무거나 서울로 단정하면 '서울 · 과천시'가 된다."""
    assert resolve_region("과천시", region_hint="서울") == ("경기", "과천시")
    with pytest.raises(RegionResolutionError):
        resolve_region("", region_hint="서울", address="중부공원여가센터")
    with pytest.raises(RegionResolutionError):
        resolve_region("상주시", region_hint="서울")


def test_resolve_region_falls_back_to_address():
    assert resolve_region("", region_hint="서울", address="서울특별시 중구 세종대로") == ("서울", "중구")
