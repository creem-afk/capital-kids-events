"""공개 피드가 계약을 지키는지 검사한다.

배포 파이프라인이 조용히 잘못된 피드를 게시하는 걸 막는 마지막 관문이다.
테스트는 코드를, 이 검사는 실제로 생성된 산출물을 본다.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from pydantic import ValidationError

from .models import Event
from .normalize import REGION_DISTRICTS

KST = ZoneInfo("Asia/Seoul")
MAX_FEED_AGE = timedelta(hours=36)
# 배포를 막지는 않지만 로그에 남겨야 하는 것들
_WARNINGS: list[str] = []
MAX_FUTURE_SKEW = timedelta(minutes=10)
REQUIRED_SOURCES = {"culture-portal", "seoul-reservation"}


def check_feed(path: Path, *, now: datetime | None = None, allow_demo: bool = False) -> list[str]:
    """계약 위반 목록을 돌려준다. 비어 있으면 통과다.

    각 행을 Event 모델로 다시 검증한다. 필드 존재만 보면 grade_tags에 정의되지 않은
    값이 들어가도 통과해 버린다.
    """
    now = now or datetime.now(KST)
    problems: list[str] = []
    warnings: list[str] = []
    payload = json.loads(path.read_text(encoding="utf-8"))
    raw_events = payload.get("events", [])

    if payload.get("event_count") != len(raw_events):
        problems.append(f"event_count_mismatch:{payload.get('event_count')}!={len(raw_events)}")

    generated = payload.get("generated_at")
    try:
        generated_at = datetime.fromisoformat(str(generated))
        if generated_at > now + MAX_FUTURE_SKEW:
            problems.append("generated_at_is_in_future")
        elif now - generated_at > MAX_FEED_AGE:
            problems.append("feed_is_stale")
    except (TypeError, ValueError):
        problems.append(f"generated_at_unreadable:{generated!r}")

    duplicates = [
        event_id
        for event_id, count in Counter(row.get("id") for row in raw_events).items()
        if event_id and count > 1
    ]
    if duplicates:
        problems.append(f"duplicate_event_ids:{duplicates[:10]}")

    for index, row in enumerate(raw_events):
        try:
            event = Event.model_validate(row)
        except ValidationError as exc:
            problems.append(f"invalid_event:{index}:{exc.error_count()}건")
            continue

        if not allow_demo and str(event.source_key).startswith("demo"):
            problems.append(f"demo_data_in_production:{event.id}")
        if event.district not in REGION_DISTRICTS.get(event.region, frozenset()):
            problems.append(f"region_district_mismatch:{event.id}:{event.region}/{event.district}")
        if event.schedule_kind == "recurring" and not event.sessions:
            problems.append(f"recurring_without_sessions:{event.id}")
        if event.last_checked_at > now + MAX_FUTURE_SKEW:
            problems.append(f"last_checked_in_future:{event.id}")

        for field in ("source_url", "booking_url"):
            value = getattr(event, field, None)
            if not value:
                continue
            parsed = urlsplit(str(value))
            if parsed.scheme != "https":
                problems.append(f"non_https_url:{event.id}:{field}")
            if parsed.username or parsed.password:
                problems.append(f"url_contains_credentials:{event.id}:{field}")
            if "&amp;" in str(value):
                problems.append(f"escaped_url:{event.id}:{field}")

    health = payload.get("source_health", [])
    rows = health.values() if isinstance(health, dict) else health
    present = {str(row.get("source_key")) for row in rows}
    if not allow_demo:
        for missing in sorted(REQUIRED_SOURCES - present):
            problems.append(f"missing_source_health:{missing}")
    for row in rows:
        if "last_error" in row:
            problems.append(f"public_last_error_present:{row.get('source_key')}")
        # 출처가 죽은 건 알려야 하지만, 그걸로 배포를 막으면 멀쩡한 다른 출처의
        # 갱신까지 멈춘다. 데이터 계약 위반이 아니라 운영 경고로 다룬다.
        failures = int(row.get("consecutive_failures") or 0)
        if not allow_demo and failures >= 3:
            warnings.append(f"source_failing_repeatedly:{row.get('source_key')}:{failures}")

    _WARNINGS[:] = warnings
    return problems


def region_counts(path: Path) -> dict[str, int]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    return dict(Counter(event.get("region") for event in payload.get("events", [])))


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    allow_demo = "--allow-demo" in args
    paths = [Path(a) for a in args if not a.startswith("--")]
    if not paths:
        print("사용법: python -m capital_events.feed_check <events.json> [--allow-demo]")
        return 2

    problems = check_feed(paths[0], allow_demo=allow_demo)
    counts = region_counts(paths[0])
    print(f"지역별 건수: {counts}")
    for warning in _WARNINGS:
        print(f"  [경고] {warning}")
    if problems:
        for problem in problems:
            print(f"  [위반] {problem}")
        return 1
    print("피드 계약 검사 통과")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
