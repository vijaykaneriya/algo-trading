import { TestBed } from '@angular/core/testing';
import { TradingModeSwitchComponent } from '@features/dashboard/components/trading-mode-switch/trading-mode-switch.component';

function setup() {
  TestBed.configureTestingModule({ imports: [TradingModeSwitchComponent] });
  const fixture = TestBed.createComponent(TradingModeSwitchComponent);
  fixture.detectChanges();
  return fixture;
}

function buttonWithText(fixture: ReturnType<typeof setup>, text: string): HTMLButtonElement {
  const buttons = Array.from((fixture.nativeElement as HTMLElement).querySelectorAll('button')) as HTMLButtonElement[];
  const button = buttons.find((b) => b.textContent?.trim() === text);
  if (!button) {
    throw new Error(`No button with text "${text}"`);
  }
  return button;
}

describe('TradingModeSwitchComponent', () => {
  it('renders both Paper and Live buttons', () => {
    const fixture = setup();
    expect(buttonWithText(fixture, 'Paper')).toBeTruthy();
    expect(buttonWithText(fixture, 'Live')).toBeTruthy();
  });

  it('disables both buttons when currentMode is null (not yet loaded)', () => {
    const fixture = setup();
    expect(buttonWithText(fixture, 'Paper').disabled).toBe(true);
    expect(buttonWithText(fixture, 'Live').disabled).toBe(true);
  });

  it('disables both buttons when disabled input is true', () => {
    const fixture = setup();
    fixture.componentRef.setInput('currentMode', 'PAPER');
    fixture.componentRef.setInput('disabled', true);
    fixture.detectChanges();
    expect(buttonWithText(fixture, 'Paper').disabled).toBe(true);
    expect(buttonWithText(fixture, 'Live').disabled).toBe(true);
  });

  it('switching to PAPER emits immediately, without a confirm dialog', () => {
    const fixture = setup();
    fixture.componentRef.setInput('currentMode', 'LIVE');
    fixture.detectChanges();

    const emitted = jasmine.createSpy('modeChangeConfirmed');
    fixture.componentInstance.modeChangeConfirmed.subscribe(emitted);

    buttonWithText(fixture, 'Paper').click();

    expect(emitted).toHaveBeenCalledWith('PAPER');
    expect((fixture.nativeElement as HTMLElement).querySelector('.modal')).toBeFalsy();
  });

  it('clicking the already-active mode does nothing', () => {
    const fixture = setup();
    fixture.componentRef.setInput('currentMode', 'PAPER');
    fixture.detectChanges();

    let emitted = false;
    fixture.componentInstance.modeChangeConfirmed.subscribe(() => (emitted = true));

    buttonWithText(fixture, 'Paper').click();

    expect(emitted).toBe(false);
  });

  describe('switching to LIVE', () => {
    it('opens a confirm dialog instead of emitting immediately', () => {
      const fixture = setup();
      fixture.componentRef.setInput('currentMode', 'PAPER');
      fixture.detectChanges();

      let emitted = false;
      fixture.componentInstance.modeChangeConfirmed.subscribe(() => (emitted = true));

      buttonWithText(fixture, 'Live').click();
      fixture.detectChanges();

      expect(emitted).toBe(false);
      expect((fixture.nativeElement as HTMLElement).querySelector('.modal')).toBeTruthy();
    });

    it('emits LIVE once the dialog is confirmed', () => {
      const fixture = setup();
      fixture.componentRef.setInput('currentMode', 'PAPER');
      fixture.detectChanges();

      const emitted = jasmine.createSpy('modeChangeConfirmed');
      fixture.componentInstance.modeChangeConfirmed.subscribe(emitted);

      buttonWithText(fixture, 'Live').click();
      fixture.detectChanges();
      buttonWithText(fixture, 'Switch to LIVE').click();
      fixture.detectChanges();

      expect(emitted).toHaveBeenCalledWith('LIVE');
      expect((fixture.nativeElement as HTMLElement).querySelector('.modal')).toBeFalsy();
    });

    it('does not emit when the dialog is cancelled', () => {
      const fixture = setup();
      fixture.componentRef.setInput('currentMode', 'PAPER');
      fixture.detectChanges();

      let emitted = false;
      fixture.componentInstance.modeChangeConfirmed.subscribe(() => (emitted = true));

      buttonWithText(fixture, 'Live').click();
      fixture.detectChanges();
      buttonWithText(fixture, 'Cancel').click();
      fixture.detectChanges();

      expect(emitted).toBe(false);
      expect((fixture.nativeElement as HTMLElement).querySelector('.modal')).toBeFalsy();
    });
  });
});
