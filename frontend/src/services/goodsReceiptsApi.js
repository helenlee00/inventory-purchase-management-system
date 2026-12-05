import api from "./api";

function mapReceipt(receipt) {
  return {
    id: receipt.code,
    receiptId: receipt.id,
    supplier: receipt.supplier_name,
    supplierId: receipt.supplier_id,
    warehouseId: String(receipt.warehouse_id),
    date: receipt.receipt_date,
    note: receipt.note || "",
    status: receipt.status,
    confirmedAt: receipt.confirmed_at,
    createdBy: receipt.created_by_name,
    totalAmount: Number(receipt.total_amount || 0),
    items: receipt.lines.map((line) => ({
      productId: line.product_id,
      sku: line.sku,
      productName: line.product_name,
      quantity: Number(line.quantity),
      purchasePrice: Number(line.unit_price),
      note: line.note || "",
    })),
  };
}

export async function listGoodsReceipts(params = {}) {
  const response = await api.get("/goods-receipts", {
    params: { page: 1, limit: 100, ...params },
  });
  return response.data.items.map(mapReceipt);
}

export async function listReceiptProducts() {
  const response = await api.get("/products", {
    params: { page: 1, limit: 100, status: "ACTIVE", sort_by: "name" },
  });
  return response.data.items;
}

export async function listReceiptSuppliers() {
  const response = await api.get("/suppliers", {
    params: { page: 1, limit: 100, status: "ACTIVE", sort_by: "name" },
  });
  return response.data.items;
}

export async function listReceiptWarehouses() {
  const response = await api.get("/warehouses");
  return response.data;
}

function toPayload(receipt) {
  return {
    supplier_id: Number(receipt.supplierId),
    receipt_date: receipt.date,
    note: receipt.note || null,
    lines: receipt.items.map((item) => ({
      product_id: Number(item.productId),
      quantity: Number(item.quantity),
      unit_price: Number(item.purchasePrice),
      note: item.note || null,
    })),
  };
}

export async function createGoodsReceipt(receipt) {
  const response = await api.post("/goods-receipts", toPayload(receipt));
  return mapReceipt(response.data);
}

export async function updateGoodsReceipt(receiptId, receipt) {
  const response = await api.patch(`/goods-receipts/${receiptId}`, toPayload(receipt));
  return mapReceipt(response.data);
}

export async function confirmGoodsReceipt(receiptId) {
  const response = await api.post(`/goods-receipts/${receiptId}/confirm`);
  return mapReceipt(response.data);
}

export async function cancelGoodsReceipt(receiptId) {
  const response = await api.post(`/goods-receipts/${receiptId}/cancel`);
  return mapReceipt(response.data);
}
