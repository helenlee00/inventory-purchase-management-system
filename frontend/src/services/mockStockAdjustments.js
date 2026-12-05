import { initialStockAdjustments } from "../data/stockAdjustments";

const STORAGE_KEY = "stockflow_mock_stock_adjustments_v1";

export function getMockStockAdjustments() {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    return stored ? JSON.parse(stored) : initialStockAdjustments;
  } catch {
    return initialStockAdjustments;
  }
}

export function saveMockStockAdjustments(adjustments) {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(adjustments));
}
