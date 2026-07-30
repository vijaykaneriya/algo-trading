export interface DropdownOption<T = string> {
  label: string;
  value: T;
  disabled?: boolean;
  icon?: string;
}
