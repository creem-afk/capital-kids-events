from pathlib import Path

import httpx
import pytest

from capital_events.sources.base import HttpPolicy, SourceUnavailable
from capital_events.sources.culture import CulturePortalAdapter, _validated_external_url

FIXTURES = Path(__file__).parents[1] / "fixtures"


def _mock_api(respx_mock, adapter):
    respx_mock.get(f"{adapter.endpoint}/period2").mock(
        return_value=httpx.Response(
            200, content=(FIXTURES / "culture_period.xml").read_bytes()
        )
    )
    respx_mock.get(f"{adapter.endpoint}/detail2").mock(
        return_value=httpx.Response(
            200, content=(FIXTURES / "culture_detail.xml").read_bytes()
        )
    )


@pytest.mark.asyncio
async def test_culture_adapter_keeps_only_family_capital_events(respx_mock, now):
    """어린이·가족 낱말이 없는 건과 수도권 밖 건이 새어 나가는 걸 잡는다."""
    adapter = CulturePortalAdapter("test-key", HttpPolicy())
    _mock_api(respx_mock, adapter)

    events = await adapter.collect(now)

    assert len(events) == 1
    event = events[0]
    # 대상 정보 없이 추정한 건이라는 표시가 제목 앞에 붙는다.
    assert event.title.startswith("(추측) ")
    assert event.region == "서울"
    assert event.district == "종로구"
    # 이 API에는 관람대상 필드가 없어서 학년은 판정할 수 없다.
    assert event.grade_tags == {"family"}
    assert event.price_type.value == "free"
    assert event.trust_status.value == "official"
    # 가격·원문 링크·주소는 목록이 아니라 detail2에서 온다.
    assert str(event.source_url).startswith("https://")
    assert event.address.startswith("서울특별시 종로구")


@pytest.mark.asyncio
async def test_culture_adapter_rejects_malformed_xml(respx_mock, now):
    """바뀐 응답을 빈 성공으로 조용히 넘기는 걸 잡는다."""
    adapter = CulturePortalAdapter("test-key", HttpPolicy())
    respx_mock.get(f"{adapter.endpoint}/period2").mock(
        return_value=httpx.Response(200, text="<broken>")
    )
    with pytest.raises(SourceUnavailable, match="culture_invalid_response"):
        await adapter.collect(now)


@pytest.mark.asyncio
async def test_culture_adapter_reports_auth_failure(respx_mock, now):
    """등록되지 않은 키를 성공으로 넘기는 걸 잡는다."""
    adapter = CulturePortalAdapter("test-key", HttpPolicy())
    respx_mock.get(f"{adapter.endpoint}/period2").mock(
        return_value=httpx.Response(
            200,
            text=(
                '<?xml version="1.0" encoding="UTF-8"?><OpenAPI_ServiceResponse>'
                "<cmmMsgHeader><errMsg>SERVICE_KEY_IS_NOT_REGISTERED_ERROR</errMsg>"
                "</cmmMsgHeader></OpenAPI_ServiceResponse>"
            ),
        )
    )
    with pytest.raises(SourceUnavailable, match="culture_auth_error"):
        await adapter.collect(now)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (
            "https://science.seoul.go.kr/read?menuId=14&amp;progMstId=2158",
            "https://science.seoul.go.kr/read?menuId=14&progMstId=2158",
        ),
        ("https://a.kr/x?a=1&amp;amp;b=2", "https://a.kr/x?a=1&b=2"),
        ("https://SECRET:pw@example.com/path", "https://example.com/path"),
    ],
)
def test_official_link_is_decoded_and_stripped(raw, expected):
    """응답이 &amp;로 이중 이스케이프돼 와서 링크 쿼리가 깨졌다(라이브 실측 16건)."""
    assert _validated_external_url(raw) == expected


@pytest.mark.parametrize("raw", ["javascript:alert(1)", "http://a.kr/x", "", "   "])
def test_official_link_rejects_unsafe_scheme(raw):
    with pytest.raises(ValueError):
        _validated_external_url(raw)
