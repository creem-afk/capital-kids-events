import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import EventCard from "../src/components/EventCard";
import { events } from "./fixtures";

describe("EventCard", () => {
  it("검증된 공식 신청 링크와 핵심 정보를 보여준다", () => {
    render(<EventCard event={events[0]} favorite={false} onFavorite={() => undefined} />);

    expect(screen.getByRole("link", { name: "공식 신청" })).toHaveAttribute(
      "href",
      events[0].booking_url
    );
    expect(screen.getByText("공식 정보", { selector: ".trust-badge" })).toBeVisible();
    expect(screen.getByText(/마지막 확인/)).toBeVisible();
  });

  it("위험한 주소는 신청 링크로 열지 않고 관심 행사를 전환한다", () => {
    const onFavorite = vi.fn();
    const unsafe = { ...events[0], booking_url: "javascript:alert(1)" };
    render(<EventCard event={unsafe} favorite={false} onFavorite={onFavorite} />);

    expect(screen.queryByRole("link", { name: "공식 신청" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "관심 행사에 저장" }));
    expect(onFavorite).toHaveBeenCalledWith(unsafe.id);
  });
});

it("연중 운영 프로그램은 행사일 대신 운영기간을 보여준다", () => {
  const longRun = {
    ...events[0],
    event_start: "2026-01-02T00:00:00+09:00",
    event_end: "2026-12-31T23:59:59+09:00"
  };
  render(<EventCard event={longRun} favorite={false} onFavorite={() => {}} />);

  // 상설전시의 운영 시작일(1월 2일)을 "행사"로 보여주면 그날 열리는 걸로 오해한다.
  expect(screen.queryByText("행사")).toBeNull();
  expect(screen.getByText("운영")).toBeVisible();
});
