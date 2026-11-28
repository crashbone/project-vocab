import { formatDuration } from './practiceStats'

// Greeting line on the dashboard. Same steps as getDateTitle.ts
// (day / month / year), but phrased to read inside a sentence.
// seconds: time practiced on that day, shown for today and yesterday.
export const getPracticeGapText = (date: Date | undefined, seconds?: number): string => {
  if (!date) {
    return "Let's start practicing!"
  }

  const now = new Date()
  const dayDifference = now.getDate() - date.getDate()
  const monthDifference = now.getMonth() - date.getMonth()
  const yearDifference = now.getFullYear() - date.getFullYear()

  const since = (amount: string) => `It's been ${amount} since you practiced!`
  const amount = seconds === undefined ? '' : `${formatDuration(seconds)} `

  // Calendar days in local time, so "yesterday" also works across a month or year boundary.
  const calendarDays = Math.round((new Date(now).setHours(0, 0, 0, 0) - new Date(date).setHours(0, 0, 0, 0)) / 86_400_000)
  if (calendarDays < 1) {
    return `You practiced ${amount}today, keep it going!`
  }
  if (calendarDays === 1) {
    return `You practiced ${amount}yesterday, nice going!`
  }
  if (calendarDays < 28) {
    return since(`${calendarDays} days`)
  }

  if (yearDifference < 1) {
    if (monthDifference < 1) {
      return since(`${dayDifference} days`)
    }
    if (monthDifference === 1) {
      return since('a month')
    }
    return since(`${monthDifference} months`)
  }
  if (yearDifference === 1) {
    return since('a year')
  }
  return since(`${yearDifference} years`)
}
