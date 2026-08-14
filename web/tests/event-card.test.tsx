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
