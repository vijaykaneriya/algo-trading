import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { Component } from '@angular/core';
import { BreadcrumbComponent } from '@layout/breadcrumb/breadcrumb.component';

@Component({ selector: 'app-test-leaf', standalone: true, template: '' })
class TestLeafComponent {}

const TEST_ROUTES = [
  {
    path: 'orders',
    data: { breadcrumb: 'Orders', breadcrumbIcon: 'bi-list-check' },
    children: [
      { path: '', component: TestLeafComponent },
      { path: ':id', component: TestLeafComponent, data: { breadcrumb: 'Order Detail' } },
    ],
  },
  { path: 'no-breadcrumb', component: TestLeafComponent },
];

async function navigateTo(path: string) {
  TestBed.configureTestingModule({
    imports: [BreadcrumbComponent],
    providers: [provideRouter(TEST_ROUTES)],
  });
  const router = TestBed.inject(Router);
  await router.navigateByUrl(path);
  const fixture = TestBed.createComponent(BreadcrumbComponent);
  fixture.detectChanges();
  return fixture;
}

describe('BreadcrumbComponent', () => {
  it('renders nothing for a route with no breadcrumb data at all', async () => {
    const fixture = await navigateTo('/no-breadcrumb');
    expect(fixture.nativeElement.querySelector('nav')).toBeFalsy();
  });

  it('renders nothing for a single-segment trail (no navigational value)', async () => {
    const fixture = await navigateTo('/orders');
    expect(fixture.nativeElement.querySelector('nav')).toBeFalsy();
  });

  it('renders the full trail with icons for a multi-segment route', async () => {
    const fixture = await navigateTo('/orders/42');
    const items: NodeListOf<HTMLLIElement> = fixture.nativeElement.querySelectorAll('.breadcrumb-item');
    expect(items.length).toBe(2);
    expect(items[0].textContent).toContain('Orders');
    expect(items[0].querySelector('i.bi-list-check')).toBeTruthy();
    expect(items[1].textContent).toContain('Order Detail');
  });

  it('the last segment is marked active/current and is not a link', async () => {
    const fixture = await navigateTo('/orders/42');
    const items: NodeListOf<HTMLLIElement> = fixture.nativeElement.querySelectorAll('.breadcrumb-item');
    const last = items[items.length - 1];
    expect(last.classList.contains('active')).toBe(true);
    expect(last.getAttribute('aria-current')).toBe('page');
    expect(last.querySelector('a')).toBeFalsy();
  });

  it('non-last segments render as routerLink anchors', async () => {
    const fixture = await navigateTo('/orders/42');
    const firstLink: HTMLAnchorElement = fixture.nativeElement.querySelector('.breadcrumb-item a');
    expect(firstLink).toBeTruthy();
    expect(firstLink.textContent).toContain('Orders');
  });
});
