import { categories as initialCategoryNames, initialProducts } from "../data/products";
import { initialInventory } from "../data/inventory";

const PRODUCT_KEY = "stockflow_mock_products_v1";
const CATEGORY_KEY = "stockflow_mock_categories_v1";
const INVENTORY_KEY = "inventoryBalances";

function readStoredValue(key, fallback) {
  try {
    const value = window.localStorage.getItem(key);
    return value ? JSON.parse(value) : fallback;
  } catch {
    return fallback;
  }
}

function categoryId(name) {
  return name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}

export function getMockProducts() {
  return readStoredValue(PRODUCT_KEY, initialProducts).map((product) => {
    const masterData = { ...product };
    delete masterData.stock;
    return { ...masterData, minimumStock: Number(product.minimumStock ?? 10) };
  });
}

export function saveMockProducts(products) {
  window.localStorage.setItem(PRODUCT_KEY, JSON.stringify(products));
}

export function getMockInventory() {
  return readStoredValue(INVENTORY_KEY, initialInventory);
}

export function getMockCategories() {
  const stored = readStoredValue(CATEGORY_KEY, null);
  if (!stored) {
    return initialCategoryNames.map((name) => ({
      id: categoryId(name),
      name,
      description: "",
      status: "ACTIVE",
    }));
  }

  return stored.map((category) => typeof category === "string"
    ? { id: categoryId(category), name: category, description: "", status: "ACTIVE" }
    : category);
}

export function saveMockCategories(categories) {
  window.localStorage.setItem(CATEGORY_KEY, JSON.stringify(categories));
}
