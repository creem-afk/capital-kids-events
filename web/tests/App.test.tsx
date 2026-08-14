import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import App from "../src/App";
import { feedWithOneFailedSource } from "./fixtures";

describe("App", () => {
  it("shows generated time and a delayed-source warning", () => {
    render(<App initialFeed={feedWithOneFailedSource} />);
    expect(screen.getByText(/마지막 갱신/)).toBeVisible();
    expect(screen.getByText(/일부 출처 확인 지연/)).toBeVisible();
  });

  it("renders a compact result count and filter button", () => {
    render(<App initialFeed={feedWithOneFailedSource} />);
    expect(screen.getByText("행사 2개")).toBeVisible();
    expect(screen.getByRole("button", { name: "필터" })).toBeVisible();
  });
});
