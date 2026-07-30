import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/**
 * Small "i" glyph that shows explanatory text via the browser's native
 * `title` tooltip on hover/focus — no JS tooltip library, matching this
 * codebase's stated avoidance of bootstrap.bundle.js (see
 * ConfirmDialogComponent's own docstring: Bootstrap markup/classes only,
 * no JS bundle dependency). `tabindex="0"` makes it reachable (and its
 * tooltip triggerable) via keyboard, not just mouse hover.
 */
@Component({
  selector: 'app-info-icon',
  standalone: true,
  templateUrl: './info-icon.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class InfoIconComponent {
  readonly text = input.required<string>();
}
