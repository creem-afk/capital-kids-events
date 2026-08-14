from datetime import datetime

import pytest


@pytest.fixture
def valid_event():
    from capital_events.models import Event, TrustStatus

    return Event(
        id="museum:science-1",
        title="과학 체험 교실",
        summary="초등학생이 참여하는 과학 실험",
        category="science",
        region="서울",
        district="용산구",
        venue="국립박물관",
        address="서울특별시 용산구",
        grade_tags={"all_elementary"},
        event_start=datetime.fromisoformat("2026-09-01T10:00:00+09:00"),
        event_end=datetime.fromisoformat("2026-09-01T12:00:00+09:00"),
        booking_open=datetime.fromisoformat("2026-08-17T09:00:00+09:00"),
        booking_close=datetime.fromisoformat("2026-08-31T18:00:00+09:00"),
        source_name="국립박물관",
        source_url="https://example.org/event/1",
        booking_url="https://example.org/book/1",
        source_key="museum",
        trust_status=TrustStatus.OFFICIAL,
        last_checked_at=datetime.fromisoformat("2026-08-14T05:30:00+09:00"),
        source_payload={"raw": "not public"},
    )


@pytest.fixture
def official_event(valid_event):
    from capital_events.models import TrustStatus

    return valid_event.model_copy(
        update={
            "id": "official:science-1",
            "summary": "공식 기관이 제공한 상세 설명",
            "organizer": "국립박물관",
            "source_name": "국립박물관 공식 홈페이지",
            "source_key": "official-museum",
            "trust_status": TrustStatus.OFFICIAL,
        }
    )


@pytest.fixture
def booking_event(valid_event):
    from capital_events.models import Event, PriceType, TrustStatus

    payload = valid_event.model_dump()
    payload.update(
        {
            "id": "booking:science-1",
            "summary": "예약처의 짧은 설명",
            "organizer": "국립박물관",
            "source_name": "공식 예약처",
            "source_key": "booking-provider",
            "trust_status": TrustStatus.BOOKING_VERIFIED,
            "booking_url": "https://booking.example.org/science-1",
            "price_type": PriceType.PAID,
            "price_text": "5,000원",
            "capacity": 20,
        }
    )
    return Event.model_validate(payload)


@pytest.fixture
def repository(tmp_path):
    from capital_events.repository import EventRepository

    repo = EventRepository(tmp_path / "events.db")
    yield repo
    repo.close()


@pytest.fixture
def now():
    return datetime.fromisoformat("2026-08-14T05:30:00+09:00")


@pytest.fixture
def repository_with_nine_events(repository, valid_event, now):
    events = [
        valid_event.model_copy(
            update={
                "id": f"museum:event-{index}",
                "title": f"과학 체험 {index}",
                "last_checked_at": now,
            }
        )
        for index in range(9)
    ]
    repository.upsert_events(events)
    return repository
