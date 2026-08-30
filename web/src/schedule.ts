import type { PublicEvent } from "./types";

/**
 * 개별 회차가 아니라 상시·장기 운영인지. 판정은 서버(models.py)가 하고 화면은 결과만 쓴다.
 *
 * 서울 공공서비스예약의 SVCOPNBGNDT/ENDDT는 회차가 아니라 서비스 운영기간이라,
 * 연중 상설전시의 운영 시작일(1월 2일)을 "행사일"로 보여주면 사용자가 오해한다.
 * 두 공공 API 모두 실제 회차(sessions)를 주지 않아 기간 길이로 가를 수밖에 없다.
 */
export function isLongRun(event: PublicEvent): boolean {
  return event.schedule_kind === "period";
}
