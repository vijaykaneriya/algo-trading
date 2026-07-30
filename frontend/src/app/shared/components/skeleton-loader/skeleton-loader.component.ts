import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { NgClass } from '@angular/common';

export type SkeletonShape = 'text' | 'rect' | 'circle';

/** Animated content placeholder for anything still loading — shown instead of a spinner when the final layout's approximate shape is already known (e.g. a table row, a card). */
@Component({
  selector: 'app-skeleton-loader',
  standalone: true,
  imports: [NgClass],
  templateUrl: './skeleton-loader.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SkeletonLoaderComponent {
  readonly shape = input<SkeletonShape>('text');
  readonly width = input('100%');
  readonly height = input<string>();
  readonly count = input(1);

  protected readonly items = computed(() => Array.from({ length: this.count() }));

  protected readonly resolvedHeight = computed(() => {
    if (this.height()) {
      return this.height();
    }
    return this.shape() === 'circle' ? this.width() : this.shape() === 'rect' ? '100px' : '1em';
  });
}
