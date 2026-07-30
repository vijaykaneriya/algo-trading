/** Pure object helpers. Generic — no domain-model knowledge. */

export function isEmptyObject(value: object): boolean {
  return Object.keys(value).length === 0;
}

export function pick<T extends object, K extends keyof T>(source: T, keys: K[]): Pick<T, K> {
  const result = {} as Pick<T, K>;
  for (const key of keys) {
    if (key in source) {
      result[key] = source[key];
    }
  }
  return result;
}

export function omit<T extends object, K extends keyof T>(source: T, keys: K[]): Omit<T, K> {
  const result = { ...source };
  for (const key of keys) {
    delete result[key];
  }
  return result;
}

/** Drops null/undefined values — handy before sending a partial-update body to the API. */
export function compact<T extends object>(source: T): Partial<T> {
  const result: Partial<T> = {};
  for (const key of Object.keys(source) as (keyof T)[]) {
    const value = source[key];
    if (value !== null && value !== undefined) {
      result[key] = value;
    }
  }
  return result;
}

export function deepClone<T>(value: T): T {
  return structuredClone(value);
}
