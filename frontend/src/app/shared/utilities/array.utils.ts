/** Pure array helpers. Generic — no domain-model knowledge. */

export function groupBy<T, K extends PropertyKey>(items: T[], keyFn: (item: T) => K): Record<K, T[]> {
  const result = {} as Record<K, T[]>;
  for (const item of items) {
    const key = keyFn(item);
    (result[key] ??= []).push(item);
  }
  return result;
}

export function sortBy<T>(items: T[], keyFn: (item: T) => string | number, direction: 'asc' | 'desc' = 'asc'): T[] {
  const sorted = [...items].sort((a, b) => {
    const left = keyFn(a);
    const right = keyFn(b);
    if (left < right) return -1;
    if (left > right) return 1;
    return 0;
  });
  return direction === 'asc' ? sorted : sorted.reverse();
}

export function unique<T>(items: T[]): T[] {
  return Array.from(new Set(items));
}

export function uniqueBy<T, K>(items: T[], keyFn: (item: T) => K): T[] {
  const seen = new Set<K>();
  return items.filter((item) => {
    const key = keyFn(item);
    if (seen.has(key)) {
      return false;
    }
    seen.add(key);
    return true;
  });
}

export function chunk<T>(items: T[], size: number): T[][] {
  if (size <= 0) {
    throw new Error('chunk: size must be greater than 0');
  }
  const result: T[][] = [];
  for (let i = 0; i < items.length; i += size) {
    result.push(items.slice(i, i + size));
  }
  return result;
}

export function isEmpty<T>(items: readonly T[] | null | undefined): boolean {
  return !items || items.length === 0;
}
