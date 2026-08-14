from capital_events.dedupe import dedupe_key, merge_events


def test_duplicate_key_ignores_sales_labels(official_event, booking_event):
    """Catches failing to merge the same event across official and booking sources."""
    booking_event = booking_event.model_copy(update={"title": "[유료] 2026 과학 체험 교실"})
    assert dedupe_key(official_event) == dedupe_key(booking_event)


def test_official_source_wins_conflicting_summary(official_event, booking_event):
    """Catches a lower-trust booking summary replacing official event details."""
    merged = merge_events([booking_event, official_event])
    assert merged.summary == official_event.summary
    assert str(merged.booking_url) == "https://booking.example.org/science-1"
    assert merged.price_text == "5,000원"
    assert merged.capacity == 20


def test_merge_marks_conflicting_dates_for_review(official_event, booking_event):
    """Catches silently publishing sources that disagree on the event date."""
    booking_event = booking_event.model_copy(
        update={
            "event_start": booking_event.event_start.replace(day=2),
            "event_end": booking_event.event_end.replace(day=2),
        }
    )
    merged = merge_events([official_event, booking_event])
    assert merged.trust_status.value == "needs_review"
