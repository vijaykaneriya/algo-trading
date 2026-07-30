import { TestBed } from '@angular/core/testing';

import { StrategyMetadataFormComponent } from '@features/strategy-builder/components/strategy-metadata-form/strategy-metadata-form.component';
import type { StrategyMetadata } from '@features/strategy-builder/models/strategy-definition.model';

const METADATA: StrategyMetadata = {
  author: 'tester',
  tags: ['a', 'b'],
  supportedExchanges: ['NSE'],
  supportedProducts: [],
  supportedTimeframes: [],
  paperEnabled: true,
  liveEnabled: false,
  priority: 3,
};

function setup(metadata = METADATA) {
  TestBed.configureTestingModule({ imports: [StrategyMetadataFormComponent] });
  const fixture = TestBed.createComponent(StrategyMetadataFormComponent);
  fixture.componentRef.setInput('metadata', metadata);
  fixture.detectChanges();
  return fixture;
}

describe('StrategyMetadataFormComponent', () => {
  it('populates the form from the input metadata, joining arrays as CSV', () => {
    const fixture = setup();
    expect((fixture.nativeElement.querySelector('#meta-author') as HTMLInputElement).value).toBe('tester');
    expect((fixture.nativeElement.querySelector('#meta-tags') as HTMLInputElement).value).toBe('a, b');
    expect((fixture.nativeElement.querySelector('#meta-priority') as HTMLInputElement).value).toBe('3');
  });

  it('emits changed with parsed CSV arrays on edit', () => {
    const fixture = setup();
    let emitted: StrategyMetadata | undefined;
    fixture.componentInstance.changed.subscribe((v) => (emitted = v));

    const tagsInput = fixture.nativeElement.querySelector('#meta-tags') as HTMLInputElement;
    tagsInput.value = 'x, y, z';
    tagsInput.dispatchEvent(new Event('input'));

    expect(emitted?.tags).toEqual(['x', 'y', 'z']);
  });

  it('does not re-emit changed when the input metadata itself changes externally', () => {
    const fixture = setup();
    let emitCount = 0;
    fixture.componentInstance.changed.subscribe(() => emitCount++);

    fixture.componentRef.setInput('metadata', { ...METADATA, author: 'someone-else' });
    fixture.detectChanges();

    expect(emitCount).toBe(0);
  });
});
