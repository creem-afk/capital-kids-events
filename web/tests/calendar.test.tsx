import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import MonthCalendar from "../src/components/MonthCalendar";
import { events } from "./fixtures";

describe("MonthCalendar", () => {
  it("예약 시작일과 행사일을 서로 다른 의미로 표시한다", () => {
    render(<MonthCalendar month={new Date("2026-08-01T00:00:00+09:00")} events={[events[1]]} />);

    expect(screen.getByLabelText(/8월 17일 .+요일, 예약 시작 1건/)).toBeVisible();
    expect(screen.getByLabelText(/8월 29일 .+요일, 정확한 행사 1건/)).toBeVisible();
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

    fireEvent.click(screen.getByRole("button", { name: /8월 29일.*정확한 행사 1건/ }));
    expect(onDaySelect).toHaveBeenCalledWith("2026-08-29");
  });
});
