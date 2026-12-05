import api from "./api";

async function getInventoryByStatus(stockStatus) {
  const firstPage = await api.get("/inventory", {
    params: { page: 1, limit: 100, stock_status: stockStatus },
  });
  const { items, total_pages: totalPages } = firstPage.data;
  if (totalPages <= 1) return items;

  const remainingPages = await Promise.all(
    Array.from({ length: totalPages - 1 }, (_, index) =>
      api.get("/inventory", {
        params: { page: index + 2, limit: 100, stock_status: stockStatus },
      }).then((response) => response.data.items)
    )
  );
  return [...items, ...remainingPages.flat()];
}

export async function listLowStockAlerts() {
  const [lowStock, outOfStock] = await Promise.all([
    getInventoryByStatus("LOW_STOCK"),
    getInventoryByStatus("OUT_OF_STOCK"),
  ]);

  return [...lowStock, ...outOfStock]
    .filter((item) => Number(item.quantity) < Number(item.minimum_stock))
    .map((item) => ({
      id: item.product_id,
      productName: item.name,
      sku: item.sku,
      quantity: Number(item.quantity),
      minimumStock: Number(item.minimum_stock),
      stockStatus: item.stock_status,
    }))
    .sort((a, b) => a.quantity - b.quantity || a.productName.localeCompare(b.productName));
}
