from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator


class TrustStatus(StrEnum):
    OFFICIAL = "official"
    BOOKING_VERIFIED = "booking_verified"
    NEEDS_REVIEW = "needs_review"


class BookingStatus(StrEnum):
    UPCOMING = "upcoming"
    OPEN = "open"
    CLOSING_SOON = "closing_soon"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class PriceType(StrEnum):
    FREE = "free"
    PAID = "paid"
    UNKNOWN = "unknown"


class SourceKind(StrEnum):
    PUBLIC_API = "public_api"
    OFFICIAL_PAGE = "official_page"
    BOOKING_PAGE = "booking_page"
    DEMO = "demo"


class EventSession(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start: datetime
    end: datetime | None = None
    capacity: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_session(self) -> EventSession:
        _require_timezone(self.start, "session start")
        if self.end is not None:
            _require_timezone(self.end, "session end")
            if self.end < self.start:
                raise ValueError("session end must not precede start")
        return self


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    summary: str = ""
    category: str = "other"
    region: Literal["서울", "경기", "인천"]
    district: str = ""
    venue: str = ""
    address: str = ""
    latitude: float | None = None
    longitude: float | None = None
    age_min: int | None = Field(default=None, ge=0)
    age_max: int | None = Field(default=None, ge=0)
    grade_tags: set[str] = Field(default_factory=set)
    event_start: datetime
    event_end: datetime
    sessions: list[EventSession] = Field(default_factory=list)
    booking_open: datetime | None = None
    booking_close: datetime | None = None
    booking_status: BookingStatus = BookingStatus.UPCOMING
    price_type: PriceType = PriceType.UNKNOWN
    price_text: str = ""
    capacity: int | None = Field(default=None, ge=0)
    first_come: bool | None = None
    organizer: str = ""
    source_name: str = Field(min_length=1)
    source_url: HttpUrl
    booking_url: HttpUrl | None = None
    source_key: str = Field(min_length=1)
    source_kind: SourceKind = SourceKind.OFFICIAL_PAGE
    trust_status: TrustStatus
    first_seen_at: datetime | None = None
    last_checked_at: datetime
    last_changed_at: datetime | None = None
    image_url: HttpUrl | None = None
    image_approved: bool = False
    source_payload: dict[str, Any] = Field(default_factory=dict, exclude=True)
    internal_failure_count: int = Field(default=0, ge=0, exclude=True)

    @model_validator(mode="after")
    def validate_event(self) -> Event:
        for name in (
            "event_start",
            "event_end",
            "booking_open",
            "booking_close",
            "first_seen_at",
            "last_checked_at",
            "last_changed_at",
        ):
            value = getattr(self, name)
            if value is not None:
                _require_timezone(value, name)

        if self.event_end < self.event_start:
            raise ValueError("event_end must not precede event_start")
        if self.booking_open is not None and self.booking_open > self.event_start:
            raise ValueError("booking_open must not follow event_start")
        if (
            self.booking_open is not None
            and self.booking_close is not None
            and self.booking_close < self.booking_open
        ):
            raise ValueError("booking_close must not precede booking_open")
        if self.age_min is not None and self.age_max is not None and self.age_max < self.age_min:
            raise ValueError("age_max must not be less than age_min")
        return self

    def public_dict(self) -> dict[str, object]:
        return self.model_dump(
            mode="json",
            exclude={"source_payload", "internal_failure_count"},
        )


class SourceRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_key: str = Field(min_length=1)
    started_at: datetime
    finished_at: datetime
    succeeded: bool
    item_count: int = Field(default=0, ge=0)
    error: str = ""

    @model_validator(mode="after")
    def validate_run(self) -> SourceRun:
        _require_timezone(self.started_at, "started_at")
        _require_timezone(self.finished_at, "finished_at")
        if self.finished_at < self.started_at:
            raise ValueError("finished_at must not precede started_at")
        return self


def _require_timezone(value: datetime, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must include a timezone offset")
