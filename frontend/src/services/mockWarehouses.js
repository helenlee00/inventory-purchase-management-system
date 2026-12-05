import { initialWarehouses } from "../data/warehouses";

const STORAGE_KEY = "stockflow_mock_warehouses_v1";

export function getMockWarehouses() {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    return stored ? JSON.parse(stored) : initialWarehouses;
  } catch {
    return initialWarehouses;
  }
}

export function saveMockWarehouses(warehouses) {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(warehouses));
}
