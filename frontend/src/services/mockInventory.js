import { initialInventory, initialMovements } from "../data/inventory";

const INVENTORY_KEY = "inventoryBalances";
const MOVEMENTS_KEY = "inventoryMovements";

function read(key, fallback) {
  try {
    const stored = window.localStorage.getItem(key);
    return stored ? JSON.parse(stored) : fallback;
  } catch {
    return fallback;
  }
}

export const getMockInventory = () => read(INVENTORY_KEY, initialInventory);
export const getMockMovements = () => read(MOVEMENTS_KEY, initialMovements);
export const saveMockInventory = (inventory) => window.localStorage.setItem(INVENTORY_KEY, JSON.stringify(inventory));
export const saveMockMovements = (movements) => window.localStorage.setItem(MOVEMENTS_KEY, JSON.stringify(movements));
