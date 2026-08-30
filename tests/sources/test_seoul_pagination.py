"""서울 페이지네이션 방어. 부분 결과를 정상 결과처럼 돌려주면 급감 가드가 조용히 어긋난다."""
import httpx
import pytest

from capital_events.sources.base import HttpPolicy, SourceUnavailable
from capital_events.sources.seoul import PAGE_SIZE, SeoulReservationAdapter

SERVICE = "ListPublicReservationCulture"


def _page(total: int, ids: list[str]) -> dict:
    return {
        SERVICE: {
            "list_total_count": total,
            "RESULT": {"CODE": "INFO-000"},
            "row": [{"SVCID": i} for i in ids],
        }
    }


def _adapter() -> SeoulReservationAdapter:
    return SeoulReservationAdapter("test-key", HttpPolicy(retry_count=0))


async def _fetch(respx_mock, pages: list[object]) -> list[dict]:
    adapter = _adapter()
    responses = [
        httpx.Response(200, json=body) if isinstance(body, dict) else body for body in pages
    ]
    respx_mock.get(url__startswith="http://openapi.seoul.go.kr:8088/").mock(
        side_effect=responses
    )
    return await adapter._fetch_rows()


@pytest.mark.asyncio
@pytest.mark.parametrize("total", [1, PAGE_SIZE])
async def test_single_page_totals(respx_mock, total):
    rows = await _fetch(respx_mock, [_page(total, [str(n) for n in range(total)])])
    assert len(rows) == total


@pytest.mark.asyncio
async def test_reads_second_page(respx_mock):
    """1,000건 고정이라 뒤의 92건을 버리던 문제."""
    first = _page(PAGE_SIZE + 1, [str(n) for n in range(PAGE_SIZE)])
    second = _page(PAGE_SIZE + 1, ["last"])
    rows = await _fetch(respx_mock, [first, second])
    assert len(rows) == PAGE_SIZE + 1


@pytest.mark.asyncio
async def test_rejects_early_empty_page(respx_mock):
    first = _page(PAGE_SIZE + 1, [str(n) for n in range(PAGE_SIZE)])
    with pytest.raises(SourceUnavailable, match="seoul_page_size_mismatch"):
        await _fetch(respx_mock, [first, _page(PAGE_SIZE + 1, [])])


@pytest.mark.asyncio
async def test_rejects_repeated_page(respx_mock):
    first = _page(PAGE_SIZE + 1, [str(n) for n in range(PAGE_SIZE)])
    with pytest.raises(SourceUnavailable, match="seoul_(page_size_mismatch|duplicate_source_id)"):
        await _fetch(respx_mock, [first, _page(PAGE_SIZE + 1, ["0"])])


@pytest.mark.asyncio
async def test_rejects_bad_row_shape(respx_mock):
    body = {SERVICE: {"list_total_count": 1, "RESULT": {"CODE": "INFO-000"}, "row": "nope"}}
    with pytest.raises(ValueError, match="목록이 아닙니다"):
        await _fetch(respx_mock, [httpx.Response(200, json=body)])


@pytest.mark.asyncio
async def test_rejects_missing_total(respx_mock):
    body = {SERVICE: {"RESULT": {"CODE": "INFO-000"}, "row": []}}
    with pytest.raises(ValueError, match="list_total_count"):
        await _fetch(respx_mock, [httpx.Response(200, json=body)])


@pytest.mark.asyncio
async def test_rejects_total_count_change_mid_fetch(respx_mock):
    """수집 도중 총건수가 바뀌면 어느 페이지가 유효한지 알 수 없다."""
    first = _page(PAGE_SIZE + 1, [str(n) for n in range(PAGE_SIZE)])
    second = _page(PAGE_SIZE + 9, ["last"])
    with pytest.raises(SourceUnavailable, match="seoul_total_count_changed"):
        await _fetch(respx_mock, [first, second])


@pytest.mark.asyncio
async def test_rejects_blank_source_id(respx_mock):
    """SVCID가 비면 중복 판정도 정리도 할 수 없다."""
    with pytest.raises(SourceUnavailable, match="seoul_missing_source_id"):
        await _fetch(respx_mock, [_page(1, [""])])


@pytest.mark.asyncio
async def test_zero_total_is_an_empty_success(respx_mock):
    """정상적인 빈 결과. 급감 가드가 이후 삭제를 막는다."""
    assert await _fetch(respx_mock, [_page(0, [])]) == []
