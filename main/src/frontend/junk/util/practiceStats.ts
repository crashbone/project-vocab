// Pure calculations over practice sessions (no imports, so they can run on their own).

export type PracticeSession = {
  id: number
  pageId: number
  startedAt: number // ms
  endedAt: number // ms
  durationSeconds: number // visible time only
}

export type PracticeSessionJSON = {
  id: number
  page_id: number
  started_at: string // ISO 8601
  last_active_at: string // ISO 8601
  duration_seconds: number
}

export const toPracticeSession = (json: PracticeSessionJSON): PracticeSession => ({
  id: json.id,
  pageId: json.page_id,
  startedAt: new Date(json.started_at).getTime(),
  endedAt: new Date(json.last_active_at).getTime(),
  durationSeconds: json.duration_seconds,
})

// "Frequent" window: walking back from the newest session, it ends where one page more than
// FREQUENT_WINDOW_PAGES would appear, but never before FREQUENT_WINDOW_MIN_SESSIONS sessions.
export const FREQUENT_WINDOW_PAGES = 5
export const FREQUENT_WINDOW_MIN_SESSIONS = 20

// Page ids of the window: most sessions first, ties by total time, then by the newest session.
export const rankFrequentPages = (sessions: PracticeSession[]): number[] => {
  const newestFirst = [...sessions].sort((a, b) => b.endedAt - a.endedAt)
  // Insertion order = newest session first; the stable sort keeps it for full ties.
  const totals = new Map<number, { count: number, seconds: number }>()
  for (const [i, session] of newestFirst.entries()) {
    let total = totals.get(session.pageId)
    if (!total) {
      if (i >= FREQUENT_WINDOW_MIN_SESSIONS && totals.size >= FREQUENT_WINDOW_PAGES) break
      total = { count: 0, seconds: 0 }
      totals.set(session.pageId, total)
    }
    total.count++
    total.seconds += session.durationSeconds
  }
  return [...totals].sort(([, a], [, b]) => b.count - a.count || b.seconds - a.seconds).map(([pageId]) => pageId)
}

// The local calendar day (user's time zone) on which the newest session ended, and the time practiced on it.
// A session that started before that midnight only counts with the part that can belong to the day.
export const lastPracticeDay = (sessions: PracticeSession[]): { endedAt: number, seconds: number } | undefined => {
  if (sessions.length === 0) return undefined
  const endedAt = Math.max(...sessions.map(s => s.endedAt))
  const dayStart = new Date(endedAt).setHours(0, 0, 0, 0)
  const seconds = sessions
    .filter(s => s.endedAt >= dayStart)
    .reduce((sum, s) => sum + Math.min(s.durationSeconds, Math.floor((s.endedAt - dayStart) / 1000)), 0)
  return { endedAt, seconds }
}

// 45 sec / 12 min / 1 h / 1 h 5 min
export const formatDuration = (seconds: number): string => {
  if (seconds < 60) return `${seconds} sec`
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) return `${minutes} min`
  const rest = minutes % 60
  return rest === 0 ? `${Math.floor(minutes / 60)} h` : `${Math.floor(minutes / 60)} h ${rest} min`
}
