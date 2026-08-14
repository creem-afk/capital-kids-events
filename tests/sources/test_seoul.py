import json
from pathlib import Path

import httpx
import pytest

from capital_events.sources.base import HttpPolicy
from capital_events.sources.seoul import SeoulReservationAdapter

FIXTURES = Path(__file__).parents[1] / "fixtures"


@pytest.mark.asyncio
async def test_seoul_adapter_uses_reception_dates(respx_mock, now):
    """Catches confusing the reservation opening time with the event time."""
    adapter = SeoulReservationAdapter("test-key", HttpPolicy())
    payload = json.loads((FIXTURES / "seoul_reservations.json").read_text(encoding="utf-8"))
    respx_mock.get(adapter.endpoint).mock(return_value=httpx.Response(200, json=payload))

    event = (await adapter.collect(now))[0]

    assert event.booking_open.isoformat() == "2026-08-17T09:00:00+09:00"
    assert event.event_start.isoformat() == "2026-09-05T10:00:00+09:00"
    assert str(event.booking_url).startswith("https://yeyak.seoul.go.kr/")
    assert event.grade_tags == {"lower_elementary"}


@pytest.mark.asyncio
async def test_seoul_adapter_rejects_api_error(respx_mock, now):
    """Catches publishing an empty feed when Seoul reports an API-key error."""
    adapter = SeoulReservationAdapter("test-key", HttpPolicy())
    respx_mock.get(adapter.endpoint).mock(
        return_value=httpx.Response(
            200,
            json={"RESULT": {"CODE": "ERROR-301", "MESSAGE": "인증키 오류"}},
        )
    )
    with pytest.raises(ValueError, match="인증키 오류"):
        await adapter.collect(now)

