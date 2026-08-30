import { useState } from "react";

import { isDatedEvent, scheduleLabels } from "../schedule";
import type { PublicEvent } from "../types";

interface EventCardProps {
  event: PublicEvent;
  favorite: boolean;
  onFavorite: (id: string) => void;
}

const dateFormatter = new Intl.DateTimeFormat("ko-KR", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
const rangeFormatter = new Intl.DateTimeFormat("ko-KR", { month: "numeric", day: "numeric" });
const checkedFormatter = new Intl.DateTimeFormat("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" });
const gradeLabels: Record<string, string> = {
  lower_elementary: "초등 저학년",
  upper_elementary: "초등 고학년",
  all_elementary: "초등 전 학년",
  elementary_unspecified: "초등 대상(학년 미상)",
  preschool: "유아",
  family: "가족"
};
const trustLabels = {
  official: "공식 정보",
  booking_verified: "신청 확인됨",
  needs_review: "재확인 필요"
};

function safeHttpsUrl(value?: string | null): string | null {
  if (!value) return null;
  try {
    const url = new URL(value);
    return url.protocol === "https:" ? url.toString() : null;
  } catch {
    return null;
  }
}

export default function EventCard({ event, favorite, onFavorite }: EventCardProps) {
  const bookingUrl = safeHttpsUrl(event.booking_url);
  const sourceUrl = safeHttpsUrl(event.source_url);
  const grades = event.grade_tags.map((grade) => gradeLabels[grade] ?? grade).join(" · ");
  const [expanded, setExpanded] = useState(false);
  // 공공 API 원문은 길다. 접어두고 필요할 때만 펼친다.
  const longSummary = event.summary.length > 90;

  return (
    <article className="event-card">
      <div className="card-topline">
        <span className="badge-row">
          <span className={`trust-badge trust-${event.trust_status}`}>{trustLabels[event.trust_status]}</span>
          {event.audience_inferred && (
            // 출처는 공식이지만 관람대상이 없어 제목·분야로 추정한 건이다.
            // 배지가 "공식 정보"뿐이면 제목의 "(추측)"과 모순으로 보인다.
            <span className="trust-badge trust-inferred" title="출처에 관람대상 정보가 없어 제목·분야로 추정했습니다">대상 추정</span>
          )}
        </span>
        <button
          className={`favorite-button${favorite ? " active" : ""}`}
          type="button"
          aria-pressed={favorite}
          aria-label={favorite ? "관심 행사에서 제거" : "관심 행사에 저장"}
          onClick={() => onFavorite(event.id)}
        >{favorite ? "♥" : "♡"}</button>
      </div>
      <p className="event-location">{event.region} · {event.district} · {event.venue}</p>
      <h2>{event.title}</h2>
      <p className={`event-summary${longSummary && !expanded ? " clamped" : ""}`}>{event.summary}</p>
      {longSummary && (
        <button className="summary-toggle" type="button" aria-expanded={expanded} onClick={() => setExpanded((open) => !open)}>
          {expanded ? "접기" : "더보기"}
        </button>
      )}
      <dl className="event-facts">
        <div><dt>대상</dt><dd>{grades || "공식 페이지 확인"}</dd></div>
        <div><dt>비용</dt><dd>{event.price_text || "공식 페이지 확인"}</dd></div>
        <div>
          <dt>{scheduleLabels[event.schedule_kind]}</dt>
          <dd>
            {isDatedEvent(event)
              ? dateFormatter.format(new Date(event.event_start))
              : `${rangeFormatter.format(new Date(event.event_start))} ~ ${rangeFormatter.format(new Date(event.event_end))}`}
          </dd>
        </div>
        <div><dt>예약</dt><dd>{event.booking_open ? dateFormatter.format(new Date(event.booking_open)) : "상시·확인 필요"}</dd></div>
      </dl>
      <div className="card-actions">
        {bookingUrl && <a className="primary-link" href={bookingUrl} target="_blank" rel="noreferrer">공식 신청</a>}
        {sourceUrl && <a className="secondary-link" href={sourceUrl} target="_blank" rel="noreferrer">공식 정보</a>}
      </div>
      <p className="checked-time">마지막 확인 {checkedFormatter.format(new Date(event.last_checked_at))}</p>
    </article>
  );
}
