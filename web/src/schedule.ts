import type { PublicEvent } from "./types";

/**
 * 그 날짜에 이 행사가 "열리는가". 날짜 의미를 한곳에서만 계산한다.
 *
 * 서울 공공서비스예약의 SVCOPNBGNDT/ENDDT는 개별 회차가 아니라 서비스 운영기간이라,
 * 운영기간을 매일 행사로 세면 하루에 100건이 넘어 오늘 갈 수 있는 행사를 알 수 없다.
 * 그래서 운영기간은 사용자가 켤 때만 포함한다.
 */
export function occursOnDay(
  event: PublicEvent,
  dayKey: string,
  includeOperatingPeriods = false
): boolean {
  const start = event.event_start.slice(0, 10);
  const end = event.event_end.slice(0, 10);

  switch (event.schedule_kind) {
    case "single":
      return start === dayKey;
    case "recurring":
      return event.sessions.some((session) => session.start.slice(0, 10) === dayKey);
    case "range":
      return start <= dayKey && dayKey <= end;
    case "operating_period":
      return includeOperatingPeriods && start <= dayKey && dayKey <= end;
    case "unknown":
      return false;
  }
}

/** 날짜가 확정된 행사(단일 회차·반복 회차). */
export function isDatedEvent(event: PublicEvent): boolean {
  return event.schedule_kind === "single" || event.schedule_kind === "recurring";
}

export const scheduleLabels: Record<PublicEvent["schedule_kind"], string> = {
  single: "행사",
  range: "행사 기간",
  recurring: "반복 일정",
  operating_period: "운영 기간",
  unknown: "일정 확인 필요"
};
