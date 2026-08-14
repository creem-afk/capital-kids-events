import { deriveBookingStatus } from "./data";
import type { EventFilters, PublicEvent } from "./types";

export const DEFAULT_FILTERS: EventFilters = {
  region: "all",
  district: "all",
  grade: "all",
  price: "all",
  category: "all",
  booking: "all",
  query: ""
};

export function filterEvents(
  events: PublicEvent[],
  filters: EventFilters,
  now: Date
): PublicEvent[] {
  const query = filters.query.trim().toLocaleLowerCase("ko-KR");
  return [...events]
    .filter((event) => filters.region === "all" || event.region === filters.region)
    .filter((event) => filters.district === "all" || event.district === filters.district)
    .filter((event) => filters.grade === "all" || event.grade_tags.includes(filters.grade))
    .filter((event) => filters.price === "all" || event.price_type === filters.price)
    .filter((event) => filters.category === "all" || event.category === filters.category)
    .filter(
      (event) => filters.booking === "all" || deriveBookingStatus(event, now) === filters.booking
    )
    .filter((event) => {
      if (!query) return true;
      return [event.title, event.summary, event.venue, event.district]
        .join(" ")
        .toLocaleLowerCase("ko-KR")
        .includes(query);
    })
    .sort((left, right) => {
      const leftBooking = left.booking_open ? new Date(left.booking_open).getTime() : Infinity;
      const rightBooking = right.booking_open ? new Date(right.booking_open).getTime() : Infinity;
      if (leftBooking !== rightBooking) return leftBooking - rightBooking;
      return new Date(left.event_start).getTime() - new Date(right.event_start).getTime();
    });
}
