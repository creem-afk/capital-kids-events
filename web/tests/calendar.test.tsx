import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import MonthCalendar from "../src/components/MonthCalendar";
import { occursOnDay } from "../src/schedule";
import { events } from "./fixtures";

describe("MonthCalendar", () => {
  it("예약 시작일과 행사일을 서로 다른 의미로 표시한다", () => {
    render(<MonthCalendar month={new Date("2026-08-01T00:00:00+09:00")} events={[events[1]]} />);

    expect(screen.getByLabelText(/8월 17일 .+요일, 예약 시작 1건/)).toBeVisible();
    expect(screen.getByLabelText(/8월 29일 .+요일, 정확한 일정 1건/)).toBeVisible();
  });

  it("날짜를 누르면 선택한 날짜를 전달한다", () => {
    const onDaySelect = vi.fn();
    render(
      <MonthCalendar
        month={new Date("2026-08-01T00:00:00+09:00")}
        events={events}
        onDaySelect={onDaySelect}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: /8월 29일.*정확한 일정 1건/ }));
    expect(onDaySelect).toHaveBeenCalledWith("2026-08-29");
  });
});

describe("occursOnDay", () => {
  const base = events[0];

  it("단일 회차는 그 날짜에만 열린다", () => {
    const e = { ...base, schedule_kind: "single" as const };
    expect(occursOnDay(e, e.event_start.slice(0, 10))).toBe(true);
    expect(occursOnDay(e, "2099-01-01")).toBe(false);
  });

  it("운영기간은 기본으로 세지 않고 켤 때만 포함한다", () => {
    // 서울 운영기간을 매일 행사로 세면 하루에 100건이 넘는다.
    const e = {
      ...base,
      schedule_kind: "operating_period" as const,
      event_start: "2026-01-02T00:00:00+09:00",
      event_end: "2026-12-31T00:00:00+09:00"
    };
    expect(occursOnDay(e, "2026-06-01")).toBe(false);
    expect(occursOnDay(e, "2026-06-01", true)).toBe(true);
  });

  it("일정을 모르는 건은 어느 날짜에도 세지 않는다", () => {
    expect(occursOnDay({ ...base, schedule_kind: "unknown" as const }, "2026-06-01", true)).toBe(false);
  });
});
