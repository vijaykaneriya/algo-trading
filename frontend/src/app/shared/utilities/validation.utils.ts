/**
 * Pure validation predicates — plain functions returning boolean, usable
 * anywhere (not just reactive forms). Angular Validator/ValidatorFn
 * wrappers around some of these live in shared/validators, for use with
 * FormControl directly.
 */

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function isValidEmail(value: string): boolean {
  return EMAIL_PATTERN.test(value);
}

export function isInRange(value: number, min: number, max: number): boolean {
  return value >= min && value <= max;
}

export function isPositive(value: number): boolean {
  return value > 0;
}

export function hasMinLength(value: string, minLength: number): boolean {
  return value.length >= minLength;
}

export function hasMaxLength(value: string, maxLength: number): boolean {
  return value.length <= maxLength;
}
