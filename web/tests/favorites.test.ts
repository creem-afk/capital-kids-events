import { beforeEach, describe, expect, it } from "vitest";

import {
  FAVORITES_KEY,
  loadFavoriteIds,
  pruneFavoriteIds,
  toggleFavorite
} from "../src/favorites";

describe("favorites", () => {
  beforeEach(() => localStorage.clear());

  it("손상된 저장값은 빈 목록으로 안전하게 처리한다", () => {
    localStorage.setItem(FAVORITES_KEY, "not-json");
    expect(loadFavoriteIds(localStorage)).toEqual(new Set());
  });

  it("관심 행사를 저장하고 다시 누르면 제거한다", () => {
    expect(toggleFavorite(localStorage, "event:1")).toEqual(new Set(["event:1"]));
    expect(toggleFavorite(localStorage, "event:1")).toEqual(new Set());
  });

  it("현재 행사 목록에 없는 오래된 ID를 정리한다", () => {
    localStorage.setItem(FAVORITES_KEY, JSON.stringify(["event:1", "event:old"]));
    expect(pruneFavoriteIds(localStorage, new Set(["event:1"]))).toEqual(new Set(["event:1"]));
  });
});
