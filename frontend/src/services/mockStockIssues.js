import { initialStockIssues } from "../data/stockIssues";

const STORAGE_KEY = "stockflow_mock_stock_issues_v1";

export function getMockStockIssues() {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    return stored ? JSON.parse(stored) : initialStockIssues;
  } catch {
    return initialStockIssues;
  }
}

export function saveMockStockIssues(issues) {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(issues));
}
