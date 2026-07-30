import { TestBed } from '@angular/core/testing';
import { FavoriteButtonComponent } from '@features/market-watch/components/favorite-button/favorite-button.component';

function setup(active = false) {
  TestBed.configureTestingModule({ imports: [FavoriteButtonComponent] });
  const fixture = TestBed.createComponent(FavoriteButtonComponent);
  fixture.componentRef.setInput('active', active);
  fixture.detectChanges();
  return fixture;
}

describe('FavoriteButtonComponent', () => {
  it('shows an outline star when inactive', () => {
    const inactive = setup(false);
    expect(inactive.nativeElement.querySelector('i').className).toContain('bi-star');
    expect(inactive.nativeElement.querySelector('i').className).not.toContain('bi-star-fill');
  });

  it('shows a filled star when active', () => {
    const active = setup(true);
    expect(active.nativeElement.querySelector('i').className).toContain('bi-star-fill');
  });

  it('emits toggled on click and stops the click from bubbling to a parent row', () => {
    const fixture = setup(false);
    let toggled = false;
    fixture.componentInstance.toggled.subscribe(() => (toggled = true));

    const parentClickSpy = jasmine.createSpy('parentClick');
    fixture.nativeElement.addEventListener('click', parentClickSpy);
    fixture.nativeElement.querySelector('button').click();

    expect(toggled).toBe(true);
    expect(parentClickSpy).not.toHaveBeenCalled();
  });

  it('reflects active state via aria-pressed for accessibility', () => {
    const fixture = setup(true);
    expect(fixture.nativeElement.querySelector('button').getAttribute('aria-pressed')).toBe('true');
  });
});
