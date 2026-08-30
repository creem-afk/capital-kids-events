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
    event = {
        "id": "seoul:1",
        "source_key": "seoul-reservation",
        "region": "서울",
        "schedule_kind": "single",
        "source_url": "https://example.org/a?x=1&y=2",
        "booking_url": None,
    }
    event.update(overrides)
    return event


def _feed(events, **overrides):
    payload = {
        "generated_at": "2026-08-30T11:00:00+09:00",
        "event_count": len(events),
        "source_health": [{"source_key": "seoul-reservation", "consecutive_failures": 0}],
        "events": events,
    }
    payload.update(overrides)
    return payload


def test_valid_feed_passes(tmp_path):
    assert check_feed(_write(tmp_path, _feed([_event()])), now=NOW) == []


def test_detects_count_mismatch(tmp_path):
    path = _write(tmp_path, _feed([_event()], event_count=99))
    assert any("event_count" in p for p in check_feed(path, now=NOW))


def test_detects_last_error_leak(tmp_path):
    """last_error에는 요청 URL(=키)이 들어갈 수 있다."""
    payload = _feed([_event()])
    payload["source_health"][0]["last_error"] = "boom"
    assert any("last_error" in p for p in check_feed(_write(tmp_path, payload), now=NOW))


def test_detects_demo_data_in_production(tmp_path):
    path = _write(tmp_path, _feed([_event(source_key="demo")]))
    assert any("데모" in p for p in check_feed(path, now=NOW))
    assert check_feed(path, now=NOW, allow_demo=True) == []


@pytest.mark.parametrize(
    ("field", "value", "needle"),
    [
        ("region", "부산", "수도권"),
        ("schedule_kind", "dated", "일정 종류"),
        ("source_url", "https://a.kr/x?a=1&amp;b=2", "이스케이프"),
    ],
)
def test_detects_bad_event_fields(tmp_path, field, value, needle):
    path = _write(tmp_path, _feed([_event(**{field: value})]))
    assert any(needle in p for p in check_feed(path, now=NOW))


def test_detects_stale_feed(tmp_path):
    path = _write(tmp_path, _feed([_event()], generated_at="2026-08-01T00:00:00+09:00"))
    assert any("오래" in p for p in check_feed(path, now=NOW))
