/** Days are text such as "2026-12-28", in the user's own time zone. */

const pad = (n: number) => String(n).padStart(2, '0');

const toText = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

function toDate(day: string): Date {
  const [y, m, d] = day.split('-').map(Number);
  return new Date(y, m - 1, d);
}

export const today = () => toText(new Date());

export function addDays(day: string, count: number): string {
  const d = toDate(day);
  d.setDate(d.getDate() + count);
  return toText(d);
}

export const weekday = (day: string) =>
  toDate(day).toLocaleDateString('en-US', { weekday: 'long' });

export const monthDay = (day: string, month: 'short' | 'long' = 'short') =>
  toDate(day).toLocaleDateString('en-US', { month, day: 'numeric' });

/** "This week", "Next week", or its dates. */
export function weekName(weekStart: string): string {
  const now = today();
  if (weekStart <= now && now < addDays(weekStart, 7)) return 'This week';
  const nextWeek = addDays(now, 7);
  if (weekStart <= nextWeek && nextWeek < addDays(weekStart, 7)) return 'Next week';
  return `Week of ${monthDay(weekStart)}`;
}
