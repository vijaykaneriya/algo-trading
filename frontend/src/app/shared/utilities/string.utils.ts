/** Pure string helpers. */

export function truncate(value: string, maxLength: number, suffix = '…'): string {
  if (value.length <= maxLength) {
    return value;
  }
  return value.slice(0, Math.max(0, maxLength - suffix.length)) + suffix;
}

export function capitalize(value: string): string {
  if (!value) {
    return value;
  }
  return value.charAt(0).toUpperCase() + value.slice(1);
}

export function titleCase(value: string): string {
  return value.replace(/\w\S*/g, (word) => capitalize(word.toLowerCase()));
}

/** 'SNAKE_CASE' / 'kebab-case' -> 'Title Case' — mainly for rendering backend enum values (e.g. TradeStatus.TARGET_HIT). */
export function humanizeEnum(value: string): string {
  return titleCase(value.replace(/[_-]+/g, ' ').toLowerCase());
}

export function slugify(value: string): string {
  return value
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/(^-|-$)+/g, '');
}

export function isBlank(value: string | null | undefined): boolean {
  return !value || value.trim().length === 0;
}
