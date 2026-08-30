import { isDatedEvent } from "../schedule";
import type { PublicEvent } from "../types";

interface MonthCalendarProps {
  month: Date;
  events: PublicEvent[];
  selectedDay?: string | null;
  onDaySelect?: (day: string) => void;
}

const weekdays = ["일", "월", "화", "수", "목", "금", "토"];

function dayKeyOf(date: Date): string {
  const month = `${date.getMonth() + 1}`.padStart(2, "0");
  const day = `${date.getDate()}`.padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

function dayKey(year: number, month: number, day: number): string {
  return `${year}-${String(month + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

export default function MonthCalendar({
  month,
  events,
  selectedDay,
  onDaySelect
}: MonthCalendarProps) {
  const todayKey = dayKeyOf(new Date());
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
    // 그 날짜에 실제로 열리는 행사와, 그 기간에 운영 중인 프로그램을 나눈다.
    // 합쳐서 세면 하루에 100건 넘게 찍혀 "오늘 갈 수 있는 행사"를 알 수 없다.
    const datedCount = spanning.filter(isDatedEvent).length;
    const periodCount = spanning.length - datedCount;
    const descriptions = [
      bookingCount ? `예약 시작 ${bookingCount}건` : "",
      datedCount ? `정확한 행사 ${datedCount}건` : "",
      periodCount ? `운영기간 포함 ${periodCount}건` : ""
    ].filter(Boolean);
    const weekday = weekdays[new Date(year, monthIndex, day).getDay()];
    const label = `${monthIndex + 1}월 ${day}일 ${weekday}요일${descriptions.length ? `, ${descriptions.join(", ")}` : ""}`;
    const isToday = key === todayKey;

    return (
      <button
        className={`calendar-day${selectedDay === key ? " selected" : ""}`}
        type="button"
        key={key}
        aria-label={label}
        aria-current={isToday ? "date" : undefined}
        aria-pressed={selectedDay === key}
        onClick={() => onDaySelect?.(key)}
      >
        <span className="day-number" aria-hidden="true">{day}</span>
        <span className="calendar-markers" aria-hidden="true">
          {bookingCount > 0 && <i className="booking-marker">{bookingCount}</i>}
          {datedCount > 0 && <i className="event-marker">{datedCount}</i>}
          {periodCount > 0 && <i className="period-marker">{periodCount}</i>}
        </span>
      </button>
    );
  });

  return (
    <section className="calendar-card" aria-label={`${year}년 ${monthIndex + 1}월 일정 달력`}>
      <div className="calendar-legend" aria-hidden="true">
        <span><i className="booking-marker" />예약 시작</span>
        <span><i className="event-marker" />정확한 행사</span>
        <span><i className="period-marker" />운영기간</span>
      </div>
      <div className="calendar-grid calendar-weekdays" aria-hidden="true">
        {weekdays.map((weekday) => <span key={weekday}>{weekday}</span>)}
      </div>
      <div className="calendar-grid">{cells}</div>
    </section>
  );
}
