import type { PublicEvent } from "../types";

interface UrgentStripProps {
  events: PublicEvent[];
  now: Date;
}

function dateKey(value: Date): string {
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export default function UrgentStrip({ events, now }: UrgentStripProps) {
  const today = dateKey(now);
  const sevenDaysLater = new Date(now);
  sevenDaysLater.setDate(sevenDaysLater.getDate() + 7);
  const closingLimit = dateKey(sevenDaysLater);
  const openingToday = events.filter((event) => event.booking_open?.slice(0, 10) === today);
  const closingSoon = events.filter((event) => {
    const close = event.booking_close?.slice(0, 10);
    return close !== undefined && today <= close && close <= closingLimit;
  });

  return (
    <section className="urgent-grid" aria-label="예약 요약">
      <article>
        <span>오늘 예약 시작</span>
        <strong>{openingToday.length}건</strong>
        <small>{openingToday[0]?.title ?? "새 일정 없음"}</small>
      </article>
      <article>
        <span>7일 안에 마감</span>
        <strong>{closingSoon.length}건</strong>
        <small>{closingSoon[0]?.title ?? "임박 일정 없음"}</small>
      </article>
    </section>
  );
}
