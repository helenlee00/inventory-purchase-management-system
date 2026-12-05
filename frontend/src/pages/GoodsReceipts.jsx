
import { useMemo, useState } from "react";
import {
  Plus,
  Search,
  Eye,
  X,
  ClipboardList,
  CheckCircle,
  Clock,
  Trash2,
} from "lucide-react";

import { getMockProducts } from "../services/mockCatalog";
import {
  initialInventory,
  initialMovements,
} from "../data/inventory";
import { getMockWarehouses } from "../services/mockWarehouses";
import { getMockSuppliers } from "../services/mockSuppliers";
import { initialGoodsReceipts } from "../data/goodsReceipts";
import { useAuth } from "../context/AuthContext";
import { addMockAuditLog } from "../services/mockAuditLogs";

const STORAGE_KEY = "goodsReceipts";
const INVENTORY_KEY = "inventoryBalances";
const MOVEMENTS_KEY = "inventoryMovements";
const TODAY = new Date().toISOString().slice(0, 10);

function readLocalData(key, fallback) {
  try {
    const saved = localStorage.getItem(key);
    return saved ? JSON.parse(saved) : fallback;
  } catch {
    return fallback;
  }
}

function writeLocalData(key, value) {
  localStorage.setItem(key, JSON.stringify(value));
}

function loadReceipts() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    return saved ? JSON.parse(saved) : initialGoodsReceipts;
  } catch {
    return initialGoodsReceipts;
  }
}

