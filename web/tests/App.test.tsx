import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import App from "../src/App";
import { feedWithOneFailedSource } from "./fixtures";

// 픽스처 행사가 예약 가능한 시점으로 고정한다. 고정하지 않으면 날짜가 지나면서
// 기본 필터(예약 가능)에 걸려 테스트가 저절로 깨진다.
const NOW = new Date("2026-08-20T09:00:00+09:00");

describe("App", () => {
  it("shows generated time and a delayed-source warning", () => {
    render(<App initialFeed={feedWithOneFailedSource} now={NOW} />);
    expect(screen.getByText(/마지막 갱신/)).toBeVisible();
    expect(screen.getByText(/일부 출처 확인 지연/)).toBeVisible();
  });

  it("renders a compact result count and filter button", () => {
    render(<App initialFeed={feedWithOneFailedSource} now={NOW} />);
    expect(screen.getByText("행사 2개")).toBeVisible();
    expect(screen.getByRole("button", { name: "필터" })).toBeVisible();
  });

  it("기본 목록에서 이미 마감된 행사를 감춘다", () => {
    // 두 픽스처 행사의 접수가 모두 끝난 시점
    render(<App initialFeed={feedWithOneFailedSource} now={new Date("2026-09-30T09:00:00+09:00")} />);
    expect(screen.getByText("행사 0개")).toBeVisible();
  });
});
