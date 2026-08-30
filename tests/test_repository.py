from datetime import timedelta

from capital_events.models import TrustStatus


def test_three_failures_hide_source(repository, valid_event, now):
    """Catches publishing records from a source that repeatedly stopped updating."""
    repository.upsert_events([valid_event])
    for _ in range(3):
        repository.record_source_failure(valid_event.source_key, now)
    assert repository.visible_events(now) == []


def test_two_failures_keep_last_known_event(repository, valid_event, now):
    """Catches deleting useful last-known data after a transient source outage."""
    repository.upsert_events([valid_event])
    repository.record_source_failure(valid_event.source_key, now)
    repository.record_source_failure(valid_event.source_key, now)
    assert [event.id for event in repository.visible_events(now)] == [valid_event.id]


def test_success_resets_consecutive_failures(repository, valid_event, now):
    """Catches leaving a recovered source hidden after a successful collection."""
    repository.upsert_events([valid_event])
    for _ in range(3):
        repository.record_source_failure(valid_event.source_key, now)
    repository.record_source_success(valid_event.source_key, now, item_count=1)
    assert [event.id for event in repository.visible_events(now)] == [valid_event.id]


def test_needs_review_and_old_events_are_hidden(repository, valid_event, now):
    """Catches exposing unverified or long-ended records in the public feed."""
    review = valid_event.model_copy(
        update={"id": "review:1", "trust_status": TrustStatus.NEEDS_REVIEW}
    )
    old = valid_event.model_copy(
        update={
            "id": "old:1",
            "event_start": now - timedelta(days=9, hours=2),
            "event_end": now - timedelta(days=9),
            "booking_open": now - timedelta(days=30),
            "booking_close": now - timedelta(days=10),
        }
    )
    repository.upsert_events([review, old])
    assert repository.visible_events(now) == []


def test_upsert_updates_changed_event(repository, valid_event, now):
    """Catches retaining stale price details after an official update."""
    repository.upsert_events([valid_event])
    repository.upsert_events([valid_event.model_copy(update={"price_text": "3,000원"})])
    visible = repository.visible_events(now)
    assert visible[0].price_text == "3,000원"



def test_prune_removes_events_missing_from_a_successful_source(repository, valid_event):
    """출처에서 내려간 행사가 영원히 남던 문제(실측: API 357건인데 DB 375건)."""
    stale = valid_event.model_copy(update={"id": "seoul:gone"})
    kept = valid_event.model_copy(update={"id": "seoul:kept"})
    repository.upsert_events([stale, kept])

    removed = repository.prune_missing_events(valid_event.source_key, ["seoul:kept"])

    assert removed == 1
    remaining = {event.id for event in repository.visible_events(valid_event.last_checked_at)}
    assert "seoul:gone" not in remaining
    assert "seoul:kept" in remaining


def test_prune_leaves_other_sources_untouched(repository, valid_event):
    """한 출처를 정리하다 다른 출처 데이터를 지우면 안 된다."""
    seoul = valid_event.model_copy(update={"id": "seoul:1"})
    culture = valid_event.model_copy(update={"id": "culture:1", "source_key": "culture-portal"})
    repository.upsert_events([seoul, culture])

    repository.prune_missing_events(valid_event.source_key, [])

    remaining = {event.id for event in repository.visible_events(valid_event.last_checked_at)}
    assert remaining == {"culture:1"}
