// Windows-style date groups for the dashboard's page list, from newest to oldest.
export const CREATED_GROUPS = ['Today', 'Yesterday', 'This week', 'This month', 'This year', 'Older'] as const

export const getCreatedGroup = (createdAt: number): (typeof CREATED_GROUPS)[number] => {
  const now = new Date()
  const startOfDay = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime()
  const DAY = 24 * 60 * 60 * 1000
  const weekStart = startOfDay - ((now.getDay() + 6) % 7) * DAY // Monday

  if (createdAt >= startOfDay) return 'Today'
  if (createdAt >= startOfDay - DAY) return 'Yesterday'
  if (createdAt >= weekStart) return 'This week'
  if (createdAt >= new Date(now.getFullYear(), now.getMonth(), 1).getTime()) return 'This month'
  if (createdAt >= new Date(now.getFullYear(), 0, 1).getTime()) return 'This year'
  return 'Older'
}
