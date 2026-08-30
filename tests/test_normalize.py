import pytest

from capital_events.normalize import (
    classify_grade_tags,
    normalize_region,
    normalize_title,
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
