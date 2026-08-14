from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from ..models import BookingStatus, Event, PriceType, SourceKind, TrustStatus
from ..normalize import classify_grade_tags
from .base import HttpPolicy, SourceUnavailable

KST = ZoneInfo("Asia/Seoul")


class SeoulReservationAdapter:
    name = "서울시 공공서비스예약"
    source_key = "seoul-reservation"

    def __init__(self, api_key: str, http_policy: HttpPolicy) -> None:
        if not api_key.strip():
            raise SourceUnavailable("서울시 Open API 키가 없습니다")
        self.endpoint = (
            "https://openapi.seoul.go.kr:8088/"
            f"{api_key}/json/ListPublicReservationCulture/1/1000/"
        )
        self.http_policy = http_policy

    async def collect(self, now: datetime) -> list[Event]:
        response = await self.http_policy.get(self.endpoint)
        payload = response.json()
        root = payload.get("ListPublicReservationCulture")
        if root is None:
            error = payload.get("RESULT", {})
            raise ValueError(error.get("MESSAGE", "서울시 API 응답 형식이 변경되었습니다"))
        result = root.get("RESULT", {})
        if result.get("CODE") not in {None, "INFO-000"}:
            raise ValueError(result.get("MESSAGE", "서울시 API 오류"))

        events: list[Event] = []
        for row in root.get("row", []):
            target = str(row.get("USETGTINFO", ""))
            tags = classify_grade_tags(f"{row.get('SVCNM', '')} {target}")
            if not tags:
                continue
            event_start = _parse_seoul_datetime(str(row["SVCOPNBGNDT"]))
            event_end = _parse_seoul_datetime(str(row["SVCOPNENDDT"]))
            booking_open = _parse_seoul_datetime(str(row["RCPTBGNDT"]))
            booking_close = _parse_seoul_datetime(str(row["RCPTENDDT"]))
            price_text = str(row.get("PAYATNM", ""))
            url = str(row["SVCURL"])
            events.append(
                Event(
                    id=f"seoul:{row['SVCID']}",
                    title=str(row["SVCNM"]),
                    summary=str(row.get("DTLCONT", "")),
                    category=str(row.get("MINCLASSNM", "culture")),
                    region="서울",
                    district=str(row.get("AREANM", "")),
                    venue=str(row.get("PLACENM", "")),
                    address=f"서울특별시 {row.get('AREANM', '')}",
                    grade_tags=tags,
                    event_start=event_start,
                    event_end=event_end,
                    booking_open=booking_open,
                    booking_close=booking_close,
                    booking_status=_booking_status(now, booking_open, booking_close),
                    price_type=PriceType.FREE if "무료" in price_text else PriceType.PAID,
                    price_text=price_text,
                    organizer="서울특별시",
                    source_name=self.name,
                    source_url=url,
                    booking_url=url,
                    source_key=self.source_key,
                    source_kind=SourceKind.PUBLIC_API,
                    trust_status=TrustStatus.OFFICIAL,
                    last_checked_at=now,
                )
            )
        return events


def _parse_seoul_datetime(value: str) -> datetime:
    normalized = value.strip().split(".", maxsplit=1)[0]
    parsed = datetime.fromisoformat(normalized)
    return parsed.replace(tzinfo=KST)


def _booking_status(now: datetime, opening: datetime, closing: datetime) -> BookingStatus:
    if now < opening:
        return BookingStatus.UPCOMING
    if now > closing:
        return BookingStatus.CLOSED
    if (closing - now).days < 7:
        return BookingStatus.CLOSING_SOON
    return BookingStatus.OPEN

