from __future__ import annotations

import html
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from pydantic import ValidationError

from ..models import BookingStatus, Event, PriceType, SourceKind, TrustStatus
from ..normalize import classify_audience, resolve_region
from .base import HttpPolicy, SourceUnavailable

KST = ZoneInfo("Asia/Seoul")

SERVICE = "ListPublicReservationCulture"
PAGE_SIZE = 1000


class SeoulReservationAdapter:
    name = "서울시 공공서비스예약"
    source_key = "seoul-reservation"

    def __init__(self, api_key: str, http_policy: HttpPolicy) -> None:
        if not api_key.strip():
            raise SourceUnavailable("서울시 Open API 키가 없습니다")
        # openapi.seoul.go.kr는 8088 포트에서 https를 받지 않는다(실측: 연결 실패).
        self._base = f"http://openapi.seoul.go.kr:8088/{api_key}/json/{SERVICE}"
        self.endpoint = f"{self._base}/1/{PAGE_SIZE}/"
        self.http_policy = http_policy
        self.rejected: list[tuple[str, str]] = []

    async def collect(self, now: datetime) -> list[Event]:
        events: list[Event] = []
        self.rejected: list[tuple[str, str]] = []
        for row in await self._fetch_rows():
            source_id = str(row.get("SVCID", "?"))
            target = str(row.get("USETGTINFO", ""))
            decision = classify_audience(f"{row.get('SVCNM', '')} {target}")
            if not decision.publishable:
                # 조용히 버리면 왜 빠졌는지 알 수 없다. 사유를 남긴다.
                self.rejected.append((source_id, decision.reasons[0] if decision.reasons else "대상 불명"))
                continue
            try:
                events.append(self._build_event(row, target, set(decision.grade_tags), now))
            except (KeyError, ValueError, ValidationError) as exc:
                # 한 건이 깨졌다고 나머지 수백 건을 버리지 않는다.
                self.rejected.append((source_id, f"{type(exc).__name__}"))
                continue
        return events

    async def _fetch_rows(self) -> list[dict[str, object]]:
        """1회 최대 1,000건이라 총건수(list_total_count)까지 페이지를 넘긴다."""
        rows: list[dict[str, object]] = []
        start = 1
        while True:
            root = await self._get(f"{self._base}/{start}/{start + PAGE_SIZE - 1}/")
            batch = root.get("row", [])
            rows.extend(batch)
            total = int(root.get("list_total_count", 0) or 0)
            if not batch or len(rows) >= total:
                return rows
            start += PAGE_SIZE

    async def _get(self, url: str) -> dict[str, object]:
        response = await self.http_policy.get(url)
        try:
            payload = response.json()
        except ValueError as exc:
            # 인증키가 틀리면 /json/ 경로여도 XML <RESULT>를 돌려준다.
            raise ValueError(_auth_error_message(response.text)) from exc
        root = payload.get(SERVICE)
        if root is None:
            error = payload.get("RESULT", {})
            raise ValueError(error.get("MESSAGE", "서울시 API 응답 형식이 변경되었습니다"))
        result = root.get("RESULT", {})
        if result.get("CODE") not in {None, "INFO-000"}:
            raise ValueError(result.get("MESSAGE", "서울시 API 오류"))
        return root

    def _build_event(
        self,
        row: dict[str, object],
        target: str,
        tags: set[str],
        now: datetime,
    ) -> Event:
        event_start = _parse_seoul_datetime(str(row["SVCOPNBGNDT"]))
        event_end = _parse_seoul_datetime(str(row["SVCOPNENDDT"]))
        booking_open = _parse_seoul_datetime(str(row["RCPTBGNDT"]))
        booking_close = _parse_seoul_datetime(str(row["RCPTENDDT"]))
        price_text = str(row.get("PAYATNM", ""))
        url = str(row["SVCURL"])
        # AREANM에 과천시 같은 서울 밖 값이 오고(실측 16건), 아예 비어 있기도 하다(19건).
        # 서울시 출처이므로 서울을 힌트로 주되, 확정할 수 없으면 서울로 단정하지 않는다.
        region, district = resolve_region(
            str(row.get("AREANM", "")),
            region_hint="서울",
            address=str(row.get("PLACENM", "")),
        )
        return Event(
            id=f"seoul:{row['SVCID']}",
            title=str(row["SVCNM"]),
            summary=_clean_summary(str(row.get("DTLCONT", ""))),
            category=str(row.get("MINCLASSNM", "culture")),
            region=region,
            district=district,
            venue=str(row.get("PLACENM", "")),
            address=f"{region} {district}".strip(),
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


# DTLCONT는 실데이터 377건 중 366건이 아래 구조로 온다. 나머지 11건은 빈 문자열이다.
#   1. 공공시설 예약서비스 이용시 필수 준수사항 ... 2. 시설예약 ... 3. 상세내용 <실제 내용>
# 앞의 공통 안내문을 그대로 두면 모든 카드가 같은 약관으로 시작한다.
_DETAIL_MARKER = "3. 상세내용"
_HTML_TAG = re.compile(r"<[^>]+>")
_SUMMARY_MAX = 300


def _clean_summary(text: str) -> str:
    _, marker, body = text.partition(_DETAIL_MARKER)
    value = body if marker else text
    value = html.unescape(html.unescape(value))
    value = _HTML_TAG.sub(" ", value)
    value = re.sub(r"\s+", " ", value)
    # 태그를 공백으로 바꾸면 "찾아라 !", "( 전 학년 ) 과" 같은 구두점 주변 공백이 남는다.
    value = re.sub(r"\s+([),.!?;:%\]])", r"\1", value)
    value = re.sub(r"([(\[])\s+", r"\1", value)
    return value.strip()[:_SUMMARY_MAX]


def _auth_error_message(body: str) -> str:
    match = re.search(r"<MESSAGE>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</MESSAGE>", body, re.DOTALL)
    if match:
        return match.group(1).strip()
    return "서울시 API가 JSON이 아닌 응답을 반환했습니다"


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

