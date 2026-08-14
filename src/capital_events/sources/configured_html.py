from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, time
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import yaml
from bs4 import BeautifulSoup

from ..models import Event, SourceKind, TrustStatus
from ..normalize import classify_grade_tags
from .base import HttpPolicy

KST = ZoneInfo("Asia/Seoul")
DATE_RANGE = re.compile(r"(20\d{2}-\d{2}-\d{2})\s*(?:~|-|–)\s*(20\d{2}-\d{2}-\d{2})")


@dataclass(frozen=True)
class HtmlSourceConfig:
    name: str
    source_key: str
    list_url: str
    item_selector: str
    title_selector: str
    link_selector: str
    date_selector: str
    target_selector: str
    venue_selector: str
    region: str
    district: str
    enabled: bool = True


class PermittedHtmlAdapter:
    def __init__(self, config: HtmlSourceConfig, http_policy: HttpPolicy | None = None) -> None:
        self.config = config
        self.http_policy = http_policy or HttpPolicy()
        self.name = config.name
        self.source_key = config.source_key

    async def collect(self, now: datetime) -> list[Event]:
        response = await self.http_policy.get(self.config.list_url)
        return self.parse(response.text, now)

    def parse(self, html: str, now: datetime) -> list[Event]:
        soup = BeautifulSoup(html, "html.parser")
        items = soup.select(self.config.item_selector)
        if not items:
            raise ValueError(f"{self.name} 페이지 선택자가 더 이상 일치하지 않습니다")

        events: list[Event] = []
        for item in items:
            title_node = item.select_one(self.config.title_selector)
            link_node = item.select_one(self.config.link_selector)
            date_node = item.select_one(self.config.date_selector)
            target_node = item.select_one(self.config.target_selector)
            venue_node = item.select_one(self.config.venue_selector)
            if None in {title_node, link_node, date_node, target_node, venue_node}:
                raise ValueError(f"{self.name} 필수 선택자가 누락되었습니다")

            title = title_node.get_text(" ", strip=True)
            target = target_node.get_text(" ", strip=True)
            tags = classify_grade_tags(f"{title} {target}")
            if not tags:
                continue
            match = DATE_RANGE.search(date_node.get_text(" ", strip=True))
            href = link_node.get("href")
            if match is None or not isinstance(href, str) or not href.strip():
                raise ValueError(f"{self.name} 날짜 또는 원문 링크를 확인할 수 없습니다")

            start_date = datetime.fromisoformat(match.group(1)).date()
            end_date = datetime.fromisoformat(match.group(2)).date()
            source_url = urljoin(self.config.list_url, href)
            identifier = hashlib.sha256(source_url.encode("utf-8")).hexdigest()[:20]
            events.append(
                Event(
                    id=f"{self.source_key}:{identifier}",
                    title=title,
                    summary=target,
                    category="family_event",
                    region=self.config.region,
                    district=self.config.district,
                    venue=venue_node.get_text(" ", strip=True),
                    address=f"{self.config.region} {self.config.district}",
                    grade_tags=tags,
                    event_start=datetime.combine(start_date, time.min, KST),
                    event_end=datetime.combine(end_date, time(23, 59, 59), KST),
                    organizer=self.config.name,
                    source_name=self.config.name,
                    source_url=source_url,
                    source_key=self.source_key,
                    source_kind=SourceKind.OFFICIAL_PAGE,
                    trust_status=TrustStatus.OFFICIAL,
                    last_checked_at=now,
                )
            )
        return events


def load_html_catalog(path: Path) -> list[HtmlSourceConfig]:
    payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return [HtmlSourceConfig(**item) for item in payload.get("sources", [])]

