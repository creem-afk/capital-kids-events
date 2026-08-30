import type { EventFeed, PublicEvent } from "../src/types";

export const now = new Date("2026-08-14T05:30:00+09:00");

export const events: PublicEvent[] = [
  {
    id: "demo:science",
    title: "과학 체험 교실",
    summary: "생활 과학 실험",
    category: "science",
    region: "서울",
    district: "노원구",
    venue: "서울시립과학관",
    address: "서울 노원구",
    audience_inferred: false,
    schedule_kind: "single" as const,
    grade_tags: ["lower_elementary", "family"],
    event_start: "2026-08-23T10:00:00+09:00",
    event_end: "2026-08-23T12:00:00+09:00",
    sessions: [],
    booking_open: "2026-08-14T00:00:00+09:00",
    booking_close: "2026-08-22T18:00:00+09:00",
    booking_status: "open",
    price_type: "free",
    price_text: "무료",
    first_come: true,
    organizer: "서울시립과학관",
    source_name: "서울시",
    source_url: "https://example.org/science",
    booking_url: "https://example.org/science/book",
    source_key: "seoul",
    source_kind: "public_api",
    trust_status: "official",
    last_checked_at: "2026-08-14T05:30:00+09:00",
    image_approved: false
  },
  {
    id: "demo:art",
    title: "가족 도자기 공방",
    summary: "유료 만들기 체험",
    category: "art",
    region: "경기",
    district: "용인시",
    venue: "경기도박물관",
    address: "경기 용인시",
    audience_inferred: false,
    schedule_kind: "single" as const,
    grade_tags: ["upper_elementary", "family"],
    event_start: "2026-08-29T14:00:00+09:00",
    event_end: "2026-08-29T16:00:00+09:00",
    sessions: [],
    booking_open: "2026-08-17T09:00:00+09:00",
    booking_close: "2026-08-27T18:00:00+09:00",
    booking_status: "upcoming",
    price_type: "paid",
    price_text: "10,000원",
    first_come: true,
    organizer: "경기도박물관",
    source_name: "경기도박물관",
    source_url: "https://example.org/art",
    booking_url: "https://example.org/art/book",
    source_key: "gyeonggi",
    source_kind: "official_page",
    trust_status: "official",
    last_checked_at: "2026-08-14T05:30:00+09:00",
    image_approved: false
  }
];

export const feedWithOneFailedSource: EventFeed = {
  generated_at: "2026-08-14T05:30:00+09:00",
  event_count: events.length,
  source_health: [
    {
      source_key: "seoul",
      consecutive_failures: 1,
      last_success_at: "2026-08-13T05:30:00+09:00",
      last_failure_at: "2026-08-14T05:30:00+09:00",
      last_item_count: 1
    }
  ],
  events
};
