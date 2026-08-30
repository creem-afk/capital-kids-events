from datetime import datetime

import pytest
from pydantic import ValidationError

from capital_events.models import Event, ScheduleKind, TrustStatus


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


def test_schedule_kind_is_not_guessed_from_duration(valid_event):
    """기간 길이로 정하면 14일 토요일 프로그램은 매일 행사가 되고 18일짜리는 사라진다."""
    payload = valid_event.model_dump()
    payload["event_start"] = datetime.fromisoformat("2026-01-02T00:00:00+09:00")
    payload["event_end"] = datetime.fromisoformat("2026-12-31T23:59:59+09:00")
    payload.pop("schedule_kind", None)
    assert Event(**payload).schedule_kind == ScheduleKind.UNKNOWN


@pytest.mark.parametrize(
    ("legacy", "start", "end", "expected"),
    [
        ("period", "2026-01-02", "2026-12-31", ScheduleKind.OPERATING_PERIOD),
        ("dated", "2026-09-01", "2026-09-01", ScheduleKind.SINGLE),
        ("dated", "2026-09-01", "2026-09-03", ScheduleKind.RANGE),
    ],
)
def test_legacy_schedule_values_migrate(valid_event, legacy, start, end, expected):
    """캐시 DB가 복원되면 옛 dated/period 값이 그대로 들어온다."""
    payload = valid_event.model_dump()
    payload["event_start"] = datetime.fromisoformat(f"{start}T10:00:00+09:00")
    payload["event_end"] = datetime.fromisoformat(f"{end}T12:00:00+09:00")
    payload["schedule_kind"] = legacy
    assert Event(**payload).schedule_kind == expected
