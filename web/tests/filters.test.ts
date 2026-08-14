import { describe, expect, it } from "vitest";

import { filterEvents } from "../src/filters";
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
        query: "도자기"
      },
      now
    );
    expect(result.map((event) => event.id)).toEqual(["demo:art"]);
    expect(events).toHaveLength(2);
  });
});

