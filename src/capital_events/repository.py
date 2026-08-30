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

    def sanitize_stored_errors(self) -> None:
        """예전 코드가 저장해 둔 오류 원문을 지운다. 요청 URL이 들어 있을 수 있다."""
        with self.connection:
            self.connection.execute(
                "UPDATE source_health SET last_error = '' WHERE last_error IS NOT NULL"
            )
            self.connection.execute(
                "UPDATE source_runs SET error = '' WHERE error IS NOT NULL"
            )

    def prune_missing_events(self, source_key: str, keep_ids: Iterable[str]) -> int:
        """이번 수집에 없던 그 출처의 과거 행사를 지운다.

        upsert만 하면 출처에서 내려간 행사가 영원히 남는다(실측: 서울 API가 357건을
        주는데 DB에는 375건). 사용자가 이미 취소된 행사를 보고 신청하러 가게 된다.

        **수집에 성공한 출처에만 호출해야 한다.** 실패해서 0건을 받은 걸로 지우면
        출처가 잠깐 죽을 때마다 데이터가 통째로 사라진다.
        """
        with self.connection:
            self.connection.execute(
                "CREATE TEMP TABLE IF NOT EXISTS keep_ids(id TEXT PRIMARY KEY)"
            )
            self.connection.execute("DELETE FROM keep_ids")
            self.connection.executemany(
                "INSERT OR IGNORE INTO keep_ids(id) VALUES (?)",
                [(event_id,) for event_id in keep_ids],
            )
            self.connection.execute(
                """
                DELETE FROM event_sources
                WHERE source_key = ?
                  AND event_id NOT IN (SELECT id FROM keep_ids)
                """,
                (source_key,),
            )
            cursor = self.connection.execute(
                """
                DELETE FROM events
                WHERE source_key = ?
                  AND id NOT IN (SELECT id FROM keep_ids)
                """,
                (source_key,),
            )
            removed = cursor.rowcount
            self.connection.execute("DELETE FROM keep_ids")
        return removed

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
