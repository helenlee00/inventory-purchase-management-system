
export const initialGoodsReceipts = [
  {
    id: "GR-001",
    supplier: "Tech Supplies",
    warehouseId: "WH-001",
    date: "2026-12-02",
    status: "CONFIRMED",
    note: "Initial sample receipt",
    items: [
      {
        productId: "ELC-001",
        sku: "ELC-001",
        productName: "Wireless Mouse",
        quantity: 10,
        purchasePrice: 12,
      },
    ],
  },
  {
    id: "GR-002",
    supplier: "Office World",
    warehouseId: "WH-002",
    date: "2026-12-03",
    status: "CONFIRMED",
    note: "",
    items: [
      {
        productId: "FUR-001",
        sku: "FUR-001",
        productName: "Office Chair",
        quantity: 5,
        purchasePrice: 75,
      },
    ],
  },
];
