export type Region = "서울" | "경기" | "인천";
export type BookingStatus = "upcoming" | "open" | "closing_soon" | "closed" | "cancelled";
export type PriceType = "free" | "paid" | "unknown";
export type TrustStatus = "official" | "booking_verified" | "needs_review";

export type ScheduleKind =
  | "single"            // 하루짜리 행사
  | "range"             // 여러 날에 걸친 행사
  | "recurring"         // 회차가 있는 반복 일정
  | "operating_period"  // 서비스 운영기간
  | "unknown";

export interface EventSession {
  start: string;
  end?: string | null;
  capacity?: number | null;
}

/** 서버 models.py의 GradeTag와 같은 값이어야 한다. */
export type GradeTag =
  | "lower_elementary"
  | "upper_elementary"
  | "all_elementary"
  | "elementary_unspecified"
  | "family"
  | "preschool";

export interface PublicEvent {
  id: string;
  title: string;
  summary: string;
  category: string;
  region: Region;
  district: string;
  venue: string;
  address: string;
  latitude?: number | null;
  longitude?: number | null;
  age_min?: number | null;
  age_max?: number | null;
  grade_tags: GradeTag[];
  audience_inferred: boolean;
  schedule_kind: ScheduleKind;
  event_start: string;
  event_end: string;
  sessions: EventSession[];
  booking_open?: string | null;
  booking_close?: string | null;
  booking_status: BookingStatus;
  price_type: PriceType;
  price_text: string;
  capacity?: number | null;
  first_come?: boolean | null;
  organizer: string;
  source_name: string;
  source_url: string;
  booking_url?: string | null;
  source_key: string;
  source_kind: string;
  trust_status: TrustStatus;
  first_seen_at?: string | null;
  last_checked_at: string;
  last_changed_at?: string | null;
  image_url?: string | null;
  image_approved: boolean;
}

export interface SourceHealth {
  source_key: string;
  consecutive_failures: number;
  last_success_at?: string | null;
  last_failure_at?: string | null;
  last_item_count: number;
}

export interface EventFeed {
  generated_at: string;
  event_count: number;
  source_health: SourceHealth[];
  events: PublicEvent[];
}

/** active는 open만이 아니라 upcoming도 포함한다. 이름이 "예약 가능"이면 오해한다. */
import type { CategoryGroupId } from "./categories";

export type BookingFilter = BookingStatus | "all" | "active" | "open_now";
export type SortMode = "action" | "booking_open" | "booking_close" | "event_start";

export interface EventFilters {
  /** 빈 배열이면 전체. 복수 선택을 위해 배열로 둔다. */
  regions: Region[];
  district: string;
  grade: string;
  price: PriceType | "all";
  category: CategoryGroupId | "all";
  booking: BookingFilter;
  sort: SortMode;
  query: string;
}

