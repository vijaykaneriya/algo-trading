import { TestBed } from '@angular/core/testing';

import { BlockPaletteComponent } from '@features/strategy-builder/components/block-palette/block-palette.component';
import { EXIT_RULE_CATALOG } from '@features/strategy-builder/constants/rule-catalog.constants';

function setup() {
  TestBed.configureTestingModule({ imports: [BlockPaletteComponent] });
  const fixture = TestBed.createComponent(BlockPaletteComponent);
  fixture.componentRef.setInput('catalog', EXIT_RULE_CATALOG);
  fixture.detectChanges();
  return fixture;
}

describe('BlockPaletteComponent', () => {
  it('the menu is closed by default', () => {
    const fixture = setup();
    expect(fixture.nativeElement.querySelector('.dropdown-menu')).toBeFalsy();
  });

  it('opens the menu on toggle, listing every catalog entry', () => {
    const fixture = setup();
    (fixture.nativeElement.querySelector('button') as HTMLButtonElement).click();
    fixture.detectChanges();

    const items = fixture.nativeElement.querySelectorAll('.dropdown-item');
    expect(items.length).toBe(EXIT_RULE_CATALOG.length);
  });

  it('emits blockTypeSelected and closes the menu on item click', () => {
    const fixture = setup();
    let emitted: string | undefined;
    fixture.componentInstance.blockTypeSelected.subscribe((type) => (emitted = type));

    (fixture.nativeElement.querySelector('button') as HTMLButtonElement).click();
    fixture.detectChanges();
    (fixture.nativeElement.querySelector('.dropdown-item') as HTMLButtonElement).click();
    fixture.detectChanges();

    expect(emitted).toBe(EXIT_RULE_CATALOG[0].type);
    expect(fixture.nativeElement.querySelector('.dropdown-menu')).toBeFalsy();
  });
});
