import type { AbstractControl, ValidationErrors, ValidatorFn } from '@angular/forms';

export function positiveNumberValidator(): ValidatorFn {
  return (control: AbstractControl): ValidationErrors | null => {
    if (control.value === null || control.value === undefined || control.value === '') {
      return null;
    }
    const value = Number(control.value);
    if (Number.isNaN(value) || value <= 0) {
      return { positiveNumber: { actual: control.value } };
    }
    return null;
  };
}
