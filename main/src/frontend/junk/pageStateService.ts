// Page state storage. 'local' = persistent (draft), 'session' = lives as long as the tab
// (page states are restored on reload, the dashboard scroll on every return).
type StorageKind = 'local' | 'session';

export const PAGE_STATE_KEYS = {
  draft: 'pageState:draft',
  dashboard: 'pageState:dashboard',
  words: (pageId: number | string) => `pageState:words:${pageId}`,
  multipleChoice: (pageId: number | string) => `pageState:multipleChoice:${pageId}`,
};

function storage(kind: StorageKind): Storage {
  return kind === 'local' ? localStorage : sessionStorage;
}

export function savePageState(key: string, value: unknown, kind: StorageKind): void {
  try {
    storage(kind).setItem(key, JSON.stringify(value));
  } catch {
    // storage full / blocked: skip silently
  }
}

export function loadPageState<T>(key: string, kind: StorageKind): T | null {
  try {
    const raw = storage(kind).getItem(key);
    return raw === null ? null : (JSON.parse(raw) as T);
  } catch {
    return null;
  }
}

export function clearPageState(key: string, kind: StorageKind): void {
  try {
    storage(kind).removeItem(key);
  } catch {
    // yoksay
  }
}
