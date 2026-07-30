import type { PipeTransform } from '@angular/core';
import { Pipe } from '@angular/core';
import { humanizeEnum } from '@shared/utilities/string.utils';

/** Renders a backend enum-style string (e.g. TradeStatus 'TARGET_HIT') as 'Target Hit'. */
@Pipe({ name: 'humanizeEnum', standalone: true })
export class HumanizeEnumPipe implements PipeTransform {
  transform(value: string | null | undefined): string {
    if (!value) {
      return '';
    }
    return humanizeEnum(value);
  }
}
