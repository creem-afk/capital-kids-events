import pytest

from capital_events.normalize import (
    classify_grade_tags,
    looks_family_friendly,
    normalize_region,
    normalize_title,
    region_from_district,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("초등 1~3학년", {"lower_elementary"}),
        ("초등학교 4-6학년", {"upper_elementary"}),
        ("초등학생 가족", {"all_elementary", "family"}),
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
