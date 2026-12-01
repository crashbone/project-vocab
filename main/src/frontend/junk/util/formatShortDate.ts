// "28.11" for this year, "28.11.25" for earlier years.
export const formatShortDate = (date: Date) => {
  const pad = (n: number) => String(n).padStart(2, '0')
  const short = `${pad(date.getDate())}.${pad(date.getMonth() + 1)}`
  return date.getFullYear() === new Date().getFullYear()
    ? short
    : `${short}.${pad(date.getFullYear() % 100)}`
}
