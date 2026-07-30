import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { PageContainerComponent } from '@shared/components/page-container/page-container.component';

@Component({
  standalone: true,
  imports: [PageContainerComponent],
  template: `
    <app-page-container [title]="title" [subtitle]="subtitle" [fluid]="fluid" [loading]="loading">
      <button page-header-actions>Action</button>
      <div page-toolbar class="my-toolbar">Toolbar</div>
      <div class="my-content">Content</div>
    </app-page-container>
  `,
})
class HostComponent {
  title: string | undefined = 'Test Page';
  subtitle: string | undefined;
  fluid = true;
  loading = false;
}

function setup() {
  TestBed.configureTestingModule({ imports: [HostComponent] });
  const fixture = TestBed.createComponent(HostComponent);
  fixture.detectChanges();
  return fixture;
}

describe('PageContainerComponent', () => {
  it('uses container-fluid by default, and container when fluid=false', () => {
    const fixture = setup();
    expect(fixture.nativeElement.querySelector('.container-fluid')).toBeTruthy();

    fixture.componentInstance.fluid = false;
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.container-fluid')).toBeFalsy();
    expect(fixture.nativeElement.querySelector('.container')).toBeTruthy();
  });

  it('renders the given title/subtitle when title is set', () => {
    const fixture = setup();
    fixture.componentInstance.subtitle = 'Subheading';
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.page-header__title')?.textContent).toContain('Test Page');
    expect(fixture.nativeElement.querySelector('.page-header__subtitle')?.textContent).toContain('Subheading');
  });

  it('renders no title row at all when title is unset', () => {
    const fixture = setup();
    fixture.componentInstance.title = undefined;
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.page-header')).toBeFalsy();
  });

  it('projects page-header-actions content into the title row', () => {
    const fixture = setup();
    const actionButton = fixture.nativeElement.querySelector('[page-header-actions]');
    expect(actionButton?.textContent).toContain('Action');
    expect(fixture.nativeElement.querySelector('.page-header__actions')?.contains(actionButton)).toBe(true);
  });

  it('renders the toolbar slot', () => {
    const fixture = setup();
    expect(fixture.nativeElement.querySelector('.my-toolbar')?.textContent).toContain('Toolbar');
  });

  it('shows a loading spinner instead of projected content when loading=true', () => {
    const fixture = setup();
    expect(fixture.nativeElement.querySelector('.my-content')).toBeTruthy();
    expect(fixture.nativeElement.querySelector('app-loading-spinner')).toBeFalsy();

    fixture.componentInstance.loading = true;
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.my-content')).toBeFalsy();
    expect(fixture.nativeElement.querySelector('app-loading-spinner')).toBeTruthy();
  });
});
