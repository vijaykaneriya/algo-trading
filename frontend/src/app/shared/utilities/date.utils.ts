/** Pure date helpers. No trading-calendar/market-hours logic here — that's a future feature module's concern, not this foundation's. */

export function formatDate(value: Date | string | number, options: Intl.DateTimeFormatOptions = {}): string {
  const date = toDate(value);
  return new Intl.DateTimeFormat('en-IN', { day: '2-digit', month: 'short', year: 'numeric', ...options }).format(
    date,
  );
}

export function formatDateTime(value: Date | string | number): string {
  return formatDate(value, { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true });
}

export function formatTime(value: Date | string | number): string {
  const date = toDate(value);
  return new Intl.DateTimeFormat('en-IN', { hour: '2-digit', minute: '2-digit', hour12: true }).format(date);
}

export function isToday(value: Date | string | number): boolean {
  const date = toDate(value);
  const now = new Date();
  return (
    date.getFullYear() === now.getFullYear() &&
    date.getMonth() === now.getMonth() &&
    date.getDate() === now.getDate()
  );
}

export function addDays(value: Date | string | number, days: number): Date {
  const date = toDate(value);
  const result = new Date(date);
  result.setDate(result.getDate() + days);
  return result;
}

export function daysBetween(from: Date | string | number, to: Date | string | number): number {
  const msPerDay = 1000 * 60 * 60 * 24;
  return Math.round((toDate(to).getTime() - toDate(from).getTime()) / msPerDay);
}

/** "2m ago" / "3h ago" / "5d ago" style relative time — for recent-activity rows (events/trades/orders) where a compact freshness cue matters more than a precise timestamp. Falls back to formatDate() past a week, since "42d ago" stops being useful. */
export function formatRelativeTime(value: Date | string | number, now: Date | string | number = new Date()): string {
  const date = toDate(value);
  const seconds = Math.max(0, Math.round((toDate(now).getTime() - date.getTime()) / 1000));

  if (seconds < 60) {
    return 'just now';
  }
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) {
    return `${minutes}m ago`;
  }
  const hours = Math.round(minutes / 60);
  if (hours < 24) {
    return `${hours}h ago`;
  }
  const days = Math.round(hours / 24);
  if (days < 7) {
    return `${days}d ago`;
  }
  return formatDate(date);
}

function toDate(value: Date | string | number): Date {
  return value instanceof Date ? value : new Date(value);
}
