import type { PublicEvent } from "./types";

/**
 * 특정 날짜에 열리는 행사인가. 판정은 서버(models.py)의 schedule_kind가 하고
 * 화면은 결과만 쓴다. 기간 길이로 추정하면 14일짜리 토요일 프로그램이 기간 내내
 * 매일 행사처럼 보이고, 18일짜리 같은 프로그램은 달력에서 통째로 빠진다.
 */
export function isDatedEvent(event: PublicEvent): boolean {
  return event.schedule_kind === "single" || event.schedule_kind === "recurring";
}

/** 운영기간·기간행사처럼 "그 기간에 하고는 있는" 일정. */
export function isPeriodEvent(event: PublicEvent): boolean {
  return event.schedule_kind === "range" || event.schedule_kind === "operating_period";
}

export const scheduleLabels: Record<PublicEvent["schedule_kind"], string> = {
  single: "행사",
  range: "행사 기간",
  recurring: "반복 일정",
  operating_period: "운영 기간",
  unknown: "일정 확인 필요"
};
