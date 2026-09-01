import { categoryGroupOf } from "./categories";
import { deriveBookingStatus } from "./data";
import type { BookingStatus, EventFilters, GradeTag, PublicEvent } from "./types";

export const DEFAULT_FILTERS: EventFilters = {
  regions: [],
  district: "all",
  grade: "all",
  price: "all",
  category: "all",
  booking: "active",
  sort: "action",
  query: ""
};

export function filterEvents(
  events: PublicEvent[],
  filters: EventFilters,
  now: Date
): PublicEvent[] {
  const query = filters.query.trim().toLocaleLowerCase("ko-KR");
  return [...events]
    .filter((event) => filters.regions.length === 0 || filters.regions.includes(event.region))
    .filter((event) => filters.district === "all" || event.district === filters.district)
    .filter((event) => filters.grade === "all" || event.grade_tags.includes(filters.grade as GradeTag))
    .filter((event) => filters.price === "all" || event.price_type === filters.price)
    .filter((event) => filters.category === "all" || categoryGroupOf(event) === filters.category)
    .filter((event) => {
      if (filters.booking === "all") return true;
      const status = deriveBookingStatus(event, now);
      // 기본값. 이미 마감됐거나 취소된 건을 목록 위로 올리지 않는다.
      if (filters.booking === "active") return ACTIVE_STATUSES.includes(status);
      if (filters.booking === "open_now") return OPEN_NOW_STATUSES.includes(status);
      return status === filters.booking;
    })
    .filter((event) => {
      if (!query) return true;
      return [event.title, event.summary, event.venue, event.district]
        .join(" ")
        .toLocaleLowerCase("ko-KR")
        .includes(query);
    })
    .sort((left, right) => compare(left, right, filters.sort, now));
}

/** 사용자가 먼저 움직여야 하는 순서. 마감 임박 -> 곧 예약 시작 -> 예약 중 -> 나머지. */
const STATUS_ORDER: BookingStatus[] = [
  "closing_soon",
  "upcoming",
  "open",
  "closed",
  "cancelled"
];
const ACTIVE_STATUSES: BookingStatus[] = ["closing_soon", "upcoming", "open"];
/** 지금 바로 신청할 수 있는 것만. 예약 시작 전은 뺀다. */
const OPEN_NOW_STATUSES: BookingStatus[] = ["closing_soon", "open"];

function timeOf(value: string | null | undefined): number {
  return value ? new Date(value).getTime() : Number.POSITIVE_INFINITY;
}

function compare(
  left: PublicEvent,
  right: PublicEvent,
  mode: EventFilters["sort"],
  now: Date
): number {
  if (mode === "booking_open") return timeOf(left.booking_open) - timeOf(right.booking_open);
  if (mode === "booking_close") return timeOf(left.booking_close) - timeOf(right.booking_close);
  if (mode === "event_start") return timeOf(left.event_start) - timeOf(right.event_start);

  const leftRank = STATUS_ORDER.indexOf(deriveBookingStatus(left, now));
  const rightRank = STATUS_ORDER.indexOf(deriveBookingStatus(right, now));
  if (leftRank !== rightRank) return leftRank - rightRank;
  const leftKey = sortKey(left, now);
  const rightKey = sortKey(right, now);
  if (leftKey !== rightKey) return leftKey - rightKey;
  return timeOf(left.event_start) - timeOf(right.event_start);
}

/** 상태별로 사용자가 신경 써야 할 시각. 마감 임박은 마감일, 예약 예정은 시작일. */
function sortKey(event: PublicEvent, now: Date): number {
  const status = deriveBookingStatus(event, now);
  const anchor =
    status === "closing_soon" || status === "open" ? event.booking_close : event.booking_open;
  return anchor ? new Date(anchor).getTime() : Number.POSITIVE_INFINITY;
}
