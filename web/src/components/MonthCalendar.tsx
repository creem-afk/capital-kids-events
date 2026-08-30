import type { PublicEvent } from "../types";

interface MonthCalendarProps {
  month: Date;
  events: PublicEvent[];
  selectedDay?: string | null;
  onDaySelect?: (day: string) => void;
}

const weekdays = ["일", "월", "화", "수", "목", "금", "토"];

function dayKey(year: number, month: number, day: number): string {
  return `${year}-${String(month + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

/** 이보다 오래 이어지면 특정 날짜의 행사가 아니라 상시·장기 프로그램으로 본다. */
const LONG_RUN_DAYS = 14;

function isLongRun(event: PublicEvent): boolean {
  const start = new Date(event.event_start).getTime();
  const end = new Date(event.event_end).getTime();
  return end - start > LONG_RUN_DAYS * 24 * 60 * 60 * 1000;
}

export default function MonthCalendar({
  month,
  events,
  selectedDay,
  onDaySelect
}: MonthCalendarProps) {
  const year = month.getFullYear();
  const monthIndex = month.getMonth();
  const firstWeekday = new Date(year, monthIndex, 1).getDay();
  const daysInMonth = new Date(year, monthIndex + 1, 0).getDate();

  const cells = Array.from({ length: firstWeekday + daysInMonth }, (_, index) => {
    if (index < firstWeekday) return <span className="calendar-empty" key={`empty-${index}`} />;
    const day = index - firstWeekday + 1;
    const key = dayKey(year, monthIndex, day);
    const bookingCount = events.filter((event) => event.booking_open?.slice(0, 10) === key).length;
    // 서울 공공서비스예약의 SVCOPNBGNDT/ENDDT는 개별 회차가 아니라 서비스 운영기간이다.
    // 운영기간 전체를 행사일로 세면 하루에 100건 넘게 찍혀 "오늘 갈 수 있는 행사"를
    // 구분할 수 없다. 장기 운영 프로그램은 날짜 숫자에서 빼고 따로 센다.
    const spanning = events.filter((event) => {
      const start = event.event_start.slice(0, 10);
      const end = event.event_end.slice(0, 10);
      return start <= key && key <= end;
    });
    const eventCount = spanning.filter((event) => !isLongRun(event)).length;
    const runningCount = spanning.length - eventCount;
    const descriptions = [
      bookingCount ? `예약 시작 ${bookingCount}건` : "",
      eventCount ? `행사 ${eventCount}건` : "",
      runningCount ? `운영 중 ${runningCount}건` : ""
    ].filter(Boolean);
    const label = `${monthIndex + 1}월 ${day}일${descriptions.length ? ` ${descriptions.join(", ")}` : ""}`;

    return (
      <button
        className={`calendar-day${selectedDay === key ? " selected" : ""}`}
        type="button"
        key={key}
        aria-label={label}
        aria-pressed={selectedDay === key}
        onClick={() => onDaySelect?.(key)}
      >
        <span className="day-number" aria-hidden="true">{day}</span>
        <span className="calendar-markers" aria-hidden="true">
          {bookingCount > 0 && <i className="booking-marker">{bookingCount}</i>}
          {eventCount > 0 && <i className="event-marker">{eventCount}</i>}
        </span>
      </button>
    );
  });

  return (
    <section className="calendar-card" aria-label={`${year}년 ${monthIndex + 1}월 일정 달력`}>
      <div className="calendar-legend" aria-hidden="true">
        <span><i className="booking-marker" />예약 시작</span>
        <span><i className="event-marker" />행사일</span>
      </div>
      <div className="calendar-grid calendar-weekdays" aria-hidden="true">
        {weekdays.map((weekday) => <span key={weekday}>{weekday}</span>)}
      </div>
      <div className="calendar-grid">{cells}</div>
    </section>
  );
}
