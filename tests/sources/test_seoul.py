import json
from pathlib import Path

import httpx
import pytest

from capital_events.sources.base import HttpPolicy, SourceUnavailable
from capital_events.sources.seoul import SeoulReservationAdapter, _clean_summary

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
    with pytest.raises(SourceUnavailable, match="seoul_"):
        await adapter.collect(now)



def test_seoul_summary_drops_boilerplate_and_entities():
    """모든 카드가 같은 이용약관으로 시작하고 &nbsp;가 그대로 보이던 걸 잡는다."""
    raw = (
        "1. 공공시설 예약서비스 이용시 필수 준수사항 모든 서비스의 이용은 담당 기관의 "
        "규정에 따릅니다. 2. 시설예약 비회원일 경우에는 3. 상세내용 "
        "<p>초등학생<span>(</span>전 학년<span>)</span> 대상</p>&nbsp;체험입니다&rarr;끝 !"
    )
    summary = _clean_summary(raw)

    assert "공공시설 예약서비스" not in summary
    assert "&nbsp;" not in summary and "&rarr;" not in summary
    assert "<" not in summary
    assert summary.startswith("초등학생 (전 학년) 대상")
    assert summary.endswith("체험입니다→끝!")


def test_seoul_summary_keeps_text_without_boilerplate():
    """구조가 다른 건까지 통째로 날리지 않는지 확인한다."""
    assert _clean_summary("짧은 안내문입니다.") == "짧은 안내문입니다."
    assert _clean_summary("") == ""


def test_seoul_summary_is_truncated():
    """23,000자짜리 원문이 카드에 통째로 렌더링되던 걸 잡는다."""
    assert len(_clean_summary("가" * 5000)) == 300
