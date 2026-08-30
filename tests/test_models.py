from datetime import datetime

import pytest
from pydantic import ValidationError

from capital_events.models import Event, TrustStatus


def test_event_allows_booking_open_after_event_start():
    """상시 운영 프로그램은 접수가 서비스 개시일보다 늦게 열린다(서울 공공서비스예약 실데이터)."""
    event = Event(
        id="source:1",
        title="과학 체험",
        category="science",
        region="서울",
        district="용산구",
        venue="박물관",
        event_start=datetime.fromisoformat("2026-09-01T10:00:00+09:00"),
        event_end=datetime.fromisoformat("2026-12-01T12:00:00+09:00"),
        booking_open=datetime.fromisoformat("2026-09-02T09:00:00+09:00"),
        booking_close=datetime.fromisoformat("2026-11-30T09:00:00+09:00"),
        source_name="기관",
        source_url="https://example.org/event/1",
        source_key="source",
        trust_status=TrustStatus.OFFICIAL,
        last_checked_at=datetime.fromisoformat("2026-08-14T05:30:00+09:00"),
    )
    assert event.booking_open > event.event_start


def test_event_rejects_booking_close_before_open():
    """예약 마감이 시작보다 앞서는 건 여전히 불가능한 창이다."""
    with pytest.raises(ValidationError):
        Event(
            id="source:1",
            title="과학 체험",
            category="science",
            region="서울",
            district="용산구",
            venue="박물관",
            event_start=datetime.fromisoformat("2026-09-01T10:00:00+09:00"),
            event_end=datetime.fromisoformat("2026-09-01T12:00:00+09:00"),
            booking_open=datetime.fromisoformat("2026-08-20T09:00:00+09:00"),
            booking_close=datetime.fromisoformat("2026-08-19T09:00:00+09:00"),
            source_name="기관",
            source_url="https://example.org/event/1",
            source_key="source",
            trust_status=TrustStatus.OFFICIAL,
            last_checked_at=datetime.fromisoformat("2026-08-14T05:30:00+09:00"),
        )


def test_event_rejects_naive_datetime(valid_event):
    """Catches silently treating timezone-free timestamps as Korean time."""
    payload = valid_event.model_dump()
    payload["event_start"] = valid_event.event_start.replace(tzinfo=None)
    with pytest.raises(ValidationError):
        Event(**payload)


def test_event_rejects_non_capital_region(valid_event):
    """Catches leaking events outside Seoul, Gyeonggi, and Incheon."""
    with pytest.raises(ValidationError):
        Event(**valid_event.model_copy(update={"region": "부산"}).model_dump())


def test_public_dict_omits_internal_fields(valid_event):
    """Catches exposing raw source content in the public website feed."""
    result = valid_event.public_dict()
    assert "source_payload" not in result
    assert result["trust_status"] == "official"
    assert result["event_start"] == "2026-09-01T10:00:00+09:00"


def test_schedule_kind_marks_long_running_programs(valid_event):
    """연중 상설전시의 운영 시작일을 '행사일'로 다루면 그날 열리는 걸로 오해한다."""
    payload = valid_event.model_dump()
    payload["event_start"] = datetime.fromisoformat("2026-01-02T00:00:00+09:00")
    payload["event_end"] = datetime.fromisoformat("2026-12-31T23:59:59+09:00")
    assert Event(**payload).schedule_kind == "period"


def test_schedule_kind_defaults_to_dated(valid_event):
    """이틀짜리 행사는 그대로 개별 회차로 본다."""
    payload = valid_event.model_dump()
    payload["event_start"] = datetime.fromisoformat("2026-09-01T10:00:00+09:00")
    payload["event_end"] = datetime.fromisoformat("2026-09-02T12:00:00+09:00")
    assert Event(**payload).schedule_kind == "dated"
