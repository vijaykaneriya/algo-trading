import { ChangeDetectionStrategy, Component, effect, inject, input, output } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule } from '@angular/forms';

import { InfoIconComponent } from '@shared/components/info-icon/info-icon.component';
import type { StrategyMetadata } from '@features/strategy-builder/models/strategy-definition.model';

interface MetadataFormValue {
  author: string;
  tagsCsv: string;
  supportedExchangesCsv: string;
  supportedProductsCsv: string;
  supportedTimeframesCsv: string;
  paperEnabled: boolean;
  liveEnabled: boolean;
  priority: number;
}

function toCsv(values: string[]): string {
  return values.join(', ');
}

function parseCsv(csv: string): string[] {
  return csv
    .split(',')
    .map((s) => s.trim())
    .filter((s) => s.length > 0);
}

function toFormValue(metadata: StrategyMetadata): MetadataFormValue {
  return {
    author: metadata.author ?? '',
    tagsCsv: toCsv(metadata.tags),
    supportedExchangesCsv: toCsv(metadata.supportedExchanges),
    supportedProductsCsv: toCsv(metadata.supportedProducts),
    supportedTimeframesCsv: toCsv(metadata.supportedTimeframes),
    paperEnabled: metadata.paperEnabled,
    liveEnabled: metadata.liveEnabled,
    priority: metadata.priority,
  };
}

function fromFormValue(value: MetadataFormValue): StrategyMetadata {
  return {
    author: value.author.trim() || null,
    tags: parseCsv(value.tagsCsv),
    supportedExchanges: parseCsv(value.supportedExchangesCsv),
    supportedProducts: parseCsv(value.supportedProductsCsv),
    supportedTimeframes: parseCsv(value.supportedTimeframesCsv),
    paperEnabled: value.paperEnabled,
    liveEnabled: value.liveEnabled,
    priority: value.priority,
  };
}

/** Reactive Form, same `toFormValue()`/`fromFormValue()` + `effect()`-resync convention as `ConfigurationTabComponent` (Risk Center) — the established pattern for editing a structured object in this codebase. Emits on every valid change (`valueChanges`), not behind a Save button — the parent (`StrategyEditorComponent`) owns the actual Save Draft action and its own dirty-tracking. */
@Component({
  selector: 'app-strategy-metadata-form',
  standalone: true,
  imports: [ReactiveFormsModule, InfoIconComponent],
  templateUrl: './strategy-metadata-form.component.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StrategyMetadataFormComponent {
  readonly metadata = input.required<StrategyMetadata>();

  readonly changed = output<StrategyMetadata>();

  private readonly fb = inject(NonNullableFormBuilder);

  protected readonly form = this.fb.group({
    author: this.fb.control(''),
    tagsCsv: this.fb.control(''),
    supportedExchangesCsv: this.fb.control(''),
    supportedProductsCsv: this.fb.control(''),
    supportedTimeframesCsv: this.fb.control(''),
    paperEnabled: this.fb.control(true),
    liveEnabled: this.fb.control(false),
    priority: this.fb.control(0),
  });

  constructor() {
    effect(() => this.form.reset(toFormValue(this.metadata()), { emitEvent: false }));
    this.form.valueChanges.subscribe(() => this.changed.emit(fromFormValue(this.form.getRawValue())));
  }
}
