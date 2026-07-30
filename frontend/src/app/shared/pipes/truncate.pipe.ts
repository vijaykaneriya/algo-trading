import type { PipeTransform } from '@angular/core';
import { Pipe } from '@angular/core';
import { truncate } from '@shared/utilities/string.utils';

@Pipe({ name: 'truncate', standalone: true })
export class TruncatePipe implements PipeTransform {
  transform(value: string | null | undefined, maxLength = 50): string {
    if (!value) {
      return '';
    }
    return truncate(value, maxLength);
  }
}
