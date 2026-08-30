import type { EventFilters } from "../types";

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
      <label>지역
        <select
          value={filters.region}
          onChange={(event) => onChange({
            ...filters,
            region: event.target.value as EventFilters["region"],
            district: "all"
          })}
        >
          <option value="all">전체</option><option value="서울">서울</option>
          <option value="경기">경기</option><option value="인천">인천</option>
        </select>
      </label>
      <label>시·군·구
        <select
          value={filters.district}
          onChange={(event) => onChange({ ...filters, district: event.target.value })}
        >
          <option value="all">전체</option>
          {districts.map((district) => <option key={district}>{district}</option>)}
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
