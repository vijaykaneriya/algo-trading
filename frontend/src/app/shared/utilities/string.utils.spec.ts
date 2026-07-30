import { capitalize, humanizeEnum, isBlank, slugify, titleCase, truncate } from '@shared/utilities/string.utils';

describe('string.utils', () => {
  it('truncate shortens and appends the suffix only when needed', () => {
    expect(truncate('hello world', 20)).toBe('hello world');
    expect(truncate('hello world', 8)).toBe('hello w…');
  });

  it('capitalize upper-cases only the first character', () => {
    expect(capitalize('hello')).toBe('Hello');
    expect(capitalize('')).toBe('');
  });

  it('titleCase capitalizes every word', () => {
    expect(titleCase('hello world')).toBe('Hello World');
  });

  it('humanizeEnum turns SNAKE_CASE/kebab-case into Title Case', () => {
    expect(humanizeEnum('TARGET_HIT')).toBe('Target Hit');
    expect(humanizeEnum('stop-loss-hit')).toBe('Stop Loss Hit');
  });

  it('slugify produces a URL-safe, lowercase, hyphenated string', () => {
    expect(slugify('Hello, World! 123')).toBe('hello-world-123');
  });

  it('isBlank treats null/undefined/whitespace-only as blank', () => {
    expect(isBlank(null)).toBe(true);
    expect(isBlank(undefined)).toBe(true);
    expect(isBlank('   ')).toBe(true);
    expect(isBlank('x')).toBe(false);
  });
});
