import api from "./api";

async function getAllPages(path, params = {}) {
  const first = await api.get(path, { params: { page: 1, limit: 100, ...params } });
  const pageCount = first.data.total_pages || 0;
  if (pageCount <= 1) return first.data.items;
  const rest = await Promise.all(Array.from({ length: pageCount - 1 }, (_, index) =>
    api.get(path, { params: { page: index + 2, limit: 100, ...params } }).then((response) => response.data.items)
  ));
  return [...first.data.items, ...rest.flat()];
}

export async function listCategories() {
  const rows = await getAllPages("/categories", { sort_by: "name", sort_order: "asc" });
  return rows.map((row) => ({ ...row, description: row.description || "" }));
}

export async function createCategory(data) {
  const response = await api.post("/categories", {
    name: data.name.trim(),
    description: data.description?.trim() || null,
  });
  return response.data;
}

export async function updateCategory(id, data) {
  const response = await api.patch(`/categories/${id}`, {
    name: data.name.trim(),
    description: data.description?.trim() || null,
  });
  return response.data;
}

export async function setCategoryStatus(id, active) {
  const action = active ? "activate" : "deactivate";
  const response = await api.post(`/categories/${id}/${action}`);
  return response.data;
}

export async function listProducts() {
  const rows = await getAllPages("/products", { sort_by: "name", sort_order: "asc" });
  return rows.map((row) => ({
    ...row,
    category: row.category_name,
    baseUnit: row.base_unit,
    minimumStock: Number(row.minimum_stock),
    status: row.status === "ACTIVE" ? "Active" : "Inactive",
  }));
}

export async function listInventoryBalances() {
  const rows = await getAllPages("/inventory", { sort_by: "name", sort_order: "asc" });
  return rows.map((row) => ({ productId: row.product_id, quantity: Number(row.quantity) }));
}

function productPayload(form, categoryId) {
  return {
    sku: form.sku.trim().toUpperCase(),
    name: form.name.trim(),
    category_id: Number(categoryId),
    base_unit: form.baseUnit.trim(),
    minimum_stock: Number(form.minimumStock),
  };
}

export async function createProduct(form, categoryId) {
  const response = await api.post("/products", productPayload(form, categoryId));
  return response.data;
}

export async function updateProduct(id, form, categoryId) {
  const response = await api.patch(`/products/${id}`, productPayload(form, categoryId));
  return response.data;
}

export async function setProductStatus(id, active) {
  const action = active ? "activate" : "deactivate";
  const response = await api.post(`/products/${id}/${action}`);
  return response.data;
}
