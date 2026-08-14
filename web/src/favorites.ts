export const FAVORITES_KEY = "capital-events:favorites:v1";

function saveFavoriteIds(storage: Storage, ids: Set<string>): void {
  storage.setItem(FAVORITES_KEY, JSON.stringify([...ids].sort()));
}

export function loadFavoriteIds(storage: Storage): Set<string> {
  try {
    const raw = storage.getItem(FAVORITES_KEY);
    if (!raw) return new Set();
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return new Set();
    return new Set(parsed.filter((item): item is string => typeof item === "string"));
  } catch {
    return new Set();
  }
}

export function toggleFavorite(storage: Storage, id: string): Set<string> {
  const ids = loadFavoriteIds(storage);
  if (ids.has(id)) ids.delete(id);
  else ids.add(id);
  saveFavoriteIds(storage, ids);
  return ids;
}

export function pruneFavoriteIds(storage: Storage, validIds: Set<string>): Set<string> {
  const pruned = new Set([...loadFavoriteIds(storage)].filter((id) => validIds.has(id)));
  saveFavoriteIds(storage, pruned);
  return pruned;
}
