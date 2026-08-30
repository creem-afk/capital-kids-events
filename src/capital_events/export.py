from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .repository import EventRepository


class UnsafeExportDrop(RuntimeError):
    """Raised when a new feed is suspiciously smaller than the prior export."""


@dataclass(frozen=True)
class ExportResult:
    event_count: int
    output_path: Path
    generated_at: datetime


def export_public_feed(
    repository: EventRepository,
    output_path: Path,
    now: datetime,
) -> ExportResult:
    events = repository.visible_events(now)
    previous_count = repository.previous_export_count()
    if previous_count is not None and previous_count >= 10 and len(events) <= previous_count * 0.5:
        raise UnsafeExportDrop(
            f"refusing export drop from {previous_count} to {len(events)} events"
        )

    payload = {
        "generated_at": now.isoformat(),
        "event_count": len(events),
        "source_health": _public_source_health(repository.source_health()),
        "events": [event.public_dict() for event in events],
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_suffix(output_path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary_path, output_path)
    repository.record_export(len(events), now)
    return ExportResult(len(events), output_path, now)


# last_error에는 예외 원문이 들어간다. 공개 피드에는 상태만 내보낸다.
_PUBLIC_HEALTH_FIELDS = (
    "source_key",
    "consecutive_failures",
    "last_success_at",
    "last_failure_at",
    "last_item_count",
)


def _public_source_health(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    return [{k: row.get(k) for k in _PUBLIC_HEALTH_FIELDS} for row in rows]
