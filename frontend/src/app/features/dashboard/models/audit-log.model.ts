/** `GET audit/logs` — matches `AuditLogResponse`. The dashboard's "Recent System Events" source. */
export interface AuditLogEntry {
  id: string;
  timestamp: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  actor: string;
  details: Record<string, unknown>;
}
