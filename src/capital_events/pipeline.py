from __future__ import annotations

import asyncio
import os
import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .dedupe import dedupe_key, merge_events
from .export import export_public_feed
from .models import Event, SourceRun
from .repository import EventRepository
from .sources.base import SourceAdapter


@dataclass(frozen=True)
class PipelineSettings:
    root: Path
    db_path: Path
    output_path: Path
    max_concurrency: int = 4

    @classmethod
    def from_root(cls, root: Path) -> PipelineSettings:
        """경로는 .env의 CAPITAL_EVENTS_DB / CAPITAL_EVENTS_OUTPUT으로 덮어쓸 수 있다.

        필터를 바꾼 뒤 실제 결과를 보려면 DB를 비워야 하는데(이전 수집분이 남는다),
        운영 DB를 지우지 않고 임시 경로로 돌릴 수 있어야 한다.
        """
        resolved = root.resolve()
        return cls(
            root=resolved,
            db_path=_path_from_env("CAPITAL_EVENTS_DB", resolved, Path("work") / "capital-events.db"),
            output_path=_path_from_env(
                "CAPITAL_EVENTS_OUTPUT", resolved, Path("web") / "public" / "data" / "events.json"
            ),
        )


# DB·캐시에는 코드형 식별자만 남긴다. 출처 응답이 요청 URL(=인증키)을 되돌려줄 수 있고,
# httpx 예외 원문에는 전체 URL이 들어 있다.
_SAFE_ERROR_CODE = re.compile(r"^[a-z0-9_:.-]{1,80}$")


def _safe_error(exc: Exception) -> str:
    message = str(exc).strip().lower()
    if _SAFE_ERROR_CODE.fullmatch(message):
        return message
    return type(exc).__name__


def _path_from_env(name: str, root: Path, default: Path) -> Path:
    value = os.getenv(name, "").strip()
    candidate = Path(value) if value else default
    return candidate if candidate.is_absolute() else root / candidate


@dataclass(frozen=True)
class PipelineReport:
    started_at: datetime
    finished_at: datetime
    sources_succeeded: int
    sources_failed: int
    events_written: int
    duplicates_merged: int
    exported: bool
    errors: tuple[str, ...] = ()


async def run_pipeline(
    settings: PipelineSettings,
    adapters: Sequence[SourceAdapter],
    now: datetime,
) -> PipelineReport:
    semaphore = asyncio.Semaphore(settings.max_concurrency)

    async def collect_one(adapter: SourceAdapter) -> tuple[SourceAdapter, list[Event], str]:
        async with semaphore:
            try:
                return adapter, await adapter.collect(now), ""
            except Exception as exc:  # noqa: BLE001 - isolate each external source boundary
                return adapter, [], _safe_error(exc)

    results = await asyncio.gather(*(collect_one(adapter) for adapter in adapters))
    repository = EventRepository(settings.db_path)
    repository.sanitize_stored_errors()
    errors: list[str] = []
    successful_events: list[Event] = []
    succeeded_keys: set[str] = set()
    succeeded = 0
    failed = 0
    try:
        for adapter, events, error in results:
            success = not error
            repository.record_source_run(
                SourceRun(
                    source_key=adapter.source_key,
                    started_at=now,
                    finished_at=now,
                    succeeded=success,
                    item_count=len(events),
                    error=error,
                )
            )
            if success:
                succeeded += 1
                succeeded_keys.add(adapter.source_key)
                successful_events.extend(events)
            else:
                failed += 1
                errors.append(f"{adapter.name}: {error}")

        groups: dict[str, list[Event]] = defaultdict(list)
        for event in successful_events:
            groups[dedupe_key(event)].append(event)
        merged_events = [merge_events(events) for events in groups.values()]
        repository.upsert_events(merged_events)
        # 수집에 성공한 출처만 정리한다. 실패한 출처의 기존 데이터는 그대로 둔다.
        for source_key in succeeded_keys:
            repository.prune_missing_events(
                source_key,
                [event.id for event in merged_events if event.source_key == source_key],
            )
        export_public_feed(repository, settings.output_path, now)
    finally:
        repository.close()

    return PipelineReport(
        started_at=now,
        finished_at=now,
        sources_succeeded=succeeded,
        sources_failed=failed,
        events_written=len(merged_events),
        duplicates_merged=len(successful_events) - len(merged_events),
        exported=True,
        errors=tuple(errors),
    )
