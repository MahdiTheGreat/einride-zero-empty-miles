// Store: syncs saved companies and recent searches with the backend API.
// Keeps local state for instant UI reactivity, fires-and-forgets backend calls.

import { apiSaveCompany, apiRemoveSaved, apiAddRecentSearch } from "@/lib/api";

export type SearchQuery = {
  from: string;
  to: string;
  date: string;
  truckType: string;
  capacity: string;
};

let recent: SearchQuery[] = [];
let saved: string[] = [];
const listeners = new Set<() => void>();

function notify() {
  listeners.forEach((l) => l());
}

export function getRecent() {
  return recent;
}

export function pushRecent(q: SearchQuery) {
  recent = [q, ...recent.filter((r) => !(r.from === q.from && r.to === q.to))].slice(0, 5);
  notify();
  // Fire-and-forget backend sync
  apiAddRecentSearch({
    from: q.from,
    to: q.to,
    date: q.date,
    truck_type: q.truckType,
    capacity: q.capacity,
  }).catch(() => {});
}

export function getSaved() {
  return saved;
}

export function setSavedIds(ids: string[]) {
  saved = ids;
  notify();
}

export function toggleSaved(id: string) {
  if (saved.includes(id)) {
    saved = saved.filter((s) => s !== id);
    notify();
    apiRemoveSaved(id).catch(() => {});
  } else {
    saved = [...saved, id];
    notify();
    apiSaveCompany(id).catch(() => {});
  }
}

export function isSaved(id: string) {
  return saved.includes(id);
}

export function subscribe(fn: () => void) {
  listeners.add(fn);
  return () => {
    listeners.delete(fn);
  };
}
