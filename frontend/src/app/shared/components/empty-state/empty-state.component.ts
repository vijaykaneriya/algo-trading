import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/** Generic "nothing here yet" placeholder — an icon, a message, and an optional `[empty-state-action]` projection slot. No business copy baked in; every caller supplies its own message. */
@Component({
  selector: 'app-empty-state',
  standalone: true,
  templateUrl: './empty-state.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EmptyStateComponent {
  readonly icon = input('bi-inbox');
  readonly title = input('Nothing to show');
  readonly message = input<string>();
}
