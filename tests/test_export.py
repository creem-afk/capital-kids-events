import json
from datetime import timedelta

import pytest

from capital_events.export import UnsafeExportDrop, export_public_feed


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
