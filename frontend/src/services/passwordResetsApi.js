import api from "./api";

// Login page (no token). The answer is the same whether the username exists or not.
export const requestPasswordReset = (username, note) =>
  api.post("/auth/forgot-password", { username, note: note || null }).then((r) => r.data);

// Administrator (USER_MANAGE).
export const listResetRequests = (params = {}) =>
  api.get("/password-reset-requests", { params: { page: 1, limit: 100, ...params } }).then((r) => r.data);
export const resolveResetRequest = (id, temporaryPassword) =>
  api.post(`/password-reset-requests/${id}/resolve`, { temporary_password: temporaryPassword }).then((r) => r.data);
export const rejectResetRequest = (id) =>
  api.post(`/password-reset-requests/${id}/reject`).then((r) => r.data);

// The bell and the Users page tell each other when a request was handled.
export const RESET_REQUESTS_CHANGED = "password-reset-requests:changed";
export const announceResetRequestsChanged = () => window.dispatchEvent(new Event(RESET_REQUESTS_CHANGED));

/** A random temporary password: 10 characters, no look-alikes (0/O, 1/l/I). */
export function generateTemporaryPassword(length = 10) {
  const letters = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz";
  const digits = "23456789";
  const all = letters + digits;
  const random = new Uint32Array(length);
  crypto.getRandomValues(random);
  const chars = Array.from(random, (value) => all[value % all.length]);
  chars[0] = letters[random[0] % letters.length]; // at least one letter...
  chars[length - 1] = digits[random[length - 1] % digits.length]; // ...and one digit
  return chars.join("");
}