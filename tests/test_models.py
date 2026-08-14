from datetime import datetime

import pytest
from pydantic import ValidationError

from capital_events.models import Event, TrustStatus


def test_event_rejects_booking_after_event():
    """Catches accepting an impossible reservation window after the event."""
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
            booking_open=datetime.fromisoformat("2026-09-02T09:00:00+09:00"),
            source_name="기관",
            source_url="https://example.org/event/1",
            source_key="source",
            trust_status=TrustStatus.OFFICIAL,
            last_checked_at=datetime.fromisoformat("2026-08-14T05:30:00+09:00"),
        )


def test_event_rejects_naive_datetime(valid_event):
    """Catches silently treating timezone-free timestamps as Korean time."""
    with pytest.raises(ValidationError):
        valid_event.model_copy(update={"event_start": datetime(2026, 9, 1, 10)}).__class__(
            **valid_event.model_copy(
                update={"event_start": datetime(2026, 9, 1, 10)}
            ).model_dump()
        )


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
