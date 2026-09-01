import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";

test.use({ viewport: { width: 390, height: 844 } });

interface FeedEvent {
  title: string;
  event_start: string;
  booking_open: string | null;
  region: string;
  price_type: string;
}

/**
 * 데모 피드는 생성 시각 기준 상대 날짜로 만들어진다. 시각을 코드에 박아두면 그 날짜가
 * 지나는 순간 기본 필터(예약 가능)에 걸려 테스트가 저절로 깨진다. 피드에서 직접
 * 읽어 예약이 열려 있는 시점으로 시계를 고정한다.
 */
async function pinClockToFeed(page: Page): Promise<FeedEvent[]> {
  const response = await page.request.get("./data/events.json");
  const events = (await response.json()).events as FeedEvent[];
  const opening = events
    .map((event) => event.booking_open)
    .filter((value): value is string => Boolean(value))
    .sort()[0];
  await page.clock.setFixedTime(new Date(new Date(opening).getTime() + 60 * 60 * 1000));
  return events;
}

/** 두 ISO 날짜가 몇 달 차이인지. 문자열만 다뤄 시간대 변환을 피한다. */
function monthGap(from: string, to: string): number {
  const [fy, fm] = from.slice(0, 7).split("-").map(Number);
  const [ty, tm] = to.slice(0, 7).split("-").map(Number);
  return (ty - fy) * 12 + (tm - fm);
}

/** "2026-08-19T21:53:00+09:00" -> "8월 19일" (문자열만 다뤄 시간대 변환을 피한다) */
function dayLabel(isoDate: string): string {
  const [, month, day] = isoDate.slice(0, 10).split("-");
  return `${Number(month)}월 ${Number(day)}일`;
}

test("휴대폰에서 행사 필터와 공식 링크를 사용할 수 있다", async ({ page }) => {
  const events = await pinClockToFeed(page);
  const seoulFree = events.find((event) => event.region === "서울" && event.price_type === "free");
  const other = events.find((event) => event.region !== "서울");
  expect(seoulFree && other).toBeTruthy();

  await page.goto("/");
  await expect(page.getByRole("heading", { name: "수도권 아이행사" })).toBeVisible();

  await page.getByRole("button", { name: "필터" }).click();
  // 지역은 복수 선택이라 셀렉트가 아니라 토글 버튼이다.
  await page.getByRole("button", { name: "서울", exact: true }).click();
  await page.getByLabel("가격").selectOption("free");

  await expect(page.getByRole("heading", { name: seoulFree!.title })).toBeVisible();
  await expect(page.getByRole("heading", { name: other!.title })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "공식 신청" }).first()).toHaveAttribute("href", /^https:\/\//);
  await expect(page.locator("html")).toHaveJSProperty("scrollWidth", 390);
});

test("달력 날짜와 관심 행사 버튼을 키보드·터치로 조작할 수 있다", async ({ page }) => {
  const events = await pinClockToFeed(page);
  const target = events[0];
  const targetDay = target.event_start.slice(0, 10);

  await page.goto("/");

  // 예약 시작(기준 시각)과 행사일이 다른 달일 수 있다. 달력을 해당 달로 옮긴다.
  const monthsAhead = monthGap(events[0].booking_open ?? target.event_start, target.event_start);
  for (let step = 0; step < monthsAhead; step += 1) {
    await page.getByRole("button", { name: "다음 달" }).click();
  }

  const eventDay = page.getByRole("button", { name: new RegExp(`${dayLabel(target.event_start)}.*정확한 일정 1건`) });
  await expect(eventDay).toBeVisible();
  await eventDay.click();
  await expect(page.getByText(`${targetDay} 선택`)).toBeVisible();

  const favorite = page.getByRole("button", { name: "관심 행사에 저장" }).first();
  await favorite.focus();
  await expect(favorite).toBeFocused();
  await favorite.press("Enter");
  await expect(page.getByRole("button", { name: "관심 행사에서 제거" })).toBeVisible();
});
