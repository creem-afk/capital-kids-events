import type { PublicEvent } from "../types";
import EventCard from "./EventCard";

interface EventListProps {
  events: PublicEvent[];
  favorites: Set<string>;
  onFavorite: (id: string) => void;
}

export default function EventList({ events, favorites, onFavorite }: EventListProps) {
  if (events.length === 0) {
    return <p className="empty-state">조건에 맞는 행사가 없습니다. 날짜나 필터를 바꿔보세요.</p>;
  }
  return (
    <section className="event-list" aria-label="행사 목록" aria-live="polite">
      {events.map((event) => (
        <EventCard
          key={event.id}
          event={event}
          favorite={favorites.has(event.id)}
          onFavorite={onFavorite}
        />
      ))}
    </section>
  );
}
