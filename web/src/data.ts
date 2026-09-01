import type { BookingStatus, EventFeed, PublicEvent } from "./types";

export async function loadFeed(): Promise<EventFeed> {
  const response = await fetch("./data/events.json", { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`행사 정보를 불러오지 못했습니다 (${response.status})`);
  }
  return (await response.json()) as EventFeed;
}

export function deriveBookingStatus(event: PublicEvent, now: Date): BookingStatus {
  if (event.booking_status === "cancelled") return "cancelled";
  if (!event.booking_open || !event.booking_close) {
    // 문화포털 건에는 예약 정보가 없어 booking_status가 계속 upcoming이다.
    // 행사가 끝났는데도 "접수 중·예정"에 남지 않도록 행사 종료로 판단한다.
    return new Date(event.event_end) < now ? "closed" : event.booking_status;
  }
  const opening = new Date(event.booking_open);
  const closing = new Date(event.booking_close);
  if (now < opening) return "upcoming";
  if (now > closing) return "closed";
  if (closing.getTime() - now.getTime() <= 7 * 24 * 60 * 60 * 1000) {
    return "closing_soon";
  }
  return "open";
}

