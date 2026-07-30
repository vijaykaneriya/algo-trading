import type { PipeTransform } from '@angular/core';
import { Pipe } from '@angular/core';
import { formatCurrencyCompact } from '@shared/utilities/currency.utils';

@Pipe({ name: 'currencyCompact', standalone: true })
export class CurrencyCompactPipe implements PipeTransform {
  transform(value: number | null | undefined, currency = 'INR'): string {
    if (value === null || value === undefined) {
      return '—';
    }
    return formatCurrencyCompact(value, currency);
  }
}
