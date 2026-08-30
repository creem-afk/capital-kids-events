from __future__ import annotations

import argparse
import asyncio
import json
import os
from collections.abc import Sequence
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from .export import export_public_feed
from .models import (
    BookingStatus,
    Event,
    PriceType,
    ScheduleKind,
    SourceKind,
    TrustStatus,
)
from .normalize import REGION_DISTRICTS
from .pipeline import PipelineSettings, run_pipeline
from .repository import EventRepository
from .sources import (
    CulturePortalAdapter,
    HttpPolicy,
    PermittedHtmlAdapter,
    SeoulReservationAdapter,
    load_html_catalog,
)

KST = ZoneInfo("Asia/Seoul")


class DemoAdapter:
    name = "데모 행사"
    source_key = "demo"

    async def collect(self, now: datetime) -> list[Event]:
        definitions = (
            ("science", "과학 체험 교실", "서울", "노원구", "서울시립과학관", "lower_elementary", True),
            ("history", "어린이 역사 탐험", "서울", "용산구", "어린이박물관", "upper_elementary", False),
            ("nature", "숲속 생태 관찰", "경기", "과천시", "생태공원", "all_elementary", True),
            ("art", "가족 도자기 공방", "경기", "용인시", "경기도박물관", "family", False),
            ("festival", "바다 과학 축제", "인천", "제물포구", "인천과학관", "all_elementary", True),
            ("sports", "주말 가족 스포츠", "인천", "부평구", "캠프마켓", "family", True),
        )
        events: list[Event] = []
        for index, (category, title, region, district, venue, grade, free) in enumerate(
            definitions,
            start=1,
        ):
            start = now + timedelta(days=4 + index)
            end = start + timedelta(hours=2)
            events.append(
                Event(
                    id=f"demo:{index}",
                    title=title,
                    summary="공식 정보를 연결하기 전 화면과 필터를 확인하는 데모 행사입니다.",
                    category=category,
                    region=region,
                    district=district,
                    venue=venue,
                    address=f"{region} {district}",
                    grade_tags={grade, "family"} if grade != "family" else {"family"},
                    event_start=start,
                    event_end=end,
                    schedule_kind=ScheduleKind.SINGLE,
                    booking_open=now - timedelta(days=1),
                    booking_close=start - timedelta(days=1),
                    booking_status=BookingStatus.OPEN,
                    price_type=PriceType.FREE if free else PriceType.PAID,
                    price_text="무료" if free else "1인 10,000원",
                    first_come=True,
                    organizer=venue,
                    source_name=self.name,
                    source_url=f"https://example.org/demo/{index}",
                    booking_url=f"https://example.org/demo/{index}/book",
                    source_key=self.source_key,
                    source_kind=SourceKind.DEMO,
                    trust_status=TrustStatus.NEEDS_REVIEW,
                    last_checked_at=now,
                )
            )
        return events


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    # 경로 설정도 .env에서 오므로 설정을 만들기 전에 읽어야 한다.
    load_dotenv(root / ".env")
    settings = PipelineSettings.from_root(root)
    now = datetime.now(KST).replace(microsecond=0)

    try:
        if args.command == "init-db":
            repository = EventRepository(settings.db_path)
            repository.close()
            return 0
        if args.command == "seed-state":
            # 캐시가 사라졌을 때 게시된 피드로 이전 상태를 되살린다. 빈 DB로 시작하면
            # 급감 가드의 기준값이 없어 아무 사고나 조용히 통과한다.
            payload = json.loads(Path(args.feed).read_text(encoding="utf-8"))
            events = []
            skipped = 0
            for row in payload.get("events", []):
                event = Event.model_validate(row)
                # 예전 피드에는 지금 계약을 어기는 행이 있다(시군구 공란 등).
                # 그대로 들이면 방금 강화한 검사가 우리 데이터에 걸린다.
                if event.district in REGION_DISTRICTS.get(event.region, frozenset()):
                    events.append(event)
                else:
                    skipped += 1
            repository = EventRepository(settings.db_path)
            try:
                repository.upsert_events(events)
                repository.record_export(len(events), now)
            finally:
                repository.close()
            print(f"이전 상태 복구: {len(events)}건 (계약 위반 {skipped}건 제외)")
            return 0
        if args.command == "export":
            repository = EventRepository(settings.db_path)
            try:
                export_public_feed(repository, settings.output_path, now)
            finally:
                repository.close()
            return 0

        adapters = [DemoAdapter()] if args.demo else _build_live_adapters()
        report = asyncio.run(run_pipeline(settings, adapters, now))
        # 실패 사유를 찍지 않으면 CI 로그만 보고는 원인을 알 수 없다.
        # _safe_error가 코드형 식별자만 남기므로 여기 찍어도 키가 새지 않는다.
        for failure in report.errors:
            print(f"  [출처 실패] {failure}")
        print(
            f"수집 성공 {report.sources_succeeded}곳, 실패 {report.sources_failed}곳, "
            f"공개 행사 {report.events_written}건"
        )
        return 0
    except Exception as exc:  # noqa: BLE001 - command boundary returns a useful exit code
        print(f"실행 실패: {exc}")
        return 1


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="수도권 초등 가족행사 수집기")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("init-db", "export", "collect", "run", "seed-state"):
        subparser = subparsers.add_parser(command)
        subparser.add_argument("--root", default=".")
        if command in {"collect", "run"}:
            subparser.add_argument("--demo", action="store_true")
        if command == "seed-state":
            subparser.add_argument("--feed", required=True)
    return parser


def _build_live_adapters():
    policy = HttpPolicy()
    adapters = []
    culture_key = os.getenv("CULTURE_API_KEY", "")
    seoul_key = os.getenv("SEOUL_API_KEY", "")
    # 키가 없으면 절반짜리 피드를 조용히 게시한다. 실데이터 실행에서는 즉시 멈춘다.
    missing = [
        name
        for name, value in (("CULTURE_API_KEY", culture_key), ("SEOUL_API_KEY", seoul_key))
        if not value.strip()
    ]
    if missing:
        raise RuntimeError("missing_required_live_credentials:" + ",".join(missing))
    if culture_key:
        adapters.append(CulturePortalAdapter(culture_key, policy))
    if seoul_key:
        adapters.append(SeoulReservationAdapter(seoul_key, policy))

    catalog_path = Path(__file__).with_name("source_catalog.yaml")
    for config in load_html_catalog(catalog_path):
        if config.enabled:
            adapters.append(PermittedHtmlAdapter(config, policy))
    if not adapters:
        raise RuntimeError("사용 가능한 API 키 또는 검증된 출처가 없습니다. --demo로 먼저 확인하세요.")
    return adapters


if __name__ == "__main__":
    raise SystemExit(main())
