/** Violations have no status filter — every row returned by `/risk/violations` is `allowed=false` by construction. */
export interface RiskViolationFilters {
  search: string;
  rule: string | null;
}

export function emptyRiskViolationFilters(): RiskViolationFilters {
  return { search: '', rule: null };
}
