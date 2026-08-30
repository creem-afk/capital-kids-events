from __future__ import annotations

import html
from datetime import date, datetime, time
from urllib.parse import urlsplit, urlunsplit
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

from ..models import Event, PriceType, ScheduleKind, SourceKind, TrustStatus
from ..normalize import classify_culture_audience, region_from_parts
from .base import HttpPolicy, SourceUnavailable

KST = ZoneInfo("Asia/Seoul")

# period2 한 번에 받을 수 있는 최대치. 기본값은 10이라 반드시 지정해야 한다.
PAGE_SIZE = 100
# 개발계정 일일 트래픽은 1,000건이다. 목록 12회 + 상세 N회가 이 안에 들어와야 한다.
MAX_DETAIL_CALLS = 300


class CulturePortalAdapter:
    """문화포털(한눈에보는문화정보조회서비스).

    이 API에는 관람대상 필드가 없다(period2·detail2 모두). 그래서 학년 태그를 만들 수
    없고, 제목·분야만으로 어린이·가족 행사를 느슨하게 고른 뒤 `family` 태그만 붙인다.
    목록(period2)에는 가격·상세주소·원문 링크가 없어서, 통과한 건에 한해 detail2를
    한 번씩 더 부른다.
    """

    name = "문화포털"
    source_key = "culture-portal"
    endpoint = "https://apis.data.go.kr/B553457/cultureinfo"

    def __init__(self, api_key: str, http_policy: HttpPolicy) -> None:
        if not api_key.strip():
            raise SourceUnavailable("문화포털 API 키가 없습니다")
        self.api_key = api_key
        self.http_policy = http_policy
        self.rejected: list[tuple[str, str]] = []

    async def collect(self, now: datetime) -> list[Event]:
        self.rejected: list[tuple[str, str]] = []
        candidates = []
        for item in await self._fetch_period(now):
            decision = classify_culture_audience(
                _clean(_text(item, "title")), _text(item, "realmName")
            )
            if decision.publishable:
                candidates.append(item)
            else:
                # weak(체험·교육 같은 일반 낱말만 있는 건)는 자동 공개하지 않는다.
                self.rejected.append((_text(item, "seq"), decision.strength))

        events: list[Event] = []
        for item in candidates[:MAX_DETAIL_CALLS]:
            try:
                events.append(await self._build_event(item, now))
            except (ValueError, TypeError, KeyError):
                # 수도권 밖이거나 날짜·링크가 깨진 건은 건너뛴다.
                continue
        return events

    async def _fetch_period(self, now: datetime) -> list[ElementTree.Element]:
        start = now.date()
        end = now.replace(year=now.year + 1).date()
        items: list[ElementTree.Element] = []
        page = 1
        while True:
            root = await self._get(
                "period2",
                {
                    "from": start.isoformat().replace("-", ""),
                    "to": end.isoformat().replace("-", ""),
                    "numOfrows": PAGE_SIZE,
                    "PageNo": page,
                },
            )
            batch = root.findall(".//item")
            items.extend(batch)
            total = int(root.findtext(".//totalCount") or 0)
            if not batch or len(items) >= total:
                return items
            page += 1

    async def _build_event(self, item: ElementTree.Element, now: datetime) -> Event:
        region, district = region_from_parts(_text(item, "area"), _text(item, "sigungu"))
        start_date = _parse_compact_date(_text(item, "startDate"))
        end_date = _parse_compact_date(_text(item, "endDate"))

        seq = _text(item, "seq")
        detail = await self._get("detail2", {"seq": seq})
        node = detail.find(".//item")
        if node is None:
            raise ValueError(f"상세 정보를 받지 못했습니다: {seq}")

        url = _validated_external_url(_text(node, "url"))
        price_text = _text(node, "price")

        return Event(
            id=f"culture:{seq}",
            # 관람대상 필드가 없어 제목·분야로 추정한 건이라는 걸 화면에서 바로 알아야 한다.
            title=f'(추측) {_clean(_text(item, "title"))}',
            summary=_clean(_text(node, "contents1"))[:300],
            category=_text(item, "realmName") or "culture",
            region=region,
            district=district,
            venue=_text(item, "place"),
            address=_text(node, "placeAddr"),
            grade_tags={"family"},
            schedule_kind=(
                ScheduleKind.SINGLE if start_date == end_date else ScheduleKind.RANGE
            ),
            audience_inferred=True,
            event_start=datetime.combine(start_date, time.min, KST),
            event_end=datetime.combine(end_date, time(23, 59, 59), KST),
            price_type=_price_type(price_text),
            price_text=_clean(price_text),
            source_name=self.name,
            source_url=url,
            source_key=self.source_key,
            source_kind=SourceKind.PUBLIC_API,
            trust_status=TrustStatus.OFFICIAL,
            last_checked_at=now,
        )

    async def _get(self, operation: str, params: dict[str, object]) -> ElementTree.Element:
        response = await self.http_policy.get(
            f"{self.endpoint}/{operation}",
            params={"serviceKey": self.api_key, **params},
        )
        try:
            root = ElementTree.fromstring(response.content)
        except ElementTree.ParseError as exc:
            raise ValueError("문화 API XML 응답을 해석할 수 없습니다") from exc
        code = root.findtext(".//resultCode")
        if code is not None and code.strip() not in {"00", "0"}:
            message = (root.findtext(".//resultMsg") or "").strip()
            raise ValueError(f"문화 API 오류({code.strip()}): {message}")
        auth_error = root.findtext(".//errMsg")
        if auth_error:
            raise ValueError(f"문화 API 인증 오류: {auth_error.strip()}")
        return root


def _text(item: ElementTree.Element, tag: str) -> str:
    value = item.findtext(tag)
    return "" if value is None else value.strip()


def _validated_external_url(value: str) -> str:
    """공식 링크. 응답이 &amp;로 이중 이스케이프돼 와서 쿼리가 깨진다(실측 16건)."""
    cleaned = html.unescape(html.unescape(value)).strip()
    parsed = urlsplit(cleaned)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError(f"공식 링크는 HTTPS URL이어야 합니다: {parsed.scheme or '없음'}")
    authority = parsed.hostname
    if parsed.port:
        authority = f"{authority}:{parsed.port}"
    # 자격증명(user:pass@)과 fragment는 버린다.
    return urlunsplit(("https", authority, parsed.path, parsed.query, ""))


def _clean(text: str) -> str:
    # 응답이 &amp;lt; 처럼 이중 이스케이프돼 오는 항목이 있다.
    return html.unescape(html.unescape(text)).strip()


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
