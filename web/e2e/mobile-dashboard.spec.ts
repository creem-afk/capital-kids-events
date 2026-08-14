import { expect, test } from "@playwright/test";

test.use({ viewport: { width: 390, height: 844 } });

test("휴대폰에서 행사 필터와 공식 링크를 사용할 수 있다", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "수도권 아이행사" })).toBeVisible();

  await page.getByRole("button", { name: "필터" }).click();
  await page.getByLabel("지역").selectOption("서울");
  await page.getByLabel("가격").selectOption("free");

  await expect(page.getByRole("heading", { name: "과학 체험 교실" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "가족 도자기 공방" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "공식 신청" }).first()).toHaveAttribute("href", /^https:\/\//);
  await expect(page.locator("html")).toHaveJSProperty("scrollWidth", 390);
});

test("달력 날짜와 관심 행사 버튼을 키보드·터치로 조작할 수 있다", async ({ page }) => {
  await page.goto("/");

  const eventDay = page.getByRole("button", { name: /8월 23일.*행사 1건/ });
  await expect(eventDay).toBeVisible();
  await eventDay.click();
  await expect(page.getByText("2026-08-23 선택")).toBeVisible();

  const favorite = page.getByRole("button", { name: "관심 행사에 저장" }).first();
  await favorite.focus();
  await expect(favorite).toBeFocused();
  await favorite.press("Enter");
  await expect(page.getByRole("button", { name: "관심 행사에서 제거" })).toBeVisible();
});
