import { initialSuppliers } from "../data/suppliers";

const STORAGE_KEY = "stockflow_mock_suppliers_v1";

export function getMockSuppliers() {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    return stored ? JSON.parse(stored) : initialSuppliers;
  } catch {
    return initialSuppliers;
  }
}

export function saveMockSuppliers(suppliers) {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(suppliers));
}
