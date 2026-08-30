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
  const longRun = { ...events[0], schedule_kind: "operating_period" as const };
  render(<EventCard event={longRun} favorite={false} onFavorite={() => {}} />);

  // 상설전시의 운영 시작일(1월 2일)을 "행사"로 보여주면 그날 열리는 걸로 오해한다.
  expect(screen.queryByText("행사")).toBeNull();
  expect(screen.getByText("운영 기간")).toBeVisible();
});

it("대상을 추정한 건은 배지로 알린다", () => {
  // 제목의 "(추측)"과 "공식 정보" 배지가 모순으로 보이지 않도록 함께 표시한다.
  render(<EventCard event={{ ...events[0], audience_inferred: true }} favorite={false} onFavorite={() => {}} />);
  expect(screen.getByText("공식 정보", { selector: ".trust-badge" })).toBeVisible();
  expect(screen.getByText("대상 추정")).toBeVisible();
});

it("대상이 확인된 건에는 추정 배지를 붙이지 않는다", () => {
  render(<EventCard event={events[0]} favorite={false} onFavorite={() => {}} />);
  expect(screen.queryByText("대상 추정")).toBeNull();
});
