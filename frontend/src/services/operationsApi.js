import api from "./api";

async function getAll(path, params = {}) {
  const first = await api.get(path, { params: { page: 1, limit: 100, ...params } });
  const pages = Number(first.data.total_pages || 1);
  if (pages <= 1) return first.data.items || [];
  const rest = await Promise.all(Array.from({ length: pages - 1 }, (_, i) => api.get(path, { params: { page: i + 2, limit: 100, ...params } }).then((r) => r.data.items)));
  return [...(first.data.items || []), ...rest.flat()];
}

export const listWarehouses = () => api.get("/warehouses").then((r) => r.data);
export const updateWarehouse = (id, data) => api.patch(`/warehouses/${id}`, data).then((r) => r.data);
export const listInventory = (params) => getAll("/inventory", params);
export const listMovements = (params) => getAll("/inventory/movements", params);
export const listStockIssues = (params) => getAll("/stock-issues", params);
export const createStockIssue = (data) => api.post("/stock-issues", data).then((r) => r.data);
export const updateStockIssue = (id, data) => api.patch(`/stock-issues/${id}`, data).then((r) => r.data);
export const confirmStockIssue = (id) => api.post(`/stock-issues/${id}/confirm`).then((r) => r.data);
export const submitStockIssue = (id) => api.post(`/stock-issues/${id}/submit`).then((r) => r.data);
export const approveStockIssue = (id) => api.post(`/stock-issues/${id}/approve`).then((r) => r.data);
export const rejectStockIssue = (id, reason) => api.post(`/stock-issues/${id}/reject`, { reason }).then((r) => r.data);
export const cancelStockIssue = (id) => api.post(`/stock-issues/${id}/cancel`).then((r) => r.data);
// Evidence photos. The default JSON header would turn FormData into JSON: ask for
// multipart and axios lets the browser add the boundary.
export const uploadIssueAttachment = (issueId, file, caption) => {
  const form = new FormData();
  form.append("file", file);
  if (caption) form.append("caption", caption);
  return api.post(`/stock-issues/${issueId}/attachments`, form, { headers: { "Content-Type": "multipart/form-data" } }).then((r) => r.data);
};
// Photos need the Bearer token, so an <img src> cannot load them directly: fetch a blob.
export const getIssueAttachmentBlob = (issueId, attachmentId) => api.get(`/stock-issues/${issueId}/attachments/${attachmentId}`, { responseType: "blob" }).then((r) => r.data);
export const deleteIssueAttachment = (issueId, attachmentId) => api.delete(`/stock-issues/${issueId}/attachments/${attachmentId}`);
export const listStockCounts = (params) => getAll("/stock-counts", params);
export const createStockCount = (data) => api.post("/stock-counts", data).then((r) => r.data);
export const updateStockCount = (id, data) => api.patch(`/stock-counts/${id}`, data).then((r) => r.data);
export const completeStockCount = (id) => api.post(`/stock-counts/${id}/complete`).then((r) => r.data);
export const cancelStockCount = (id) => api.post(`/stock-counts/${id}/cancel`).then((r) => r.data);
export const listStockAdjustments = () => getAll("/stock-adjustments");
export const createStockAdjustment = (data) => api.post("/stock-adjustments", data).then((r) => r.data);
export const listAuditLogs = (params) => getAll("/audit-logs", params);
export const getDashboardSummary = () => api.get("/dashboard/summary").then((r) => r.data);
export const getReport = (name, params) => api.get(`/reports/${name}`, { params }).then((r) => r.data);