function GoodsReceipts() {
  const { currentUser } = useAuth();
  const [receipts, setReceipts] = useState(loadReceipts);
  const [products] = useState(() => getMockProducts());
  const [warehouses] = useState(() => getMockWarehouses().filter((warehouse) => warehouse.status === "ACTIVE"));
  const [suppliers] = useState(() => getMockSuppliers().filter((supplier) => supplier.status === "ACTIVE"));
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState("All");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [selectedReceipt, setSelectedReceipt] = useState(null);
  const [editingReceiptId, setEditingReceiptId] = useState(null);

  const [form, setForm] = useState({
    supplier: "",
    warehouseId: "",
    date: TODAY,
    note: "",
    items: [
      {
        productId: "",
        quantity: "",
        purchasePrice: "",
      },
    ],
  });

  const saveReceipts = (updated) => {
    setReceipts(updated);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(updated));
  };

  const filteredReceipts = useMemo(() => {
    return receipts.filter((receipt) => {
      const itemText = receipt.items.map((item) => `${item.productName} ${item.sku}`).join(" ");
      const matchesSearch =
        `${receipt.id} ${receipt.supplier} ${receipt.date} ${itemText}`.toLowerCase().includes(searchTerm.trim().toLowerCase());

      const matchesStatus =
        statusFilter === "All" || receipt.status === statusFilter;
      const matchesDate = (!dateFrom || receipt.date >= dateFrom) && (!dateTo || receipt.date <= dateTo);

      return matchesSearch && matchesStatus && matchesDate;
    });
  }, [receipts, searchTerm, statusFilter, dateFrom, dateTo]);

  const totalReceipts = receipts.length;
  const confirmedReceipts = receipts.filter(
    (r) => r.status === "CONFIRMED"
  ).length;
  const draftReceipts = receipts.filter(
    (r) => r.status === "DRAFT"
  ).length;

  const resetForm = () => {
    setForm({
      supplier: "",
      warehouseId: "",
      date: TODAY,
      note: "",
      items: [{ productId: "", quantity: "", purchasePrice: "" }],
    });
    setEditingReceiptId(null);
  };

  const openCreateModal = () => {
    resetForm();
    setShowModal(true);
  };

  const openEditDraft = (receipt) => {
    if (receipt.status !== "DRAFT") return;
    setEditingReceiptId(receipt.id);
    setForm({
      supplier: receipt.supplier,
      warehouseId: receipt.warehouseId,
      date: receipt.date,
      note: receipt.note || "",
      items: receipt.items.map((item) => ({
        productId: String(item.productId),
        quantity: String(item.quantity),
        purchasePrice: String(item.purchasePrice),
      })),
    });
    setSelectedReceipt(null);
    setShowModal(true);
  };

  const updateItem = (index, field, value) => {
    setForm((current) => ({
      ...current,
      items: current.items.map((item, i) =>
        i === index ? { ...item, [field]: value } : item
      ),
    }));
  };

  const addItem = () => {
    setForm((current) => ({
      ...current,
      items: [
        ...current.items,
        { productId: "", quantity: "", purchasePrice: "" },
      ],
    }));
  };

  const removeItem = (index) => {
    setForm((current) => ({
      ...current,
      items: current.items.filter((_, i) => i !== index),
    }));
  };

  const getNextReceiptId = () => {
    const numbers = receipts
      .map((receipt) => Number(receipt.id.replace("GR-", "")))
      .filter(Number.isFinite);

    const next = Math.max(0, ...numbers) + 1;
    return `GR-${String(next).padStart(3, "0")}`;
  };

  const confirmReceiptDocument = (receipt, isNew = false) => {
    if (receipt.status !== "DRAFT") return false;
    if (!suppliers.some((supplier) => supplier.name === receipt.supplier) ||
      !warehouses.some((warehouse) => warehouse.id === receipt.warehouseId)) {
      alert("This draft references an inactive supplier or warehouse. Update the draft before confirming.");
      return false;
    }
    if (!window.confirm(`Confirm ${receipt.id}? This will increase inventory at ${getWarehouseName(receipt.warehouseId)}.`)) return false;

    const currentInventory = readLocalData(INVENTORY_KEY, initialInventory);
    const currentMovements = readLocalData(MOVEMENTS_KEY, initialMovements);
    const updatedInventory = currentInventory.map((row) => ({ ...row }));
    const updatedMovements = [...currentMovements];

    for (const item of receipt.items) {
      const product = products.find((candidate) => Number(candidate.id) === Number(item.productId));
      if (!product || product.status !== "Active") {
        alert(`Product ${item.productName} is no longer active. Update the draft before confirming.`);
        return false;
      }
      const existingBalance = updatedInventory.find((row) =>
        Number(row.productId) === Number(item.productId) && row.warehouseId === receipt.warehouseId
      );
      if (existingBalance) {
        existingBalance.quantity = Number(existingBalance.quantity) + Number(item.quantity);
      } else {
        const nextBalanceId = Math.max(0, ...updatedInventory.map((row) => Number(row.id) || 0)) + 1;
        updatedInventory.push({ id: nextBalanceId, productId: Number(item.productId), warehouseId: receipt.warehouseId, quantity: Number(item.quantity) });
      }
      const nextMovementId = Math.max(0, ...updatedMovements.map((movement) => Number(movement.id) || 0)) + 1;
      updatedMovements.push({ id: nextMovementId, productId: Number(item.productId), warehouseId: receipt.warehouseId, type: "GOODS_RECEIPT", quantityChange: Number(item.quantity), reference: receipt.id, date: receipt.date, note: receipt.note || `Goods received from ${receipt.supplier}` });
    }

    const confirmedReceipt = { ...receipt, status: "CONFIRMED", confirmedAt: new Date().toISOString() };
    const updatedReceipts = isNew
      ? [confirmedReceipt, ...receipts]
      : receipts.map((item) => item.id === receipt.id ? confirmedReceipt : item);
    try {
      writeLocalData(INVENTORY_KEY, updatedInventory);
      writeLocalData(MOVEMENTS_KEY, updatedMovements);
      saveReceipts(updatedReceipts);
      addMockAuditLog({ action: "CONFIRM", entityType: "GOODS_RECEIPT", entityId: receipt.id, performedBy: currentUser?.fullName || currentUser?.username || "Current User", reason: receipt.note, beforeAfter: receipt.items });
    } catch (error) {
      console.error("Unable to save goods receipt:", error);
      alert("The receipt could not be saved. Please check browser storage and try again.");
      return false;
    }
    setShowModal(false);
    setSelectedReceipt(null);
    resetForm();
    alert("Goods receipt confirmed. Inventory balances and movement history have been updated.");
    return true;
  };

  const handleCreateReceipt = (confirmNow = false) => {
    if (!form.supplier || !form.warehouseId || !form.date) {
      alert("Please select a supplier, warehouse, and receipt date.");
      return;
    }
    if (!suppliers.some((supplier) => supplier.name === form.supplier) ||
      !warehouses.some((warehouse) => warehouse.id === form.warehouseId)) {
      alert("Select an active supplier and warehouse.");
      return;
    }

    if (form.items.length === 0) {
      alert("A receipt must contain at least one product.");
      return;
    }

    const items = form.items.map((item) => {
      const product = products.find(
        (p) => Number(p.id) === Number(item.productId)
      );

      return {
        productId: Number(item.productId),
        sku: product?.sku || "",
        productName: product?.name || "Unknown product",
        quantity: Number(item.quantity),
        purchasePrice: Number(item.purchasePrice),
      };
    });

    const invalidItem = items.some(
      (item) =>
        !Number.isInteger(item.productId) ||
        !products.some((product) => Number(product.id) === item.productId && product.status === "Active") ||
        !Number.isInteger(item.quantity) ||
        item.quantity <= 0 ||
        !Number.isFinite(item.purchasePrice) ||
        item.purchasePrice < 0
    );

    if (invalidItem) {
      alert("Please select valid products and enter a whole-number quantity greater than 0 and a valid purchase price.");
      return;
    }

    const productIds = items.map((item) => item.productId);
    if (new Set(productIds).size !== productIds.length) {
      alert("A product can only appear once in a receipt. Please combine duplicate product lines.");
      return;
    }

    const existingDraft = receipts.find((receipt) => receipt.id === editingReceiptId && receipt.status === "DRAFT");
    const draftReceipt = {
      id: existingDraft?.id || getNextReceiptId(),
      supplier: form.supplier,
      warehouseId: form.warehouseId,
      date: form.date,
      note: form.note.trim(),
      items,
      status: "DRAFT",
    };

    if (confirmNow) {
      confirmReceiptDocument(draftReceipt, !existingDraft);
      return;
    }

    const updatedReceipts = existingDraft
      ? receipts.map((receipt) => receipt.id === existingDraft.id ? draftReceipt : receipt)
      : [draftReceipt, ...receipts];
    saveReceipts(updatedReceipts);
    addMockAuditLog({ action: existingDraft ? "UPDATE_DRAFT" : "CREATE_DRAFT", entityType: "GOODS_RECEIPT", entityId: draftReceipt.id, performedBy: currentUser?.fullName || currentUser?.username || "Current User", reason: draftReceipt.note });
    setShowModal(false);
    resetForm();
    alert(existingDraft ? "Draft updated successfully. Inventory has not been changed." : "Draft saved successfully. Inventory has not been changed.");
  };

  const deleteDraftReceipt = (receipt) => {
    if (receipt.status !== "DRAFT" || !window.confirm(`Delete draft ${receipt.id}? Confirmed receipts cannot be deleted.`)) return;
    const updatedReceipts = receipts.filter((item) => item.id !== receipt.id);
    saveReceipts(updatedReceipts);
    addMockAuditLog({ action: "DELETE_DRAFT", entityType: "GOODS_RECEIPT", entityId: receipt.id, performedBy: currentUser?.fullName || currentUser?.username || "Current User" });
    setSelectedReceipt(null);
  };


  const formatCurrency = (value) =>
    new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: "USD",
    }).format(value || 0);

  const getReceiptTotal = (receipt) =>
    receipt.items.reduce(
      (sum, item) => sum + item.quantity * item.purchasePrice,
      0
    );

  const getWarehouseName = (warehouseId) =>
    warehouses.find((w) => w.id === warehouseId)?.name || warehouseId;

  return (
    <div className="space-y-6">
      {/* Page heading */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 dark:text-white">
            Goods Receipts
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Record and manage goods received directly from suppliers.
          </p>
        </div>

        <button
          onClick={openCreateModal}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
        >
          <Plus size={18} />
          Create Receipt
        </button>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <SummaryCard
          title="Total Receipts"
          value={totalReceipts}
          icon={<ClipboardList size={22} />}
        />
        <SummaryCard
          title="Confirmed Receipts"
          value={confirmedReceipts}
          icon={<CheckCircle size={22} />}
        />
        <SummaryCard
          title="Draft Receipts"
          value={draftReceipts}
          icon={<Clock size={22} />}
        />
      </div>

      {/* Receipt table */}
      <div className="rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-col gap-3 border-b border-slate-200 p-4 dark:border-slate-800 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="font-semibold text-slate-800 dark:text-white">
            Receipt History
          </h2>

          <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
            <div className="relative">
              <Search
                size={17}
                className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
              />
              <input
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search receipt, supplier, product..."
                className="w-full rounded-lg border border-slate-200 py-2 pl-9 pr-3 text-sm outline-none focus:border-blue-500 dark:border-slate-700 dark:bg-slate-800 dark:text-white sm:w-64"
              />
            </div>

            <input type="date" aria-label="From date" value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white" />
            <input type="date" aria-label="To date" value={dateTo} onChange={(event) => setDateTo(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white" />

            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            >
              <option value="All">All statuses</option>
              <option value="CONFIRMED">Confirmed</option>
              <option value="DRAFT">Draft</option>
            </select>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[850px] text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800/60 dark:text-slate-400">
              <tr>
                <th className="px-5 py-3">Receipt ID</th>
                <th className="px-5 py-3">Supplier</th>
                <th className="px-5 py-3">Warehouse</th>
                <th className="px-5 py-3">Date</th>
                <th className="px-5 py-3">Items</th>
                <th className="px-5 py-3">Total</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Action</th>
              </tr>
            </thead>

            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {filteredReceipts.map((receipt) => (
                <tr key={receipt.id}>
                  <td className="px-5 py-4 font-semibold text-blue-600">
                    {receipt.id}
                  </td>
                  <td className="px-5 py-4 text-slate-700 dark:text-slate-200">
                    {receipt.supplier}
                  </td>
                  <td className="px-5 py-4 text-slate-600 dark:text-slate-300">
                    {getWarehouseName(receipt.warehouseId)}
                  </td>
                  <td className="px-5 py-4 text-slate-600 dark:text-slate-300">
                    {receipt.date}
                  </td>
                  <td className="px-5 py-4 text-slate-600 dark:text-slate-300">
                    {receipt.items.length}
                  </td>
                  <td className="px-5 py-4 font-medium text-slate-700 dark:text-slate-200">
                    {formatCurrency(getReceiptTotal(receipt))}
                  </td>
                  <td className="px-5 py-4">
                    <StatusBadge status={receipt.status} />
                  </td>
                  <td className="px-5 py-4">
                    <button
                      onClick={() => setSelectedReceipt(receipt)}
                      className="inline-flex items-center gap-1 rounded-lg px-3 py-2 text-blue-600 hover:bg-blue-50 dark:hover:bg-slate-800"
                    >
                      <Eye size={16} />
                      View
                    </button>
                  </td>
                </tr>
              ))}

              {filteredReceipts.length === 0 && (
                <tr>
                  <td
                    colSpan="8"
                    className="px-5 py-10 text-center text-slate-400"
                  >
                    No receipts found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Create receipt modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-xl bg-white shadow-xl dark:bg-slate-900">
            <div className="flex items-center justify-between border-b border-slate-200 p-5 dark:border-slate-800">
              <div>
                <h2 className="text-lg font-bold text-slate-800 dark:text-white">
                  {editingReceiptId ? `Edit Draft ${editingReceiptId}` : "Create Goods Receipt"}
                </h2>
                <p className="text-sm text-slate-500">
                  Record goods received directly from a supplier.
                </p>
              </div>
              <button onClick={() => setShowModal(false)}>
                <X className="text-slate-500" />
              </button>
            </div>

            <div className="space-y-5 p-5">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <FormField label="Supplier *">
                  <select
                    value={form.supplier}
                    onChange={(e) =>
                      setForm({ ...form, supplier: e.target.value })
                    }
                    className="form-input"
                  >
                    <option value="">Select supplier</option>
                    {suppliers.map((supplier) => (
                      <option key={supplier.id} value={supplier.name}>
                        {supplier.name}
                      </option>
                    ))}
                  </select>
                </FormField>

                <FormField label="Warehouse *">
                  <select
                    value={form.warehouseId}
                    onChange={(e) =>
                      setForm({ ...form, warehouseId: e.target.value })
                    }
                    className="form-input"
                  >
                    <option value="">Select warehouse</option>
                    {warehouses.map((warehouse) => (
                      <option key={warehouse.id} value={warehouse.id}>
                        {warehouse.name}
                      </option>
                    ))}
                  </select>
                </FormField>

                <FormField label="Receipt Date *">
                  <input
                    type="date"
                    value={form.date}
                    onChange={(e) =>
                      setForm({ ...form, date: e.target.value })
                    }
                    className="form-input"
                  />
                </FormField>
              </div>

              <div>
                <div className="mb-3 flex items-center justify-between">
                  <h3 className="font-semibold text-slate-800 dark:text-white">
                    Receipt Items
                  </h3>
                  <button
                    onClick={addItem}
                    className="text-sm font-medium text-blue-600 hover:text-blue-700"
                  >
                    + Add product
                  </button>
                </div>

                <div className="space-y-3">
                  {form.items.map((item, index) => (
                    <div
                      key={index}
                      className="grid grid-cols-1 items-end gap-3 rounded-lg border border-slate-200 p-3 dark:border-slate-700 sm:grid-cols-[2fr_1fr_1fr_auto]"
                    >
                      <FormField label="Product *">
                        <select
                          value={item.productId}
                          onChange={(e) =>
                            updateItem(index, "productId", e.target.value)
                          }
                          className="form-input"
                        >
                          <option value="">Select product</option>
                          {products
                            .filter((product) => product.status === "Active")
                            .map((product) => (
                              <option key={product.id} value={product.id}>
                                {product.sku} - {product.name}
                              </option>
                            ))}
                        </select>
                      </FormField>

                      <FormField label="Quantity *">
                        <input
                          type="number"
                          min="1"
                          step="1"
                          value={item.quantity}
                          onChange={(e) =>
                            updateItem(index, "quantity", e.target.value)
                          }
                          placeholder="0"
                          className="form-input"
                        />
                      </FormField>

                      <FormField label="Purchase Price *">
                        <input
                          type="number"
                          min="0"
                          step="0.01"
                          value={item.purchasePrice}
                          onChange={(e) =>
                            updateItem(index, "purchasePrice", e.target.value)
                          }
                          placeholder="0.00"
                          className="form-input"
                        />
                      </FormField>

                      <button
                        onClick={() => removeItem(index)}
                        disabled={form.items.length === 1}
                        className="rounded-lg p-2 text-red-500 hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-30 dark:hover:bg-slate-800"
                        title="Remove product"
                      >
                        <Trash2 size={18} />
                      </button>
                    </div>
                  ))}
                </div>
              </div>

              <FormField label="Notes (optional)">
                <textarea
                  value={form.note}
                  onChange={(e) =>
                    setForm({ ...form, note: e.target.value })
                  }
                  rows="3"
                  placeholder="Record shortage, excess, damaged goods, or other notes..."
                  className="form-input"
                />
              </FormField>

              <div className="flex flex-col-reverse justify-end gap-3 border-t border-slate-200 pt-4 dark:border-slate-800 sm:flex-row">
                <button
                  onClick={() => setShowModal(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-600 dark:border-slate-700 dark:text-slate-300"
                >
                  Cancel
                </button>
                <button
                  onClick={() => handleCreateReceipt(false)}
                  className="rounded-lg border border-blue-600 px-4 py-2 text-sm font-semibold text-blue-600"
                >
                  {editingReceiptId ? "Update Draft" : "Save Draft"}
                </button>
                <button onClick={() => handleCreateReceipt(true)} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700">
                  {editingReceiptId ? "Update and Confirm" : "Confirm Receipt"}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Receipt detail modal */}
      {selectedReceipt && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-2xl rounded-xl bg-white shadow-xl dark:bg-slate-900">
            <div className="flex items-center justify-between border-b border-slate-200 p-5 dark:border-slate-800">
              <div>
                <h2 className="text-lg font-bold text-slate-800 dark:text-white">
                  {selectedReceipt.id}
                </h2>
                <StatusBadge status={selectedReceipt.status} />
              </div>
              <button onClick={() => setSelectedReceipt(null)}>
                <X className="text-slate-500" />
              </button>
            </div>

            <div className="space-y-4 p-5">
              <div className="grid grid-cols-2 gap-4 text-sm">
                <Detail label="Supplier" value={selectedReceipt.supplier} />
                <Detail
                  label="Warehouse"
                  value={getWarehouseName(selectedReceipt.warehouseId)}
                />
                <Detail label="Receipt Date" value={selectedReceipt.date} />
                <Detail
                  label="Total Amount"
                  value={formatCurrency(getReceiptTotal(selectedReceipt))}
                />
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800">
                    <tr>
                      <th className="p-3">Product</th>
                      <th className="p-3">Quantity</th>
                      <th className="p-3">Purchase Price</th>
                      <th className="p-3">Subtotal</th>
                    </tr>
                  </thead>
                  <tbody>
                    {selectedReceipt.items.map((item, index) => (
                      <tr
                        key={index}
                        className="border-b border-slate-100 dark:border-slate-800"
                      >
                        <td className="p-3">
                          <div className="font-medium text-slate-700 dark:text-slate-200">
                            {item.productName}
                          </div>
                          <div className="text-xs text-slate-400">
                            {item.sku}
                          </div>
                        </td>
                        <td className="p-3">{item.quantity}</td>
                        <td className="p-3">
                          {formatCurrency(item.purchasePrice)}
                        </td>
                        <td className="p-3">
                          {formatCurrency(
                            item.quantity * item.purchasePrice
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {selectedReceipt.note && (
                <div className="rounded-lg bg-slate-50 p-3 text-sm dark:bg-slate-800">
                  <p className="font-medium text-slate-700 dark:text-slate-200">
                    Notes
                  </p>
                  <p className="mt-1 text-slate-500">
                    {selectedReceipt.note}
                  </p>
                </div>
              )}

              <div className="flex flex-wrap justify-end gap-2 border-t border-slate-200 pt-4 dark:border-slate-800">
                {selectedReceipt.status === "DRAFT" && (
                  <>
                    <button onClick={() => openEditDraft(selectedReceipt)} className="rounded-lg border border-blue-600 px-4 py-2 text-sm font-medium text-blue-600">Edit Draft</button>
                    <button onClick={() => deleteDraftReceipt(selectedReceipt)} className="rounded-lg border border-red-300 px-4 py-2 text-sm font-medium text-red-600">Delete Draft</button>
                    <button onClick={() => confirmReceiptDocument(selectedReceipt)} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white">Confirm Receipt</button>
                  </>
                )}
                <button onClick={() => setSelectedReceipt(null)} className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-600 dark:border-slate-700 dark:text-slate-300">Close</button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function SummaryCard({ title, value, icon }) {
  return (
    <div className="flex items-center gap-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
      <div className="rounded-lg bg-blue-50 p-3 text-blue-600 dark:bg-blue-950">
        {icon}
      </div>
      <div>
        <p className="text-sm text-slate-500">{title}</p>
        <p className="text-2xl font-bold text-slate-800 dark:text-white">
          {value}
        </p>
      </div>
    </div>
  );
}

function StatusBadge({ status }) {
  const confirmed = status === "CONFIRMED";

  return (
    <span
      className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${
        confirmed
          ? "bg-green-100 text-green-700 dark:bg-green-950 dark:text-green-300"
          : "bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300"
      }`}
    >
      {confirmed ? "Confirmed" : "Draft"}
    </span>
  );
}

function FormField({ label, children }) {
  return (
    <label className="block min-w-0">
      <span className="mb-1.5 block text-xs font-medium text-slate-600 dark:text-slate-300">
        {label}
      </span>
      {children}
    </label>
  );
}

function Detail({ label, value }) {
  return (
    <div>
      <p className="text-xs text-slate-500">{label}</p>
      <p className="mt-1 font-medium text-slate-700 dark:text-slate-200">
        {value}
      </p>
    </div>
  );
}

export default GoodsReceipts;
