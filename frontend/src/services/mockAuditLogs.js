import { initialAuditLogs } from "../data/auditLogs";

const STORAGE_KEY = "stockflow_mock_audit_logs_v1";

export function getMockAuditLogs() {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    return stored ? JSON.parse(stored) : initialAuditLogs;
  } catch {
    return initialAuditLogs;
  }
}

export function addMockAuditLog(entry) {
  try {
    const logs = getMockAuditLogs();
    const log = {
      ...entry,
      id: `AUD-${Date.now()}-${logs.length + 1}`,
      timestamp: new Date().toISOString(),
    };
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify([log, ...logs]));
    return log;
  } catch {
    return null;
  }
}
