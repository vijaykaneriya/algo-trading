import type { AfterViewInit} from '@angular/core';
import { Directive, ElementRef, inject } from '@angular/core';

/** Focuses the host element once, after view init — for a dialog's first input, a search box, etc. */
@Directive({
  selector: '[appAutoFocus]',
  standalone: true,
})
export class AutoFocusDirective implements AfterViewInit {
  private readonly elementRef = inject(ElementRef<HTMLElement>);

  ngAfterViewInit(): void {
    queueMicrotask(() => this.elementRef.nativeElement.focus());
  }
}
