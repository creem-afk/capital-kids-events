import { CATEGORY_GROUPS } from "../categories";
import type { EventFilters, Region } from "../types";

const REGIONS: Region[] = ["서울", "경기", "인천"];

interface FilterPanelProps {
  filters: EventFilters;
  onChange: (filters: EventFilters) => void;
  districts: string[];
}

export default function FilterPanel({ filters, onChange, districts }: FilterPanelProps) {
  return (
    <section className="filter-panel" aria-label="행사 필터">
      <label>검색
        <input
          type="search"
          value={filters.query}
          placeholder="행사명·장소"
          onChange={(event) => onChange({ ...filters, query: event.target.value })}
        />
      </label>
      <fieldset className="region-picker">
        <legend>지역</legend>
        {REGIONS.map((region) => {
          const active = filters.regions.includes(region);
          return (
            <button
              key={region}
              type="button"
              className={`region-chip${active ? " active" : ""}`}
              aria-pressed={active}
              onClick={() =>
                onChange({
                  ...filters,
                  regions: active
                    ? filters.regions.filter((value) => value !== region)
                    : [...filters.regions, region],
                  district: "all"
                })
              }
            >{region}</button>
          );
        })}
        {filters.regions.length > 0 && (
          <button
            type="button"
            className="region-chip clear"
            onClick={() => onChange({ ...filters, regions: [], district: "all" })}
          >전체</button>
        )}
      </fieldset>
      <label>시·군·구
        <select
          value={filters.district}
          onChange={(event) => onChange({ ...filters, district: event.target.value })}
        >
          <option value="all">전체</option>
          {districts.map((district) => <option key={district}>{district}</option>)}
        </select>
      </label>
      <label>유형
        <select
          value={filters.category}
          onChange={(event) =>
            onChange({ ...filters, category: event.target.value as EventFilters["category"] })
          }
        >
          <option value="all">전체</option>
          {CATEGORY_GROUPS.map((group) => (
            <option key={group.id} value={group.id}>{group.label}</option>
          ))}
        </select>
      </label>
      <label>학년
        <select value={filters.grade} onChange={(event) => onChange({ ...filters, grade: event.target.value })}>
          <option value="all">전체</option><option value="lower_elementary">초등 저학년</option>
          <option value="upper_elementary">초등 고학년</option><option value="all_elementary">초등 전 학년</option>
          <option value="elementary_unspecified">초등(학년 미상)</option>
          <option value="family">가족</option>
        </select>
      </label>
      <label>가격
        <select value={filters.price} onChange={(event) => onChange({ ...filters, price: event.target.value as EventFilters["price"] })}>
          <option value="all">전체</option><option value="free">무료</option>
          <option value="paid">유료</option><option value="unknown">확인 필요</option>
        </select>
      </label>
      <label>예약 상태
        <select value={filters.booking} onChange={(event) => onChange({ ...filters, booking: event.target.value as EventFilters["booking"] })}>
          <option value="active">접수 중·예정</option>
          <option value="open_now">지금 신청 가능</option>
          <option value="upcoming">예약 시작 전</option>
          <option value="all">전체(마감 포함)</option>
        </select>
      </label>
      <label>정렬
        <select value={filters.sort} onChange={(event) => onChange({ ...filters, sort: event.target.value as EventFilters["sort"] })}>
          <option value="action">추천 행동순</option>
          <option value="booking_close">예약 마감순</option>
          <option value="booking_open">예약 시작순</option>
          <option value="event_start">행사 시작순</option>
        </select>
      </label>
    </section>
  );
}
