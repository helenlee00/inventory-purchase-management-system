
import { useEffect, useMemo, useState } from "react";
import {
  Search,
  Package,
  AlertTriangle,
  XCircle,
  Boxes,
  History,
  ArrowDownToLine,
  ArrowUpFromLine,
  ClipboardList,
} from "lucide-react";

import { getApiErrorMessage } from "../services/api";
import { listInventory, listMovements, listWarehouses } from "../services/operationsApi";
import useUrlSearch from "../hooks/useUrlSearch";

function getStockStatus(quantity, minimumStock) {
  if (quantity === 0) {
    return {
      label: "Out of Stock",
      className: "bg-red-50 text-red-700 dark:bg-red-950/40 dark:text-red-300",
    };
  }

  if (quantity < minimumStock) {
    return {
      label: "Low Stock",
      className: "bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300",
    };
  }

  return {
    label: "In Stock",
    className: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300",
  };
}

function getMovementLabel(type) {
  switch (type) {
    case "RECEIPT":
      return "Goods Receipt";
    case "ISSUE":
      return "Stock Issue";
    case "ADJUSTMENT":
      return "Stock Adjustment";
    default:
      return type;
  }
}

function Inventory() {
  const [search, setSearch] = useUrlSearch();
  const [warehouseFilter, setWarehouseFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [selectedProduct, setSelectedProduct] = useState(null);
  const [inventoryData, setInventoryData] = useState([]);
  const [movementData, setMovementData] = useState([]);
  const [warehouses, setWarehouses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState("");
  useEffect(() => {
    Promise.all([listInventory(), listWarehouses()]).then(([items, locations]) => {
      setInventoryData(items.map((item) => ({ ...item, productId: item.product_id, quantity: Number(item.quantity), minimumStock: Number(item.minimum_stock), warehouseId: locations[0]?.id })));
      setWarehouses(locations);
    }).catch((e) => setPageError(getApiErrorMessage(e, "Unable to load inventory."))).finally(() => setLoading(false));
  }, []);
  useEffect(() => {
    if (!selectedProduct) { setMovementData([]); return; }
    listMovements({ product_id: selectedProduct.productId }).then((rows) => setMovementData(rows.map((row) => ({ ...row, productId: row.product_id, quantityChange: Number(row.quantity_change), date: row.created_at, type: row.movement_type, reference: row.document_id ?? "—", note: row.note, warehouseId: row.warehouse_id })))).catch((e) => setPageError(getApiErrorMessage(e, "Unable to load stock movements.")));
  }, [selectedProduct, warehouses]);

  // Join Product information with Inventory balances.
  // Inventory quantity remains separate from Product master data.
  const inventoryRows = useMemo(() => {
    return inventoryData
      .filter((item) => {
        return (
          warehouseFilter === "ALL" ||
          String(item.warehouseId) === String(warehouseFilter)
        );
      })
      .map((item) => {
        const product = item;

        const warehouse = warehouses.find(
          (w) => w.id === item.warehouseId
        );

        if (!product) return null;

        const minimumStock = Number(item.minimumStock ?? 0);

        return {
          ...item,
          productName: item.name,
          sku: item.sku,
          category: item.category_name,
          minimumStock,
          warehouseName: warehouse?.name ?? "Unknown Warehouse",
          stockStatus: getStockStatus(item.quantity, minimumStock),
        };
      })
      .filter(Boolean);
  }, [warehouseFilter, inventoryData, warehouses]);

  const filteredInventory = useMemo(() => {
    const keyword = search.trim().toLowerCase();

    return inventoryRows.filter((item) => {
      const matchesSearch =
        item.productName.toLowerCase().includes(keyword) ||
        item.sku.toLowerCase().includes(keyword);

      const matchesStatus =
        statusFilter === "ALL" ||
        item.stockStatus.label === statusFilter;

      return matchesSearch && matchesStatus;
    });
  }, [inventoryRows, search, statusFilter]);

  // Summary is based on the currently selected warehouse.
  const totalQuantity = inventoryRows.reduce(
    (total, item) => total + item.quantity,
    0
  );

  const lowStockCount = inventoryRows.filter(
    (item) =>
      item.quantity > 0 &&
      item.quantity < item.minimumStock
  ).length;

  const outOfStockCount = inventoryRows.filter(
    (item) => item.quantity === 0
  ).length;

  const productCount = new Set(
    inventoryRows.map((item) => item.productId)
  ).size;

  const movements = selectedProduct
    ? movementData
        .filter(
        (movement) =>
          movement.productId === selectedProduct.productId &&
          (warehouseFilter === "ALL" ||
            String(movement.warehouseId) === String(warehouseFilter))
        )
        .sort((a, b) => {
          const dateCompare = String(b.date).localeCompare(String(a.date));
          return dateCompare || Number(b.id) - Number(a.id);
        })
    : [];

  const stats = [
    {
      title: "Total Products",
      value: productCount,
      icon: Package,
      color: "bg-blue-50 text-blue-700 dark:bg-blue-950/40 dark:text-blue-300",
    },
    {
      title: "Total Stock Quantity",
      value: totalQuantity,
      icon: Boxes,
      color: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300",
    },
    {
      title: "Low Stock",
      value: lowStockCount,
      icon: AlertTriangle,
      color: "bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300",
    },
    {
      title: "Out of Stock",
      value: outOfStockCount,
      icon: XCircle,
      color: "bg-red-50 text-red-700 dark:bg-red-950/40 dark:text-red-300",
    },
  ];

  const selectClass =
    "rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-600 outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200";

  return (
    <div className="mx-auto max-w-[1600px] space-y-6">

      {/* Page heading */}
      <div>
        {pageError && <p role="alert" className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{pageError}</p>}
        <div className="flex items-center gap-2 text-xs text-slate-400">
          <span>Inventory Management</span>
          <span>/</span>
          <span className="text-emerald-700">Inventory Overview</span>
        </div>

        <h1 className="mt-2 text-2xl font-bold text-slate-800 dark:text-slate-100">
          Inventory Overview
        </h1>

        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          View stock quantities by product and warehouse.
        </p>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
        {stats.map((item) => {
          const Icon = item.icon;

          return (
            <div
              key={item.title}
              className="rounded-xl border border-slate-200 bg-white p-4 dark:bg-slate-900 dark:border-slate-700"
            >
              <div className="flex items-center justify-between gap-2">
                <p className="text-sm text-slate-500 dark:text-slate-400">
                  {item.title}
                </p>

                <div className={`rounded-lg p-2 ${item.color}`}>
                  <Icon size={19} />
                </div>
              </div>

              <p className="mt-3 text-2xl font-bold text-slate-800 dark:text-slate-100">
                {item.value.toLocaleString()}
              </p>
            </div>
          );
        })}
      </div>

      {/* Inventory table */}
      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:bg-slate-900 dark:border-slate-700">

        <div className="border-b border-slate-100 p-5 dark:border-slate-800">
          <div className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between">

            <div>
              <h2 className="text-lg font-semibold text-slate-800 dark:text-slate-100">
                Inventory List
              </h2>

              <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
                Current stock by product and warehouse.
              </p>
            </div>

            <div className="flex flex-wrap gap-2">

              {/* Search */}
              <div className="relative min-w-[220px] flex-1">
                <Search
                  size={17}
                  className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
                />

                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search product or SKU..."
                  className="w-full rounded-lg border border-slate-200 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white dark:placeholder:text-slate-500"
                />
              </div>

              {/* Warehouse filter */}
              <select
                value={warehouseFilter}
                onChange={(e) => {
                  setWarehouseFilter(e.target.value);
                  setSelectedProduct(null);
                }}
                className={selectClass}
              >
                <option value="ALL">All Warehouses</option>

                {warehouses.map((warehouse) => (
                  <option key={warehouse.id} value={warehouse.id}>
                    {warehouse.name}
                  </option>
                ))}
              </select>

              {/* Stock status filter */}
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className={selectClass}
              >
                <option value="ALL">All Stock Status</option>
                <option value="In Stock">In Stock</option>
                <option value="Low Stock">Low Stock</option>
                <option value="Out of Stock">Out of Stock</option>
              </select>
            </div>
          </div>

          <p className="mt-4 text-xs text-slate-400">
            Showing {filteredInventory.length} inventory records
          </p>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[900px] text-left text-sm">

            <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:text-slate-400 dark:bg-slate-800">
              <tr>
                <th className="px-5 py-4">Product</th>
                <th className="px-5 py-4">SKU</th>
                <th className="px-5 py-4">Category</th>
                <th className="px-5 py-4">Warehouse</th>
                <th className="px-5 py-4">Quantity</th>
                <th className="px-5 py-4">Minimum Stock</th>
                <th className="px-5 py-4">Stock Status</th>
                <th className="px-5 py-4">History</th>
              </tr>
            </thead>

            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
          {loading ? <tr><td colSpan="7" className="px-5 py-12 text-center text-slate-400">Loading inventory…</td></tr> : filteredInventory.length === 0 ? (
                <tr>
                  <td
                    colSpan="8"
                    className="px-5 py-12 text-center text-slate-400"
                  >
                    No inventory records found.
                  </td>
                </tr>
              ) : (
                filteredInventory.map((item) => (
                  <tr
                    key={item.id}
                    className="transition hover:bg-slate-50 dark:hover:bg-slate-800"
                  >
                    <td className="px-5 py-4">
                      <p className="font-medium text-slate-800 dark:text-slate-100">
                        {item.productName}
                      </p>
                    </td>

                    <td className="px-5 py-4 text-slate-500 dark:text-slate-400">
                      {item.sku}
                    </td>

                    <td className="px-5 py-4 text-slate-500 dark:text-slate-400">
                      {item.category}
                    </td>

                    <td className="px-5 py-4 text-slate-500 dark:text-slate-400">
                      {item.warehouseName}
                    </td>

                    <td className="px-5 py-4 font-semibold text-slate-800 dark:text-slate-100">
                      {item.quantity}
                    </td>

                    <td className="px-5 py-4 text-slate-500 dark:text-slate-400">
                      {item.minimumStock}
                    </td>

                    <td className="px-5 py-4">
                      <span
                        className={`rounded-full px-3 py-1 text-xs font-medium ${item.stockStatus.className}`}
                      >
                        {item.stockStatus.label}
                      </span>
                    </td>

                    <td className="px-5 py-4">
                      <button
                        onClick={() => setSelectedProduct(item)}
                        className="inline-flex items-center gap-1.5 font-medium text-emerald-700 hover:text-emerald-900"
                      >
                        <History size={16} />
                        View History
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Stock movement history */}
      {selectedProduct && (
        <section className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:bg-slate-900 dark:border-slate-700">

          <div className="flex flex-col justify-between gap-3 border-b border-slate-100 p-5 sm:flex-row sm:items-center dark:border-slate-800">
            <div>
              <div className="flex items-center gap-2">
                <History size={19} className="text-emerald-700" />

                <h2 className="text-lg font-semibold text-slate-800 dark:text-slate-100">
                  Stock Movement History
                </h2>
              </div>

              <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
                {selectedProduct.productName} ({selectedProduct.sku})
              </p>
            </div>

            <button
              onClick={() => setSelectedProduct(null)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50 dark:text-slate-300 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              Close History
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full min-w-[700px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:text-slate-400 dark:bg-slate-800">
                <tr>
                  <th className="px-5 py-4">Date</th>
                  <th className="px-5 py-4">Reference</th>
                  <th className="px-5 py-4">Movement Type</th>
                  <th className="px-5 py-4">Quantity Change</th>
                  <th className="px-5 py-4">Warehouse</th>
                  <th className="px-5 py-4">Note</th>
                </tr>
              </thead>

              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {movements.length === 0 ? (
                  <tr>
                    <td
                      colSpan="6"
                      className="px-5 py-10 text-center text-slate-400"
                    >
                      No movement history available.
                    </td>
                  </tr>
                ) : (
                  movements.map((movement) => {
                    const warehouse = warehouses.find(
                      (w) => w.id === movement.warehouseId
                    );

                    const isReceipt = movement.type === "RECEIPT";

                    const isIssue =
                      movement.type === "ISSUE";

                    return (
                      <tr key={movement.id}>
                        <td className="px-5 py-4 text-slate-500 dark:text-slate-400">
                          {movement.date}
                        </td>

                        <td className="px-5 py-4 font-medium text-slate-700 dark:text-slate-200">
                          {movement.reference}
                        </td>

                        <td className="px-5 py-4">
                          <span className="inline-flex items-center gap-2 text-slate-600 dark:text-slate-300">
                            {isReceipt ? (
                              <ArrowDownToLine
                                size={16}
                                className="text-emerald-600"
                              />
                            ) : isIssue ? (
                              <ArrowUpFromLine
                                size={16}
                                className="text-red-600"
                              />
                            ) : (
                              <ClipboardList
                                size={16}
                                className="text-amber-600"
                              />
                            )}

                            {getMovementLabel(movement.type)}
                          </span>
                        </td>

                        <td
                          className={`px-5 py-4 font-semibold ${
                            movement.quantityChange > 0
                              ? "text-emerald-700"
                              : "text-red-600"
                          }`}
                        >
                          {movement.quantityChange > 0 ? "+" : ""}
                          {movement.quantityChange}
                        </td>

                        <td className="px-5 py-4 text-slate-500 dark:text-slate-400">
                          {warehouse?.name ?? movement.warehouseId}
                        </td>

                        <td className="px-5 py-4 text-slate-500 dark:text-slate-400">
                          {movement.note}
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </section>
      )}

    </div>
  );
}

export default Inventory;
