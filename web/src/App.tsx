import { useEffect, useMemo, useState } from "react";

import EventList from "./components/EventList";
import FilterPanel from "./components/FilterPanel";
import MonthCalendar from "./components/MonthCalendar";
import UrgentStrip from "./components/UrgentStrip";
import { loadFeed } from "./data";
import { occursOnDay } from "./schedule";
import { loadFavoriteIds, pruneFavoriteIds, toggleFavorite } from "./favorites";
import { DEFAULT_FILTERS, filterEvents } from "./filters";
import type { EventFeed, EventFilters } from "./types";
import "./styles.css";

interface AppProps {
  initialFeed?: EventFeed;
  /** 테스트에서 시각을 고정하기 위한 주입점. 실제 실행에서는 비워 둔다. */
  now?: Date;
}

const formatter = new Intl.DateTimeFormat("ko-KR", {
  month: "long", day: "numeric", hour: "2-digit", minute: "2-digit"
});
const monthFormatter = new Intl.DateTimeFormat("ko-KR", { year: "numeric", month: "long" });

export default function App({ initialFeed, now: fixedNow }: AppProps) {
  const [feed, setFeed] = useState<EventFeed | null>(initialFeed ?? null);
  const [error, setError] = useState("");
  const [filters, setFilters] = useState<EventFilters>(DEFAULT_FILTERS);
  const [filterOpen, setFilterOpen] = useState(false);
  const [selectedDay, setSelectedDay] = useState<string | null>(null);
  const [favoritesOnly, setFavoritesOnly] = useState(false);
  const [includePeriods, setIncludePeriods] = useState(false);
  const [favoriteIds, setFavoriteIds] = useState<Set<string>>(() =>
    typeof window === "undefined" ? new Set() : loadFavoriteIds(window.localStorage)
  );
  const now = useMemo(() => fixedNow ?? new Date(), [fixedNow]);
  const [month, setMonth] = useState(() => new Date(now.getFullYear(), now.getMonth(), 1));

  useEffect(() => {
    if (initialFeed) return;
    loadFeed().then(setFeed).catch((reason: unknown) => {
      setError(reason instanceof Error ? reason.message : "행사 정보를 불러오지 못했습니다");
    });
  }, [initialFeed]);

  useEffect(() => {
    if (!feed || typeof window === "undefined") return;
    setFavoriteIds(pruneFavoriteIds(window.localStorage, new Set(feed.events.map((event) => event.id))));
  }, [feed]);

  const filteredEvents = useMemo(
    () => (feed ? filterEvents(feed.events, filters, now) : []),
    [feed, filters, now]
  );
  const visibleEvents = useMemo(() => {
    // 달력이 세는 기준과 목록이 거르는 기준이 같아야 숫자와 목록이 어긋나지 않는다.
    const byDay = selectedDay
      ? filteredEvents.filter((event) => occursOnDay(event, selectedDay, includePeriods))
      : filteredEvents;
    return favoritesOnly ? byDay.filter((event) => favoriteIds.has(event.id)) : byDay;
  }, [filteredEvents, selectedDay, favoritesOnly, favoriteIds, includePeriods]);
  const districts = useMemo(() => {
    if (!feed) return [];
    return [...new Set(feed.events
      .filter((event) => filters.regions.length === 0 || filters.regions.includes(event.region))
      .map((event) => event.district))].sort();
  }, [feed, filters.regions]);
  const hasDelayedSource = feed?.source_health.some((source) => source.consecutive_failures > 0);

  function changeMonth(offset: number) {
    setMonth((current) => new Date(current.getFullYear(), current.getMonth() + offset, 1));
    setSelectedDay(null);
  }

  function selectDay(day: string) {
    setSelectedDay((current) => current === day ? null : day);
  }

  function changeFavorite(id: string) {
    if (typeof window !== "undefined") setFavoriteIds(toggleFavorite(window.localStorage, id));
  }

  if (error) return <main className="app-shell"><p role="alert">{error}</p></main>;
  if (!feed) return <main className="app-shell"><p>행사 정보를 불러오는 중입니다…</p></main>;

  return (
    <main className="app-shell">
      <header className="hero">
        <p className="eyebrow">SEOUL · GYEONGGI · INCHEON</p>
        <h1>수도권 아이행사</h1>
        <p className="hero-copy">예약 시작일을 놓치지 않고, 초등 가족행사를 한눈에 봅니다.</p>
        <div className="update-row">
          <span>마지막 갱신 {formatter.format(new Date(feed.generated_at))}</span>
          {hasDelayedSource && <span className="warning-chip">일부 출처 확인 지연</span>}
        </div>
      </header>

      <UrgentStrip events={filteredEvents} now={now} />

      <section className="month-bar" aria-label="월 이동">
        <button type="button" aria-label="이전 달" onClick={() => changeMonth(-1)}>‹</button>
        <strong>{monthFormatter.format(month)}</strong>
        <button type="button" aria-label="다음 달" onClick={() => changeMonth(1)}>›</button>
      </section>
      <MonthCalendar month={month} events={filteredEvents} selectedDay={selectedDay} onDaySelect={selectDay} />

      <section className="toolbar">
        <div>
          <span className="result-label">{selectedDay ? `${selectedDay} 선택` : "조건에 맞는 일정"}</span>
          <strong>행사 {visibleEvents.length}개</strong>
        </div>
        <div className="toolbar-actions">
          {selectedDay && (
            <>
              <button
                className="favorites-toggle"
                type="button"
                aria-pressed={includePeriods}
                onClick={() => setIncludePeriods((on) => !on)}
              >운영기간 포함</button>
              <button className="clear-button" type="button" onClick={() => setSelectedDay(null)}>날짜 해제</button>
            </>
          )}
          <button
            className="favorites-toggle"
            type="button"
            aria-pressed={favoritesOnly}
            onClick={() => setFavoritesOnly((only) => !only)}
          >♥ 관심 {favoriteIds.size > 0 && `(${favoriteIds.size})`}</button>
          <button className="filter-button" type="button" aria-expanded={filterOpen} onClick={() => setFilterOpen((open) => !open)}>필터</button>
        </div>
      </section>

      {filterOpen && <FilterPanel filters={filters} onChange={setFilters} districts={districts} />}
      <EventList events={visibleEvents} favorites={favoriteIds} onFavorite={changeFavorite} />
    </main>
  );
}
