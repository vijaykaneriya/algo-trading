import type { PipeTransform } from '@angular/core';
import { Pipe } from '@angular/core';
import { formatRelativeTime } from '@shared/utilities/date.utils';

@Pipe({ name: 'relativeTime', standalone: true })
export class RelativeTimePipe implements PipeTransform {
  transform(value: string | number | Date | null | undefined): string {
    if (!value) {
      return '—';
    }
    return formatRelativeTime(value);
  }
}
