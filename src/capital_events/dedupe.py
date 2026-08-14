from __future__ import annotations

import hashlib
from collections.abc import Iterable

from .models import Event, PriceType, TrustStatus
from .normalize import normalize_title


_TRUST_PRIORITY = {
    TrustStatus.NEEDS_REVIEW: 0,
    TrustStatus.BOOKING_VERIFIED: 1,
    TrustStatus.OFFICIAL: 2,
}


def dedupe_key(event: Event) -> str:
    parts = (
        normalize_title(event.title),
        normalize_title(event.venue),
        event.event_start.date().isoformat(),
        normalize_title(event.organizer),
    )
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:24]


def merge_events(events: Iterable[Event]) -> Event:
    candidates = list(events)
    if not candidates:
        raise ValueError("at least one event is required")

    candidates.sort(key=lambda event: _TRUST_PRIORITY[event.trust_status], reverse=True)
    primary = candidates[0]
    updates: dict[str, object] = {}

    if any(
        event.event_start != primary.event_start or event.event_end != primary.event_end
        for event in candidates[1:]
    ):
        updates["trust_status"] = TrustStatus.NEEDS_REVIEW

    booking_sources = [
        event for event in candidates if event.trust_status is TrustStatus.BOOKING_VERIFIED
    ]
    if booking_sources:
        booking = booking_sources[0]
        if booking.booking_url is not None:
            updates["booking_url"] = booking.booking_url
        if booking.booking_open is not None:
            updates["booking_open"] = booking.booking_open
        if booking.booking_close is not None:
            updates["booking_close"] = booking.booking_close
        updates["booking_status"] = booking.booking_status
        if booking.price_type is not PriceType.UNKNOWN:
            updates["price_type"] = booking.price_type
            updates["price_text"] = booking.price_text
        if booking.capacity is not None:
            updates["capacity"] = booking.capacity
        if booking.first_come is not None:
            updates["first_come"] = booking.first_come

    updates["grade_tags"] = set().union(*(event.grade_tags for event in candidates))
    updates["last_checked_at"] = max(event.last_checked_at for event in candidates)
    return primary.model_copy(update=updates)
