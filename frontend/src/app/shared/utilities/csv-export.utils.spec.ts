import { escapeCsvCell, toCsv } from '@shared/utilities/csv-export.utils';
import type { CsvColumn } from '@shared/utilities/csv-export.utils';

describe('csv-export.utils', () => {
  describe('escapeCsvCell', () => {
    it('leaves plain values unchanged', () => {
      expect(escapeCsvCell('plain')).toBe('plain');
    });

    it('quotes and escapes a value containing a comma', () => {
      expect(escapeCsvCell('a,b')).toBe('"a,b"');
    });

    it('quotes and doubles internal quotes', () => {
      expect(escapeCsvCell('say "hi"')).toBe('"say ""hi"""');
    });

    it('quotes a value containing a newline', () => {
      expect(escapeCsvCell('line1\nline2')).toBe('"line1\nline2"');
    });
  });

  describe('toCsv', () => {
    interface Row {
      name: string;
      value: number;
    }
    const columns: CsvColumn<Row>[] = [
      { header: 'Name', value: (r) => r.name },
      { header: 'Value', value: (r) => String(r.value) },
    ];

    it('produces a header row plus one row per input row', () => {
      const csv = toCsv<Row>([{ name: 'A', value: 1 }, { name: 'B', value: 2 }], columns);
      expect(csv.split('\n')).toEqual(['Name,Value', 'A,1', 'B,2']);
    });

    it('returns just a header row for an empty list', () => {
      expect(toCsv<Row>([], columns).split('\n')).toEqual(['Name,Value']);
    });

    it('escapes cells that need it', () => {
      const csv = toCsv<Row>([{ name: 'A, Inc.', value: 1 }], columns);
      expect(csv.split('\n')[1]).toBe('"A, Inc.",1');
    });
  });
});
