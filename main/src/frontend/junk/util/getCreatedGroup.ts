// Date groups for the dashboard's page list, from newest to oldest. Rolling windows, not calendar periods.
export const CREATED_GROUPS = ['Today', 'Yesterday', 'Last 7 days', 'Last 30 days', 'Last 12 months', 'Older'] as const

export const getCreatedGroup = (createdAt: number): (typeof CREATED_GROUPS)[number] => {
  const now = new Date()
  const startOfDay = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime()
  const DAY = 24 * 60 * 60 * 1000

  if (createdAt >= startOfDay) return 'Today'
  if (createdAt >= startOfDay - DAY) return 'Yesterday'
  if (createdAt >= startOfDay - 7 * DAY) return 'Last 7 days'
  if (createdAt >= startOfDay - 30 * DAY) return 'Last 30 days'
  if (createdAt >= startOfDay - 365 * DAY) return 'Last 12 months'
  return 'Older'
}
