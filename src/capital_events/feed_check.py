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
from zoneinfo import ZoneInfo

from .models import ScheduleKind

KST = ZoneInfo("Asia/Seoul")
REGIONS = {"서울", "경기", "인천"}
MAX_FEED_AGE = timedelta(hours=36)


def check_feed(path: Path, *, now: datetime | None = None, allow_demo: bool = False) -> list[str]:
    """계약 위반 목록을 돌려준다. 비어 있으면 통과다."""
    now = now or datetime.now(KST)
    problems: list[str] = []
    payload = json.loads(path.read_text(encoding="utf-8"))
    events = payload.get("events", [])

    if payload.get("event_count") != len(events):
        problems.append(f"event_count({payload.get('event_count')}) != 실제 {len(events)}건")

    generated = payload.get("generated_at")
    try:
        age = now - datetime.fromisoformat(str(generated))
        if age > MAX_FEED_AGE:
            problems.append(f"피드가 오래됐습니다: {generated}")
    except (TypeError, ValueError):
        problems.append(f"generated_at을 읽을 수 없습니다: {generated!r}")

    for row in payload.get("source_health", []):
        if "last_error" in row:
            problems.append("공개 피드에 last_error가 들어 있습니다(키 유출 경로)")
            break

    kinds = {kind.value for kind in ScheduleKind}
    for event in events:
        name = str(event.get("id", "?"))
        if not allow_demo and str(event.get("source_key", "")).startswith("demo"):
            problems.append(f"운영 피드에 데모 데이터가 있습니다: {name}")
        if event.get("region") not in REGIONS:
            problems.append(f"수도권이 아닌 지역: {name} -> {event.get('region')!r}")
        if event.get("schedule_kind") not in kinds:
            problems.append(f"알 수 없는 일정 종류: {name} -> {event.get('schedule_kind')!r}")
        for field in ("source_url", "booking_url"):
            value = event.get(field) or ""
            if "&amp;" in value:
                problems.append(f"링크가 이스케이프된 채입니다: {name} {field}")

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
    if problems:
        for problem in problems:
            print(f"  [위반] {problem}")
        return 1
    print("피드 계약 검사 통과")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
