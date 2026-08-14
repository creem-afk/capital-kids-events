from __future__ import annotations

from datetime import date, datetime, time
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

from ..models import Event, PriceType, SourceKind, TrustStatus
from ..normalize import classify_grade_tags, normalize_region
from .base import HttpPolicy, SourceUnavailable

KST = ZoneInfo("Asia/Seoul")


class CulturePortalAdapter:
    name = "문화포털"
    source_key = "culture-portal"
    endpoint = "https://apis.data.go.kr/B553457/cultureinfo/period2"

    def __init__(self, api_key: str, http_policy: HttpPolicy) -> None:
        if not api_key.strip():
            raise SourceUnavailable("문화포털 API 키가 없습니다")
        self.api_key = api_key
        self.http_policy = http_policy

    async def collect(self, now: datetime) -> list[Event]:
        response = await self.http_policy.get(
            self.endpoint,
            params={
                "serviceKey": self.api_key,
                "from": now.date().isoformat().replace("-", ""),
                "to": now.replace(year=now.year + 1).date().isoformat().replace("-", ""),
                "numOfRows": 1000,
                "pageNo": 1,
            },
        )
        try:
            root = ElementTree.fromstring(response.content)
        except ElementTree.ParseError as exc:
            raise ValueError("문화 API XML 응답을 해석할 수 없습니다") from exc

        events: list[Event] = []
        for item in root.findall(".//item"):
            target = _text(item, "target")
            tags = classify_grade_tags(f"{_text(item, 'title')} {target}")
            if not tags:
                continue
            try:
                region, district = normalize_region(_text(item, "area"))
                start_date = _parse_compact_date(_text(item, "startDate"))
                end_date = _parse_compact_date(_text(item, "endDate"))
            except (ValueError, TypeError):
                continue

            price_text = _text(item, "price")
            events.append(
                Event(
                    id=f"culture:{_text(item, 'seq')}",
                    title=_text(item, "title"),
                    summary=target,
                    category=_text(item, "realmName") or "culture",
                    region=region,
                    district=district,
                    venue=_text(item, "place"),
                    address=_text(item, "area"),
                    grade_tags=tags,
                    event_start=datetime.combine(start_date, time.min, KST),
                    event_end=datetime.combine(end_date, time(23, 59, 59), KST),
                    price_type=_price_type(price_text),
                    price_text=price_text,
                    organizer=_text(item, "organizer"),
                    source_name=self.name,
                    source_url=_text(item, "url"),
                    source_key=self.source_key,
                    source_kind=SourceKind.PUBLIC_API,
                    trust_status=TrustStatus.OFFICIAL,
                    last_checked_at=now,
                )
            )
        return events


def _text(item: ElementTree.Element, tag: str) -> str:
    value = item.findtext(tag)
    return "" if value is None else value.strip()


def _price_type(text: str) -> PriceType:
    if "무료" in text:
        return PriceType.FREE
    if any(character.isdigit() for character in text):
        return PriceType.PAID
    return PriceType.UNKNOWN


def _parse_compact_date(value: str) -> date:
    if len(value) != 8 or not value.isdigit():
        raise ValueError("날짜는 YYYYMMDD 형식이어야 합니다")
    return date.fromisoformat(f"{value[:4]}-{value[4:6]}-{value[6:]}")
