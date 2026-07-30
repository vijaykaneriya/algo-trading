import { chunk, groupBy, sortBy, unique, uniqueBy } from '@shared/utilities/array.utils';

describe('array.utils', () => {
  it('groupBy buckets items by the derived key', () => {
    const result = groupBy([1, 2, 3, 4, 5], (n) => (n % 2 === 0 ? 'even' : 'odd'));
    expect(result['even']).toEqual([2, 4]);
    expect(result['odd']).toEqual([1, 3, 5]);
  });

  it('sortBy sorts ascending by default and reverses for desc', () => {
    const items = [{ n: 3 }, { n: 1 }, { n: 2 }];
    expect(sortBy(items, (i) => i.n).map((i) => i.n)).toEqual([1, 2, 3]);
    expect(sortBy(items, (i) => i.n, 'desc').map((i) => i.n)).toEqual([3, 2, 1]);
  });

  it('sortBy does not mutate the input array', () => {
    const items = [3, 1, 2];
    sortBy(items, (n) => n);
    expect(items).toEqual([3, 1, 2]);
  });

  it('unique removes duplicate primitives', () => {
    expect(unique([1, 2, 2, 3, 1])).toEqual([1, 2, 3]);
  });

  it('uniqueBy removes duplicates by a derived key, keeping the first occurrence', () => {
    const items = [
      { id: 1, v: 'a' },
      { id: 2, v: 'b' },
      { id: 1, v: 'c' },
    ];
    expect(uniqueBy(items, (i) => i.id)).toEqual([
      { id: 1, v: 'a' },
      { id: 2, v: 'b' },
    ]);
  });

  it('chunk splits into fixed-size groups, last one possibly smaller', () => {
    expect(chunk([1, 2, 3, 4, 5], 2)).toEqual([[1, 2], [3, 4], [5]]);
  });

  it('chunk throws for a non-positive size', () => {
    expect(() => chunk([1, 2], 0)).toThrow();
  });
});
