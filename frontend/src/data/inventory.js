
export const warehouses = [
  {
    id: "WH-001",
    name: "Main Warehouse",
  },
  {
    id: "WH-002",
    name: "Branch Warehouse",
  },
];

// Mock inventory balances.
// Quantity is stored by product and warehouse, not in Product.
export const initialInventory = [
  // Wireless Mouse: total 85
  { id: 1, productId: 1, warehouseId: "WH-001", quantity: 65 },
  { id: 2, productId: 1, warehouseId: "WH-002", quantity: 20 },

  // Mechanical Keyboard: total 32
  { id: 3, productId: 2, warehouseId: "WH-001", quantity: 20 },
  { id: 4, productId: 2, warehouseId: "WH-002", quantity: 12 },

  // Office Chair: total 24
  { id: 5, productId: 3, warehouseId: "WH-001", quantity: 15 },
  { id: 6, productId: 3, warehouseId: "WH-002", quantity: 9 },

  // Office Desk: total 0
  { id: 7, productId: 4, warehouseId: "WH-001", quantity: 0 },
  { id: 8, productId: 4, warehouseId: "WH-002", quantity: 0 },

  // Cotton T-Shirt: total 65
  { id: 9, productId: 5, warehouseId: "WH-001", quantity: 45 },
  { id: 10, productId: 5, warehouseId: "WH-002", quantity: 20 },

  // USB-C Hub: total 8
  { id: 11, productId: 6, warehouseId: "WH-001", quantity: 5 },
  { id: 12, productId: 6, warehouseId: "WH-002", quantity: 3 },

  // Stainless Steel Bottle: total 120
  { id: 13, productId: 7, warehouseId: "WH-001", quantity: 80 },
  { id: 14, productId: 7, warehouseId: "WH-002", quantity: 40 },

  // Sports Jacket: total 15
  { id: 15, productId: 8, warehouseId: "WH-001", quantity: 10 },
  { id: 16, productId: 8, warehouseId: "WH-002", quantity: 5 },

  // Bluetooth Speaker: total 42
  { id: 17, productId: 9, warehouseId: "WH-001", quantity: 30 },
  { id: 18, productId: 9, warehouseId: "WH-002", quantity: 12 },

  // Ceramic Mug: total 3
  { id: 19, productId: 10, warehouseId: "WH-001", quantity: 2 },
  { id: 20, productId: 10, warehouseId: "WH-002", quantity: 1 },
];

// Sample movement history for UI demonstration.
// Real movements will later come from Goods Receipts,
// Stock Issues and Stock Adjustments.
export const initialMovements = [
  {
    id: 1,
    productId: 1,
    warehouseId: "WH-001",
    type: "GOODS_RECEIPT",
    quantityChange: 20,
    reference: "GR-001",
    date: "2026-12-03",
    note: "Goods received from supplier",
  },
  {
    id: 2,
    productId: 1,
    warehouseId: "WH-001",
    type: "STOCK_ISSUE",
    quantityChange: -5,
    reference: "SI-001",
    date: "2026-12-03",
    note: "Sales issue",
  },
  {
    id: 3,
    productId: 6,
    warehouseId: "WH-001",
    type: "GOODS_RECEIPT",
    quantityChange: 10,
    reference: "GR-002",
    date: "2026-12-02",
    note: "Goods received from supplier",
  },
  {
    id: 4,
    productId: 6,
    warehouseId: "WH-001",
    type: "STOCK_ISSUE",
    quantityChange: -5,
    reference: "SI-002",
    date: "2026-12-03",
    note: "Sales issue",
  },
  {
    id: 5,
    productId: 10,
    warehouseId: "WH-002",
    type: "STOCK_ADJUSTMENT",
    quantityChange: -1,
    reference: "SA-001",
    date: "2026-12-03",
    note: "Physical stock count correction",
  },
];
