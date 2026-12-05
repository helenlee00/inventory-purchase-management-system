import { useMemo, useState } from "react";
import { AlertTriangle, CheckCircle2, Eye, Plus, Search, SlidersHorizontal } from "lucide-react";
import StockAdjustmentModal from "../components/stock-adjustments/StockAdjustmentModal";
import { useAuth } from "../context/AuthContext";
import { getMockStockCounts, saveMockStockCounts } from "../services/mockStockCounts";
import { getMockInventory, getMockMovements, saveMockInventory, saveMockMovements } from "../services/mockInventory";
import { getMockStockAdjustments, saveMockStockAdjustments } from "../services/mockStockAdjustments";
import { addMockAuditLog } from "../services/mockAuditLogs";
import { getMockWarehouses } from "../services/mockWarehouses";

function StockAdjustments() {
  const { currentUser } = useAuth();
  const [adjustments, setAdjustments] = useState(() => getMockStockAdjustments());
  const [counts, setCounts] = useState(() => getMockStockCounts());
  const [warehouses] = useState(() => getMockWarehouses());
  const [search, setSearch] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [expandedId, setExpandedId] = useState(null);

  const candidates = useMemo(() => counts
    .filter((count) => count.status === "COMPLETED" && !count.adjustmentId && count.items.some((item) => Number(item.variance) !== 0))
    .map((count) => ({ ...count, warehouseName: warehouses.find((warehouse) => warehouse.id === count.warehouseId)?.name || count.warehouseId })), [counts, warehouses]);

  const filteredAdjustments = useMemo(() => adjustments.filter((adjustment) => {
    const searchable = [adjustment.id, adjustment.countId, adjustment.reason, adjustment.warehouseName].join(" ").toLowerCase();
    return searchable.includes(search.trim().toLowerCase());
  }), [adjustments, search]);

  const confirmAdjustment = ({ countId, reason, date }) => {
    const count = counts.find((item) => item.id === countId);
    if (!count || count.status !== "COMPLETED" || count.adjustmentId) return { error: "This stock count is unavailable or already adjusted." };
    const lines = count.items.filter((item) => Number(item.variance) !== 0);
    if (!lines.length) return { error: "The selected count has no variance to adjust." };

    const inventory = getMockInventory().map((balance) => ({ ...balance }));
    const warehouse = warehouses.find((item) => item.id === count.warehouseId);
    const changes = lines.map((line) => {
      const matching = inventory.filter((balance) => Number(balance.productId) === Number(line.productId) && balance.warehouseId === count.warehouseId);
      const currentQuantity = matching.reduce((sum, balance) => sum + Number(balance.quantity), 0);
      return { line, matching, currentQuantity, afterQuantity: currentQuantity + Number(line.variance) };
    });

    const changedSinceCount = changes.find(({ line, currentQuantity }) => currentQuantity !== Number(line.systemQuantity));
    if (changedSinceCount) return { error: `Stock for ${changedSinceCount.line.productName} changed after this count. Create a new count before adjusting.` };
    const invalidResult = changes.find(({ line, afterQuantity }) => afterQuantity < 0 || afterQuantity !== Number(line.countedQuantity));
    if (invalidResult) return { error: `The resulting balance for ${invalidResult.line.productName} is invalid. No changes were saved.` };

    const adjustmentNumber = Math.max(0, ...adjustments.map((item) => Number(item.id.replace("ADJ-", "")) || 0)) + 1;
    const adjustmentId = `ADJ-${String(adjustmentNumber).padStart(3, "0")}`;
    if (!window.confirm(`Confirm ${adjustmentId} from ${count.id} for ${warehouse?.name || count.warehouseId}?\nReason: ${reason}\nThis will change stock and cannot be undone.`)) return { error: "Adjustment cancelled." };

    let nextBalanceId = Math.max(0, ...inventory.map((item) => Number(item.id) || 0)) + 1;
    const updatedMovements = [...getMockMovements()];
    const adjustmentItems = [];
    changes.forEach(({ line, matching, currentQuantity, afterQuantity }) => {
      let remainingDelta = Number(line.variance);
      if (remainingDelta > 0 && matching.length) {
        matching[0].quantity += remainingDelta;
        remainingDelta = 0;
      } else if (remainingDelta > 0) {
        inventory.push({ id: nextBalanceId++, productId: line.productId, warehouseId: count.warehouseId, quantity: remainingDelta });
        remainingDelta = 0;
      } else {
        for (const balance of matching) {
          if (remainingDelta === 0) break;
          const reduction = Math.min(Number(balance.quantity), Math.abs(remainingDelta));
          balance.quantity -= reduction;
          remainingDelta += reduction;
        }
      }
      const movementId = Math.max(0, ...updatedMovements.map((movement) => Number(movement.id) || 0)) + 1;
      updatedMovements.push({ id: movementId, productId: line.productId, warehouseId: count.warehouseId, type: "STOCK_ADJUSTMENT", quantityChange: Number(line.variance), reference: adjustmentId, date, note: reason });
      adjustmentItems.push({ productId: line.productId, sku: line.sku, productName: line.productName, beforeQuantity: currentQuantity, quantityChange: Number(line.variance), afterQuantity });
    });

    const adjustment = { id: adjustmentId, countId: count.id, warehouseId: count.warehouseId, warehouseName: warehouse?.name || count.warehouseId, date, reason, status: "CONFIRMED", createdBy: currentUser?.fullName || currentUser?.username || "Current User", items: adjustmentItems };
    const updatedAdjustments = [adjustment, ...adjustments];
    const updatedCounts = counts.map((item) => item.id === count.id ? { ...item, adjustmentId, adjustedAt: new Date().toISOString() } : item);

    try {
      saveMockInventory(inventory);
      saveMockMovements(updatedMovements);
      saveMockStockAdjustments(updatedAdjustments);
      saveMockStockCounts(updatedCounts);
      addMockAuditLog({ action: "CONFIRM", entityType: "STOCK_ADJUSTMENT", entityId: adjustmentId, performedBy: adjustment.createdBy, reason, beforeAfter: adjustmentItems });
      setAdjustments(updatedAdjustments);
      setCounts(updatedCounts);
      setShowModal(false);
      return { success: true };
    } catch {
      return { error: "The adjustment could not be saved. Check browser storage; no further changes were attempted." };
    }
  };

  return <div className="mx-auto max-w-[1500px] space-y-6">
    <div className="flex flex-wrap items-center justify-between gap-4"><div><div className="flex items-center gap-2 text-xs text-slate-400"><span>Inventory Operations</span><span>/</span><span className="text-emerald-700 dark:text-emerald-400">Stock Adjustments</span></div><h1 className="mt-2 text-2xl font-bold text-slate-800 dark:text-white">Stock Adjustments</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Apply authorized corrections from submitted stock counts.</p></div><button disabled={!candidates.length} onClick={() => setShowModal(true)} className="inline-flex items-center gap-2 rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-40"><Plus size={18} />Create Adjustment</button></div>
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-3"><StatCard title="Total Adjustments" value={adjustments.length} icon={SlidersHorizontal} /><StatCard title="Confirmed" value={adjustments.filter((item) => item.status === "CONFIRMED").length} icon={CheckCircle2} /><StatCard title="Counts Awaiting Adjustment" value={candidates.length} icon={AlertTriangle} /></div>
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"><div className="border-b border-slate-100 p-4 dark:border-slate-800"><div className="relative w-full sm:max-w-md"><Search size={17} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search adjustment, count, warehouse or reason..." className="w-full rounded-lg border border-slate-200 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white" /></div></div><div className="overflow-x-auto"><table className="w-full min-w-[850px] text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800 dark:text-slate-400"><tr><th className="px-5 py-4">Adjustment</th><th className="px-5 py-4">Source Count</th><th className="px-5 py-4">Warehouse</th><th className="px-5 py-4">Date</th><th className="px-5 py-4">Reason</th><th className="px-5 py-4">Lines</th><th className="px-5 py-4">Status</th><th className="px-5 py-4 text-right">Details</th></tr></thead><tbody className="divide-y divide-slate-100 dark:divide-slate-800">{filteredAdjustments.length === 0 ? <tr><td colSpan="8" className="px-5 py-12 text-center text-slate-400">No confirmed adjustments yet.</td></tr> : filteredAdjustments.map((adjustment) => <AdjustmentRow key={adjustment.id} adjustment={adjustment} expanded={expandedId === adjustment.id} onToggle={() => setExpandedId(expandedId === adjustment.id ? null : adjustment.id)} />)}</tbody></table></div></section>
    {showModal && <StockAdjustmentModal counts={candidates} onClose={() => setShowModal(false)} onConfirm={confirmAdjustment} />}
  </div>;
}

