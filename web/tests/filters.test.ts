import { describe, expect, it } from "vitest";

import { DEFAULT_FILTERS, filterEvents } from "../src/filters";
import { events, now } from "./fixtures";

describe("filterEvents", () => {
  it("filters by region, grade, free price, and open booking", () => {
    const result = filterEvents(
      events,
      {
        region: "서울",
        district: "all",
        grade: "lower_elementary",
        price: "free",
        category: "all",
        booking: "open",
        sort: "action" as const,
        query: ""
      },
      now
    );
    expect(result.map((event) => event.id)).toEqual(["demo:science"]);
  });

  it("matches a Korean title query without changing the source data", () => {
    const result = filterEvents(
      events,
      {
        region: "all",
        district: "all",
        grade: "all",
        price: "all",
        category: "all",
        booking: "all",
        sort: "action" as const,
        query: "도자기"
      },
      now
    );
    expect(result.map((event) => event.id)).toEqual(["demo:art"]);
    expect(events).toHaveLength(2);
  });
});


describe("정렬과 기본 필터", () => {
  const at = new Date("2026-08-20T09:00:00+09:00");

  it("마감 임박을 예약 예정보다 위에 둔다", () => {
    const soon = { ...events[0], id: "soon", booking_open: "2026-08-01T00:00:00+09:00", booking_close: "2026-08-22T18:00:00+09:00" };
    const later = { ...events[0], id: "later", booking_open: "2026-08-25T00:00:00+09:00", booking_close: "2026-09-30T18:00:00+09:00" };
    const sorted = filterEvents([later, soon], DEFAULT_FILTERS, at);
    expect(sorted.map((event) => event.id)).toEqual(["soon", "later"]);
  });

  it("기본값은 마감된 행사를 제외한다", () => {
    const closed = { ...events[0], id: "closed", booking_open: "2026-07-01T00:00:00+09:00", booking_close: "2026-07-10T18:00:00+09:00" };
    expect(filterEvents([closed], DEFAULT_FILTERS, at)).toHaveLength(0);
    expect(filterEvents([closed], { ...DEFAULT_FILTERS, booking: "all" }, at)).toHaveLength(1);
  });
});

describe("예약 상태 필터와 정렬 모드", () => {
  const at = new Date("2026-08-20T09:00:00+09:00");
  const make = (id: string, open: string, close: string) => ({
    ...events[0],
    id,
    booking_open: open,
    booking_close: close
  });
  // 접수 전 / 접수 중 / 마감 임박 / 마감
  const upcoming = make("upcoming", "2026-08-25T00:00:00+09:00", "2026-09-30T00:00:00+09:00");
  const open = make("open", "2026-08-01T00:00:00+09:00", "2026-09-30T00:00:00+09:00");
  const soon = make("soon", "2026-08-01T00:00:00+09:00", "2026-08-22T00:00:00+09:00");
  const closed = make("closed", "2026-07-01T00:00:00+09:00", "2026-07-10T00:00:00+09:00");
  const all = [closed, upcoming, open, soon];

  it("접수 중·예정은 마감을 뺀 셋을 보여준다", () => {
    const ids = filterEvents(all, DEFAULT_FILTERS, at).map((e) => e.id);
    expect(new Set(ids)).toEqual(new Set(["upcoming", "open", "soon"]));
  });

  it("지금 신청 가능은 예약 시작 전을 뺀다", () => {
    const ids = filterEvents(all, { ...DEFAULT_FILTERS, booking: "open_now" }, at).map((e) => e.id);
    expect(new Set(ids)).toEqual(new Set(["open", "soon"]));
  });

  it("추천 행동순은 마감 임박을 맨 위에 둔다", () => {
    expect(filterEvents(all, DEFAULT_FILTERS, at)[0].id).toBe("soon");
  });

  it("예약 마감순은 마감이 이른 것부터 정렬한다", () => {
    const ids = filterEvents(all, { ...DEFAULT_FILTERS, booking: "all", sort: "booking_close" }, at)
      .map((e) => e.id);
    expect(ids).toEqual(["closed", "soon", "upcoming", "open"]);
  });
});
