import type { PublicEvent } from "./types";

/** 이보다 오래 이어지면 특정 날짜의 행사가 아니라 상시·장기 프로그램으로 본다. */
export const LONG_RUN_DAYS = 14;

/**
 * 서울 공공서비스예약의 SVCOPNBGNDT/ENDDT는 개별 회차가 아니라 서비스 운영기간이다.
 * 연중 상설전시의 운영 시작일(1월 2일)을 "행사일"로 보여주면 사용자가 오해한다.
 */
export function isLongRun(event: PublicEvent): boolean {
  const start = new Date(event.event_start).getTime();
  const end = new Date(event.event_end).getTime();
  return end - start > LONG_RUN_DAYS * 24 * 60 * 60 * 1000;
}
