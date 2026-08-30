import { useEffect, useState } from "react";

import type { PublicEvent } from "../types";
import EventCard from "./EventCard";

interface EventListProps {
  events: PublicEvent[];
  favorites: Set<string>;
  onFavorite: (id: string) => void;
}

/** 400장 가까운 카드를 한 번에 그리면 휴대폰에서 첫 화면이 느려진다. */
const PAGE_SIZE = 30;

export default function EventList({ events, favorites, onFavorite }: EventListProps) {
  const [visible, setVisible] = useState(PAGE_SIZE);

  // 필터·날짜가 바뀌면 목록이 통째로 달라지므로 다시 처음부터 보여준다.
  useEffect(() => setVisible(PAGE_SIZE), [events]);

  if (events.length === 0) {
    return <p className="empty-state">조건에 맞는 행사가 없습니다. 날짜나 필터를 바꿔보세요.</p>;
  }

  const shown = events.slice(0, visible);
  const remaining = events.length - shown.length;

  return (
    <>
      <section className="event-list" aria-label="행사 목록" aria-live="polite">
        {shown.map((event) => (
          <EventCard
            key={event.id}
            event={event}
            favorite={favorites.has(event.id)}
            onFavorite={onFavorite}
          />
        ))}
      </section>
      {remaining > 0 && (
        <button
          className="more-button"
          type="button"
          onClick={() => setVisible((count) => count + PAGE_SIZE)}
        >
          더보기 ({remaining}개 남음)
        </button>
      )}
    </>
  );
}
