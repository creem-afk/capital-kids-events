import type { PublicEvent } from "./types";

/**
 * 두 출처가 서로 다른 분류 체계를 쓴다(서울 예약 API 6종, 문화포털 9종).
 * 원본 15종을 그대로 필터에 두면 고르기 어려워서 6그룹으로 묶는다.
 */
export const CATEGORY_GROUPS = [
  { id: "education", label: "교육·체험", members: ["교육체험", "교육/체험", "농장체험"] },
  { id: "outdoor", label: "자연·나들이", members: ["공원탐방", "산림여가"] },
  { id: "performance", label: "공연", members: ["음악/콘서트", "아동/가족", "연극", "뮤지컬/오페라", "국악"] },
  { id: "exhibition", label: "전시·관람", members: ["전시/관람", "전시"] },
  { id: "festival", label: "축제·행사", members: ["문화행사", "행사/축제"] },
  { id: "etc", label: "기타", members: ["기타"] }
] as const;

export type CategoryGroupId = (typeof CATEGORY_GROUPS)[number]["id"];

const GROUP_BY_CATEGORY = new Map<string, CategoryGroupId>(
  CATEGORY_GROUPS.flatMap((group) => group.members.map((member) => [member, group.id] as const))
);

/** 목록에 없는 새 분류가 와도 버리지 않고 기타로 보낸다. */
export function categoryGroupOf(event: PublicEvent): CategoryGroupId {
  return GROUP_BY_CATEGORY.get(event.category) ?? "etc";
}
