"""피드 계약 검사. 테스트는 코드를, 이 검사는 실제 산출물을 본다."""
import json
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from capital_events.feed_check import check_feed

KST = ZoneInfo("Asia/Seoul")
NOW = datetime.fromisoformat("2026-08-30T12:00:00+09:00")


def _write(tmp_path, payload):
    path = tmp_path / "events.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return path


def _event(**overrides):
    """Event 모델을 통과하는 최소 행. feed_check가 모델로 다시 검증하기 때문이다."""
    event = {
        "id": "seoul:1",
        "title": "과학 체험",
        "region": "서울",
        "district": "종로구",
        "grade_tags": ["family"],
        "event_start": "2026-09-01T10:00:00+09:00",
        "event_end": "2026-09-01T12:00:00+09:00",
        "schedule_kind": "single",
        "source_name": "서울시 공공서비스예약",
        "source_url": "https://example.org/a?x=1&y=2",
        "booking_url": None,
        "source_key": "seoul-reservation",
        "trust_status": "official",
        "last_checked_at": "2026-08-30T11:00:00+09:00",
    }
    event.update(overrides)
    return event


def _feed(events, **overrides):
    payload = {
        "generated_at": "2026-08-30T11:00:00+09:00",
        "event_count": len(events),
        "source_health": [
            {"source_key": "seoul-reservation", "consecutive_failures": 0, "last_item_count": 1},
            {"source_key": "culture-portal", "consecutive_failures": 0, "last_item_count": 1},
        ],
        "events": events,
    }
    payload.update(overrides)
    return payload


def test_valid_feed_passes(tmp_path):
    assert check_feed(_write(tmp_path, _feed([_event()])), now=NOW)[0] == []


def test_detects_count_mismatch(tmp_path):
    path = _write(tmp_path, _feed([_event()], event_count=99))
    assert any("event_count_mismatch" in p for p in check_feed(path, now=NOW)[0])


def test_detects_last_error_leak(tmp_path):
    """last_error에는 요청 URL(=키)이 들어갈 수 있다."""
    payload = _feed([_event()])
    payload["source_health"][0]["last_error"] = "boom"
    assert any("last_error" in p for p in check_feed(_write(tmp_path, payload), now=NOW)[0])


def test_detects_demo_data_in_production(tmp_path):
    path = _write(tmp_path, _feed([_event(source_key="demo")]))
    assert any("demo_data_in_production" in p for p in check_feed(path, now=NOW)[0])
    assert check_feed(path, now=NOW, allow_demo=True)[0] == []


@pytest.mark.parametrize(
    ("field", "value", "needle"),
    [
        ("region", "부산", "invalid_event"),
        ("schedule_kind", "weekly", "invalid_event"),
        ("source_url", "https://a.kr/x?a=1&amp;b=2", "escaped_url"),
    ],
)
def test_detects_bad_event_fields(tmp_path, field, value, needle):
    path = _write(tmp_path, _feed([_event(**{field: value})]))
    assert any(needle in p for p in check_feed(path, now=NOW)[0])


def test_detects_stale_feed(tmp_path):
    path = _write(tmp_path, _feed([_event()], generated_at="2026-08-01T00:00:00+09:00"))
    assert any("feed_is_stale" in p for p in check_feed(path, now=NOW)[0])


@pytest.mark.parametrize(
    ("name", "mutate", "needle"),
    [
        ("중복 ID", lambda d: d["events"].append(dict(d["events"][0])), "duplicate_event_ids"),
        ("잘못된 태그", lambda d: d["events"][0].update(grade_tags=["banana"]), "invalid_event"),
        ("HTTP URL", lambda d: d["events"][0].update(source_url="http://a.kr/x"), "non_https_url"),
        (
            "지역 모순",
            lambda d: d["events"][0].update(region="인천", district="강남구"),
            "region_district_mismatch",
        ),
        ("공란 district", lambda d: d["events"][0].update(district=""), "region_district_mismatch"),
        (
            "미래 생성시각",
            lambda d: d.update(generated_at="2099-01-01T00:00:00+09:00"),
            "generated_at_is_in_future",
        ),
        (
            "회차 없는 recurring",
            lambda d: d["events"][0].update(schedule_kind="recurring", sessions=[]),
            "recurring_without_sessions",
        ),
        (
            "필수 출처 누락",
            lambda d: d["source_health"].pop(),
            "missing_source_health",
        ),
    ],
)
def test_detects_tampered_feed(tmp_path, name, mutate, needle):
    """계약 위반이 조용히 게시되는 걸 막는 마지막 관문."""
    payload = _feed([_event()])
    payload["event_count"] = 1
    mutate(payload)
    payload["event_count"] = len(payload["events"])
    assert any(needle in problem for problem in check_feed(_write(tmp_path, payload), now=NOW)[0])


def test_single_source_failure_does_not_block_deploy(tmp_path):
    """한 출처가 하루 실패했다고 배포를 막으면 안 된다. 3회 연속이 진짜 문제다."""
    payload = _feed([_event()])
    payload["source_health"][1].update(consecutive_failures=1, last_item_count=0)
    assert check_feed(_write(tmp_path, payload), now=NOW)[0] == []


def test_repeated_source_failure_warns_without_blocking(tmp_path):
    """출처가 죽은 건 알려야 하지만, 그걸로 멀쩡한 다른 출처의 갱신까지 막으면 안 된다."""
    payload = _feed([_event()])
    payload["source_health"][1].update(consecutive_failures=3, last_item_count=0)
    problems, warnings = check_feed(_write(tmp_path, payload), now=NOW)
    assert problems == []
    assert any("source_failing_repeatedly" in w for w in warnings)
