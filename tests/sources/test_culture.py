from pathlib import Path

import httpx
import pytest

from capital_events.sources.base import HttpPolicy
from capital_events.sources.culture import CulturePortalAdapter

FIXTURES = Path(__file__).parents[1] / "fixtures"


@pytest.mark.asyncio
async def test_culture_adapter_maps_only_elementary_event(respx_mock, now):
    """Catches publishing adult-only records or losing official event fields."""
    adapter = CulturePortalAdapter("test-key", HttpPolicy())
    respx_mock.get(adapter.endpoint).mock(
        return_value=httpx.Response(
            200,
            content=(FIXTURES / "culture_period.xml").read_bytes(),
        )
    )

    events = await adapter.collect(now)

    assert len(events) == 1
    assert events[0].region == "서울"
    assert events[0].district == "용산구"
    assert events[0].grade_tags == {"all_elementary", "family"}
    assert events[0].price_type.value == "free"
    assert events[0].trust_status.value == "official"


@pytest.mark.asyncio
async def test_culture_adapter_rejects_malformed_xml(respx_mock, now):
    """Catches silently treating a changed API response as an empty success."""
    adapter = CulturePortalAdapter("test-key", HttpPolicy())
    respx_mock.get(adapter.endpoint).mock(return_value=httpx.Response(200, text="<broken>"))
    with pytest.raises(ValueError, match="XML"):
        await adapter.collect(now)

