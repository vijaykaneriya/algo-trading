import { ChangeDetectionStrategy, Component, booleanAttribute, input, output } from '@angular/core';

/** A star toggle — owns no favorite state itself, purely reflects `active` and emits `toggled` for the caller (`WatchlistService` via a parent component) to act on. */
@Component({
  selector: 'app-favorite-button',
  standalone: true,
  templateUrl: './favorite-button.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class FavoriteButtonComponent {
  readonly active = input(false, { transform: booleanAttribute });

  readonly toggled = output<void>();

  protected onClick(event: MouseEvent): void {
    event.stopPropagation();
    this.toggled.emit();
  }
}
