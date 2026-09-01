import json
from datetime import timedelta

import httpx
import pytest

from capital_events.export import UnsafeExportDrop, export_public_feed
from capital_events.pipeline import PipelineSettings, _safe_error, run_pipeline
from capital_events.sources.base import HttpPolicy, SourceUnavailable, _safe_url
from capital_events.sources.seoul import SeoulReservationAdapter


def test_export_writes_public_feed_atomically(repository, valid_event, tmp_path, now):
    """Catches exporting internal payloads or incomplete feed metadata."""
    repository.upsert_events([valid_event])
    output = tmp_path / "nested" / "events.json"
    result = export_public_feed(repository, output, now)

    payload = json.loads(output.read_text(encoding="utf-8"))
    assert result.event_count == 1
    assert payload["generated_at"] == "2026-08-14T05:30:00+09:00"
    assert payload["event_count"] == 1
    assert payload["events"][0]["id"] == valid_event.id
    assert "source_payload" not in payload["events"][0]
    assert not output.with_suffix(".json.tmp").exists()


def test_export_rejects_fifty_percent_drop(repository_with_nine_events, tmp_path, now):
    """Catches replacing a healthy site with a suspiciously small partial collection."""
    repository_with_nine_events.record_export(count=20, generated_at=now - timedelta(days=1))
    output = tmp_path / "events.json"
    with pytest.raises(UnsafeExportDrop):
        export_public_feed(repository_with_nine_events, output, now)
    assert not output.exists()


def test_small_initial_feeds_are_not_blocked(repository, valid_event, tmp_path, now):
    """Catches the safety guard preventing a legitimate first small release."""
    repository.upsert_events([valid_event])
    repository.record_export(count=5, generated_at=now - timedelta(days=1))
    result = export_public_feed(repository, tmp_path / "events.json", now)
    assert result.event_count == 1


@pytest.mark.asyncio
async def test_public_feed_never_leaks_api_key(tmp_path, now):
    """서울 키는 URL 경로에 있다. 출처가 죽으면 그 URL이 오류 문자열 -> last_error ->
    공개 피드로 흘러가던 경로를 잡는다."""
    fake_key = "FAKE-SEOUL-KEY-9999"
    adapter = SeoulReservationAdapter(fake_key, HttpPolicy(retry_count=0, timeout_seconds=1))
    adapter.endpoint = adapter.endpoint.replace("openapi.seoul.go.kr:8088", "127.0.0.1:9")

    settings = PipelineSettings(
        root=tmp_path,
        db_path=tmp_path / "t.db",
        output_path=tmp_path / "events.json",
    )
    await run_pipeline(settings, [adapter], now)

    published = (tmp_path / "events.json").read_text(encoding="utf-8")
    assert fake_key not in published
    assert "last_error" not in published


def test_http_policy_error_hides_path_and_query():
    """오류 메시지가 스킴·호스트까지만 남기는지 확인한다."""
    assert _safe_url("http://openapi.seoul.go.kr:8088/SECRET/json/X/1/1/") == (
        "http://openapi.seoul.go.kr:8088"
    )
    assert _safe_url("https://apis.data.go.kr/B553457/cultureinfo/period2?serviceKey=SECRET") == (
        "https://apis.data.go.kr"
    )


def test_safe_url_strips_credentials_and_path():
    """서울 키는 경로에, 문화포털 키는 쿼리에 있다. 둘 다 남으면 안 된다."""
    assert _safe_url("http://openapi.seoul.go.kr:8088/SECRET/json/X/1/1/") == (
        "http://openapi.seoul.go.kr:8088"
    )
    assert _safe_url("https://user:pw@apis.data.go.kr/x?serviceKey=SECRET") == (
        "https://apis.data.go.kr"
    )


@pytest.mark.asyncio
async def test_failed_request_does_not_carry_key_in_cause(respx_mock):
    """httpx 원본 예외가 __cause__에 남으면 전체 URL(=키)이 따라온다."""
    key = "FAKE-SEOUL-KEY-9999"
    url = f"http://openapi.seoul.go.kr:8088/{key}/json/X/1/1/"
    respx_mock.get(url).mock(side_effect=httpx.ConnectError("boom"))

    policy = HttpPolicy(retry_count=0, timeout_seconds=1)
    with pytest.raises(SourceUnavailable) as caught:
        await policy.get(url)

    assert key not in str(caught.value)
    assert key not in repr(caught.value)
    assert caught.value.__cause__ is None


@pytest.mark.asyncio
async def test_redirect_is_not_followed(respx_mock):
    """키가 경로에 있는 요청이 리디렉션을 따라가면 다른 호스트로 키가 샌다."""
    url = "http://openapi.seoul.go.kr:8088/SECRET/json/X/1/1/"
    respx_mock.get(url).mock(
        return_value=httpx.Response(302, headers={"Location": "https://evil.example/x"})
    )
    policy = HttpPolicy(retry_count=0, follow_redirects=False)
    with pytest.raises(SourceUnavailable, match="redirect_rejected"):
        await policy.get(url)


def test_stored_error_is_a_safe_code():
    """DB에는 코드형 식별자만 남긴다. 예외 원문에는 전체 URL(=키)이 들어 있다."""
    key = "FAKE-SEOUL-KEY-9999"
    noisy = SourceUnavailable(f"출처에 접속할 수 없습니다: http://h:8088/{key}/json/")
    assert _safe_error(noisy) == "SourceUnavailable"
    assert _safe_error(SourceUnavailable("seoul_api_error:info-100")) == "seoul_api_error:info-100"


def test_sanitize_clears_previously_stored_errors(repository):
    """예전 코드가 저장해 둔 오류 원문을 지운다."""
    repository.connection.execute(
        "INSERT OR REPLACE INTO source_health(source_key, consecutive_failures, last_error)"
        " VALUES ('seoul-reservation', 1, 'http://h:8088/SECRET/json/')"
    )
    repository.connection.commit()

    repository.sanitize_stored_errors()

    stored = repository.connection.execute("SELECT last_error FROM source_health").fetchone()[0]
    assert "SECRET" not in (stored or "")
