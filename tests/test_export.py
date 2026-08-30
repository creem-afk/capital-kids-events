import json
from datetime import timedelta

import pytest

from capital_events.export import UnsafeExportDrop, export_public_feed
from capital_events.pipeline import PipelineSettings, run_pipeline
from capital_events.sources.base import HttpPolicy, _safe_url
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
