from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

from .normalize import GradeTag


class ScheduleKind(StrEnum):
    """일정의 의미. 기간 길이로 추정하지 않고 출처가 알려주는 대로 어댑터가 정한다.

    14일 기준으로 갈랐을 때, 14일짜리 토요일 프로그램은 기간 내내 매일 행사처럼
    표시되고 18일짜리 같은 프로그램은 달력에서 통째로 빠지는 문제가 있었다.
    """

    SINGLE = "single"                      # 하루짜리 행사
    RANGE = "range"                        # 여러 날에 걸친 행사(문화포털 전시·공연)
    RECURRING = "recurring"                # 실제 회차 목록이 있는 반복 일정
    OPERATING_PERIOD = "operating_period"  # 서비스 운영기간(서울 예약 API)
    UNKNOWN = "unknown"                    # 판단할 정보가 부족


# 기존 캐시 DB에 남아 있는 옛 값. 스키마를 바꿔도 캐시가 그대로 복원되므로 변환한다.
_LEGACY_SCHEDULE = {"dated", "period"}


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
    # 자유 문자열이면 오타·미정의 태그가 조용히 공개된다.
    grade_tags: set[GradeTag] = Field(default_factory=set)
    # 출처에 관람대상 항목이 없어 제목·분야로 추정한 건인지. 화면에서 구분해 보여준다.
    audience_inferred: bool = False
    schedule_kind: ScheduleKind = ScheduleKind.UNKNOWN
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

    @model_validator(mode="before")
    @classmethod
    def migrate_legacy_schedule(cls, data: Any) -> Any:
        """캐시 DB에 남은 dated/period를 새 값으로 옮긴다."""
        if not isinstance(data, dict):
            return data
        kind = data.get("schedule_kind")
        if kind not in _LEGACY_SCHEDULE:
            return data
        migrated = dict(data)
        if kind == "period":
            migrated["schedule_kind"] = ScheduleKind.OPERATING_PERIOD
        else:
            start, end = data.get("event_start"), data.get("event_end")
            same_day = bool(start) and bool(end) and str(start)[:10] == str(end)[:10]
            migrated["schedule_kind"] = ScheduleKind.SINGLE if same_day else ScheduleKind.RANGE
        return migrated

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
