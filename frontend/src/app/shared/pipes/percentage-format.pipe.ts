import type { PipeTransform } from '@angular/core';
import { Pipe } from '@angular/core';
import { formatPercentage } from '@shared/utilities/percentage.utils';

@Pipe({ name: 'percentageFormat', standalone: true })
export class PercentageFormatPipe implements PipeTransform {
  transform(value: number | null | undefined, fractionDigits = 2): string {
    if (value === null || value === undefined) {
      return '—';
    }
    return formatPercentage(value, fractionDigits);
  }
}
