from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from datetime import datetime, timedelta
from pathlib import Path

from .models import BookingStatus, Event, SourceKind, SourceRun, TrustStatus


class EventRepository:
    def __init__(self, db_path: Path) -> None:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db_path = db_path
        self.connection = sqlite3.connect(db_path)
        self.connection.row_factory = sqlite3.Row
        self._create_schema()

    def close(self) -> None:
        self.connection.close()

    def _create_schema(self) -> None:
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS events (
                id TEXT PRIMARY KEY,
                source_key TEXT NOT NULL,
                trust_status TEXT NOT NULL,
                booking_status TEXT NOT NULL,
                event_end TEXT NOT NULL,
                last_checked_at TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_events_visibility
                ON events(trust_status, booking_status, event_end);

            CREATE TABLE IF NOT EXISTS event_sources (
                event_id TEXT NOT NULL,
                source_key TEXT NOT NULL,
                source_url TEXT NOT NULL,
                PRIMARY KEY(event_id, source_key)
            );

            CREATE TABLE IF NOT EXISTS source_health (
                source_key TEXT PRIMARY KEY,
                consecutive_failures INTEGER NOT NULL DEFAULT 0,
                last_success_at TEXT,
                last_failure_at TEXT,
                last_error TEXT NOT NULL DEFAULT '',
                last_item_count INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS source_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_key TEXT NOT NULL,
                started_at TEXT NOT NULL,
                finished_at TEXT NOT NULL,
                succeeded INTEGER NOT NULL,
                item_count INTEGER NOT NULL,
                error TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS exports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_count INTEGER NOT NULL,
                generated_at TEXT NOT NULL
            );
            """
        )
        self.connection.commit()

    def upsert_events(self, events: Iterable[Event]) -> int:
        rows = list(events)
        with self.connection:
            for event in rows:
                self.connection.execute(
                    """
                    INSERT INTO events(
                        id, source_key, trust_status, booking_status,
                        event_end, last_checked_at, payload
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        source_key=excluded.source_key,
                        trust_status=excluded.trust_status,
                        booking_status=excluded.booking_status,
                        event_end=excluded.event_end,
                        last_checked_at=excluded.last_checked_at,
                        payload=excluded.payload
                    """,
                    (
                        event.id,
                        event.source_key,
                        event.trust_status.value,
                        event.booking_status.value,
                        event.event_end.isoformat(),
                        event.last_checked_at.isoformat(),
                        event.model_dump_json(),
                    ),
                )
                self.connection.execute(
                    """
                    INSERT INTO event_sources(event_id, source_key, source_url)
                    VALUES (?, ?, ?)
                    ON CONFLICT(event_id, source_key) DO UPDATE SET
                        source_url=excluded.source_url
                    """,
                    (event.id, event.source_key, str(event.source_url)),
                )
        return len(rows)

    def record_source_failure(
        self,
        source_key: str,
        at: datetime,
        error: str = "",
    ) -> None:
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO source_health(
                    source_key, consecutive_failures, last_failure_at, last_error
                ) VALUES (?, 1, ?, ?)
                ON CONFLICT(source_key) DO UPDATE SET
                    consecutive_failures=source_health.consecutive_failures + 1,
                    last_failure_at=excluded.last_failure_at,
                    last_error=excluded.last_error
                """,
                (source_key, at.isoformat(), error),
            )

    def record_source_success(
        self,
        source_key: str,
        at: datetime,
        item_count: int,
    ) -> None:
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO source_health(
                    source_key, consecutive_failures, last_success_at,
                    last_error, last_item_count
                ) VALUES (?, 0, ?, '', ?)
                ON CONFLICT(source_key) DO UPDATE SET
                    consecutive_failures=0,
                    last_success_at=excluded.last_success_at,
                    last_error='',
                    last_item_count=excluded.last_item_count
                """,
                (source_key, at.isoformat(), item_count),
            )

    def record_source_run(self, run: SourceRun) -> None:
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO source_runs(
                    source_key, started_at, finished_at,
                    succeeded, item_count, error
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    run.source_key,
                    run.started_at.isoformat(),
                    run.finished_at.isoformat(),
                    int(run.succeeded),
                    run.item_count,
                    run.error,
                ),
            )
        if run.succeeded:
            self.record_source_success(run.source_key, run.finished_at, run.item_count)
        else:
            self.record_source_failure(run.source_key, run.finished_at, run.error)

    def visible_events(self, now: datetime) -> list[Event]:
        cutoff = (now - timedelta(days=7)).isoformat()
        rows = self.connection.execute(
            """
            SELECT events.payload
            FROM events
            LEFT JOIN source_health USING(source_key)
            WHERE (
                events.trust_status IN (?, ?)
                OR (
                    events.trust_status = ?
                    AND json_extract(events.payload, '$.source_kind') = ?
                )
              )
              AND events.booking_status != ?
              AND events.event_end >= ?
              AND COALESCE(source_health.consecutive_failures, 0) < 3
            ORDER BY
              CASE WHEN json_extract(events.payload, '$.booking_open') IS NULL THEN 1 ELSE 0 END,
              json_extract(events.payload, '$.booking_open'),
              events.event_end
            """,
            (
                TrustStatus.OFFICIAL.value,
                TrustStatus.BOOKING_VERIFIED.value,
                TrustStatus.NEEDS_REVIEW.value,
                SourceKind.DEMO.value,
                BookingStatus.CANCELLED.value,
                cutoff,
            ),
        ).fetchall()
        return [Event.model_validate_json(row["payload"]) for row in rows]

    def record_export(self, count: int, generated_at: datetime) -> None:
        with self.connection:
            self.connection.execute(
                "INSERT INTO exports(event_count, generated_at) VALUES (?, ?)",
                (count, generated_at.isoformat()),
            )

    def previous_export_count(self) -> int | None:
        row = self.connection.execute(
            "SELECT event_count FROM exports ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return None if row is None else int(row["event_count"])

    def source_health(self) -> list[dict[str, object]]:
        rows = self.connection.execute(
            """
            SELECT source_key, consecutive_failures, last_success_at,
                   last_failure_at, last_error, last_item_count
            FROM source_health
            ORDER BY source_key
            """
        ).fetchall()
        return [dict(row) for row in rows]