function AdjustmentRow({ adjustment, expanded, onToggle }) {
  return <>
    <tr className="hover:bg-emerald-50/40 dark:hover:bg-slate-800/50"><td className="px-5 py-4 font-semibold text-slate-800 dark:text-white">{adjustment.id}</td><td className="px-5 py-4">{adjustment.countId}</td><td className="px-5 py-4">{adjustment.warehouseName}</td><td className="px-5 py-4">{adjustment.date}</td><td className="max-w-[250px] truncate px-5 py-4" title={adjustment.reason}>{adjustment.reason}</td><td className="px-5 py-4">{adjustment.items.length}</td><td className="px-5 py-4"><span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">Confirmed</span></td><td className="px-5 py-4 text-right"><button onClick={onToggle} title="View adjustment details" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-emerald-700 dark:hover:bg-slate-700"><Eye size={17} /></button></td></tr>
    {expanded && <tr><td colSpan="8" className="bg-slate-50 px-5 py-4 dark:bg-slate-800/50"><p className="mb-3 text-sm text-slate-600 dark:text-slate-300">Created by {adjustment.createdBy}</p><div className="space-y-1">{adjustment.items.map((item) => <p key={item.productId} className="text-sm text-slate-700 dark:text-slate-200">{item.productName} ({item.sku}): {item.beforeQuantity} → {item.afterQuantity} ({item.quantityChange > 0 ? "+" : ""}{item.quantityChange})</p>)}</div></td></tr>}
  </>;
}

function StatCard({ title, value, icon: Icon }) {
  return <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"><div className="flex items-center justify-between"><p className="text-sm text-slate-500 dark:text-slate-400">{title}</p><div className="rounded-lg bg-emerald-50 p-2 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400"><Icon size={19} /></div></div><p className="mt-3 text-2xl font-bold text-slate-800 dark:text-white">{value}</p></div>;
}

export default StockAdjustments;
