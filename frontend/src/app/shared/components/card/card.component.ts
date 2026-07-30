import { ChangeDetectionStrategy, Component, input, booleanAttribute } from '@angular/core';

/**
 * Thin wrapper around Bootstrap's `.card` — header/footer are optional
 * content projection slots (only rendered if the caller provides
 * matching content), so a plain body-only card needs no extra markup.
 */
@Component({
  selector: 'app-card',
  standalone: true,
  templateUrl: './card.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CardComponent {
  readonly title = input<string>();
  readonly noPadding = input(false, { transform: booleanAttribute });
}
