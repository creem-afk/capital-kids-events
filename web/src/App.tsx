import { useEffect, useMemo, useState } from "react";

import { loadFeed } from "./data";
import { DEFAULT_FILTERS, filterEvents } from "./filters";
import type { EventFeed, EventFilters } from "./types";
import "./styles.css";

interface AppProps {
  initialFeed?: EventFeed;
}

const formatter = new Intl.DateTimeFormat("ko-KR", {
  month: "long",
  day: "numeric",
  hour: "2-digit",
  minute: "2-digit"
});

export default function App({ initialFeed }: AppProps) {
  const [feed, setFeed] = useState<EventFeed | null>(initialFeed ?? null);
  const [error, setError] = useState("");
  const [filters, setFilters] = useState<EventFilters>(DEFAULT_FILTERS);
  const [filterOpen, setFilterOpen] = useState(false);
  const now = useMemo(() => new Date(), []);

  useEffect(() => {
    if (initialFeed) return;
    loadFeed().then(setFeed).catch((reason: unknown) => {
      setError(reason instanceof Error ? reason.message : "행사 정보를 불러오지 못했습니다");
    });
  }, [initialFeed]);

  const visibleEvents = useMemo(
    () => (feed ? filterEvents(feed.events, filters, now) : []),
    [feed, filters, now]
  );
  const hasDelayedSource = feed?.source_health.some(
    (source) => source.consecutive_failures > 0
  );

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

      <section className="urgent-grid" aria-label="예약 요약">
        <article><span>오늘</span><strong>예약 오픈 확인</strong></article>
        <article><span>이번 주</span><strong>마감 일정 확인</strong></article>
      </section>

      <section className="month-bar" aria-label="월 이동">
        <button type="button" aria-label="이전 달">‹</button>
        <strong>{new Intl.DateTimeFormat("ko-KR", { year: "numeric", month: "long" }).format(now)}</strong>
        <button type="button" aria-label="다음 달">›</button>
      </section>

      <section className="toolbar">
        <div>
          <span className="result-label">조건에 맞는 일정</span>
          <strong>행사 {visibleEvents.length}개</strong>
        </div>
        <button className="filter-button" type="button" onClick={() => setFilterOpen((open) => !open)}>
          필터
        </button>
      </section>

      {filterOpen && (
        <section className="filter-panel" aria-label="행사 필터">
          <label>검색<input value={filters.query} onChange={(event) => setFilters({ ...filters, query: event.target.value })} /></label>
          <label>지역<select value={filters.region} onChange={(event) => setFilters({ ...filters, region: event.target.value as EventFilters["region"], district: "all" })}><option value="all">전체</option><option value="서울">서울</option><option value="경기">경기</option><option value="인천">인천</option></select></label>
          <label>학년<select value={filters.grade} onChange={(event) => setFilters({ ...filters, grade: event.target.value })}><option value="all">전체</option><option value="lower_elementary">초등 저학년</option><option value="upper_elementary">초등 고학년</option><option value="all_elementary">초등 전 학년</option><option value="family">가족</option></select></label>
          <label>가격<select value={filters.price} onChange={(event) => setFilters({ ...filters, price: event.target.value as EventFilters["price"] })}><option value="all">전체</option><option value="free">무료</option><option value="paid">유료</option></select></label>
        </section>
      )}

      <section className="event-preview" aria-live="polite">
        {visibleEvents.map((event) => (
          <article key={event.id}>
            <span>{event.region} · {event.district}</span>
            <h2>{event.title}</h2>
            <p>{event.venue} · {event.price_text || "가격 확인 필요"}</p>
          </article>
        ))}
      </section>
    </main>
  );
}

