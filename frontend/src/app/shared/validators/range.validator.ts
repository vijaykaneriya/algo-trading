import type { AbstractControl, ValidationErrors, ValidatorFn } from '@angular/forms';

export function rangeValidator(min: number, max: number): ValidatorFn {
  return (control: AbstractControl): ValidationErrors | null => {
    if (control.value === null || control.value === undefined || control.value === '') {
      return null; // let `required` own emptiness
    }
    const value = Number(control.value);
    if (Number.isNaN(value) || value < min || value > max) {
      return { range: { min, max, actual: control.value } };
    }
    return null;
  };
}
