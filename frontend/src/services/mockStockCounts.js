import { initialStockCounts } from "../data/stockCounts";

const STORAGE_KEY = "stockflow_mock_stock_counts_v1";

export function getMockStockCounts() {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    return stored ? JSON.parse(stored) : initialStockCounts;
  } catch {
    return initialStockCounts;
  }
}

export function saveMockStockCounts(counts) {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(counts));
}
