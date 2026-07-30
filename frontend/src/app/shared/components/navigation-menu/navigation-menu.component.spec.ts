import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { NavigationMenuComponent } from '@shared/components/navigation-menu/navigation-menu.component';
import type { NavItem } from '@core/models/nav-item.model';

const ITEMS: NavItem[] = [
  { id: 'dashboard', label: 'Dashboard', icon: 'bi-speedometer2', route: '/dashboard' },
  { id: 'reports', label: 'Reports', route: '/reports', disabled: true },
  {
    id: 'market',
    label: 'Market',
    icon: 'bi-graph-up',
    children: [{ id: 'watch', label: 'Watch', route: '/market/watch' }],
  },
];

function setup(items: NavItem[] = ITEMS) {
  TestBed.configureTestingModule({
    imports: [NavigationMenuComponent],
    providers: [provideRouter([])],
  });
  const fixture = TestBed.createComponent(NavigationMenuComponent);
  fixture.componentRef.setInput('items', items);
  fixture.detectChanges();
  return fixture;
}

describe('NavigationMenuComponent', () => {
  it('renders one item per entry', () => {
    const fixture = setup();
    const listItems = fixture.nativeElement.querySelectorAll('li.navigation-menu__item');
    expect(listItems.length).toBe(ITEMS.length);
  });

  it('renders an enabled leaf as a real routerLink anchor', () => {
    const fixture = setup();
    const link: HTMLAnchorElement = fixture.nativeElement.querySelector('a.navigation-menu__link');
    expect(link).toBeTruthy();
    expect(link.textContent).toContain('Dashboard');
  });

  it('renders a disabled leaf as an inert span, not a link', () => {
    const fixture = setup();
    const disabled: HTMLElement = fixture.nativeElement.querySelector('.navigation-menu__link--disabled');
    expect(disabled).toBeTruthy();
    expect(disabled.tagName).not.toBe('A');
    expect(disabled.getAttribute('aria-disabled')).toBe('true');
  });

  it('a group renders as a button, not a link, and starts collapsed', () => {
    const fixture = setup();
    const groupButton: HTMLButtonElement = fixture.nativeElement.querySelector('button.navigation-menu__link--group');
    expect(groupButton).toBeTruthy();
    expect(groupButton.getAttribute('aria-expanded')).toBe('false');
    expect(fixture.nativeElement.querySelector('app-navigation-menu app-navigation-menu')).toBeFalsy();
  });

  it('clicking a group toggles its expanded state and reveals its children', () => {
    const fixture = setup();
    const groupButton: HTMLButtonElement = fixture.nativeElement.querySelector('button.navigation-menu__link--group');

    groupButton.click();
    fixture.detectChanges();
    expect(groupButton.getAttribute('aria-expanded')).toBe('true');
    expect(fixture.nativeElement.textContent).toContain('Watch');

    groupButton.click();
    fixture.detectChanges();
    expect(groupButton.getAttribute('aria-expanded')).toBe('false');
  });

  it('collapsed mode hides labels but keeps icons, and never renders expanded children', () => {
    const fixture = setup();
    fixture.componentRef.setInput('collapsed', true);
    fixture.detectChanges();

    expect(fixture.nativeElement.querySelector('.navigation-menu__label')).toBeFalsy();
    expect(fixture.nativeElement.querySelector('.navigation-menu__icon')).toBeTruthy();

    const groupButton: HTMLButtonElement = fixture.nativeElement.querySelector('button.navigation-menu__link--group');
    groupButton.click();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).not.toContain('Watch');
  });
});
