import { useMemo, useState } from "react";
import { CheckCircle2, ClipboardCheck, Clock3, Eye, Plus, Search, Trash2 } from "lucide-react";
import StockCountModal from "../components/stock-counts/StockCountModal";
import { getMockProducts } from "../services/mockCatalog";
import { getMockInventory } from "../services/mockInventory";
import { getMockWarehouses } from "../services/mockWarehouses";
import { getMockStockCounts, saveMockStockCounts } from "../services/mockStockCounts";
import { useAuth } from "../context/AuthContext";
import { addMockAuditLog } from "../services/mockAuditLogs";

function StockCounts() {
  const { currentUser } = useAuth();
  const [counts, setCounts] = useState(() => getMockStockCounts());
  const [products] = useState(() => getMockProducts());
  const [inventory] = useState(() => getMockInventory());
  const [warehouses] = useState(() => getMockWarehouses());
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [editingCount, setEditingCount] = useState(null);

  const filteredCounts = useMemo(() => counts.filter((count) => {
    const warehouse = warehouses.find((item) => item.id === count.warehouseId);
    return `${count.id} ${warehouse?.name || ""}`.toLowerCase().includes(search.trim().toLowerCase()) &&
      (statusFilter === "ALL" || count.status === statusFilter);
  }), [counts, warehouses, search, statusFilter]);

  const saveCount = (form) => {
    if (editingCount && editingCount.status === "COMPLETED") return { error: "Submitted counts are read-only." };
    let updated;
    if (editingCount && editingCount.id) {
      updated = counts.map((count) => count.id === editingCount.id ? { ...count, ...form } : count);
    } else {
      const nextNumber = Math.max(0, ...counts.map((count) => Number(count.id.replace("SC-", "")) || 0)) + 1;
      updated = [{ ...form, id: `SC-${String(nextNumber).padStart(3, "0")}`, createdAt: new Date().toISOString() }, ...counts];
    }
    saveMockStockCounts(updated);
    setCounts(updated);
    addMockAuditLog({ action: form.status === "COMPLETED" ? "SUBMIT" : editingCount?.id ? "UPDATE_DRAFT" : "CREATE_DRAFT", entityType: "STOCK_COUNT", entityId: editingCount?.id || updated[0].id, performedBy: currentUser?.fullName || currentUser?.username || "Current User", beforeAfter: form.items });
    setEditingCount(null);
    return { success: true };
  };

  const deleteDraft = (count) => {
    if (count.status !== "DRAFT" || !window.confirm(`Delete draft count ${count.id}?`)) return;
    const updated = counts.filter((item) => item.id !== count.id);
    saveMockStockCounts(updated);
    setCounts(updated);
    addMockAuditLog({ action: "DELETE_DRAFT", entityType: "STOCK_COUNT", entityId: count.id, performedBy: currentUser?.fullName || currentUser?.username || "Current User" });
  };

  const completedCount = counts.filter((count) => count.status === "COMPLETED").length;
  const draftCount = counts.length - completedCount;

  return <div className="mx-auto max-w-[1500px] space-y-6">
    <div className="flex flex-wrap items-center justify-between gap-4"><div><div className="flex items-center gap-2 text-xs text-slate-400"><span>Inventory Operations</span><span>/</span><span className="text-emerald-700 dark:text-emerald-400">Stock Counts</span></div><h1 className="mt-2 text-2xl font-bold text-slate-800 dark:text-white">Stock Counts</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Record physical quantities and compare them with the system snapshot.</p></div><button onClick={() => setEditingCount(false)} className="inline-flex items-center gap-2 rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800"><Plus size={18} />Create Stock Count</button></div>
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-3"><StatCard title="Total Counts" value={counts.length} icon={ClipboardCheck} /><StatCard title="Submitted" value={completedCount} icon={CheckCircle2} /><StatCard title="Drafts" value={draftCount} icon={Clock3} /></div>
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
      <div className="flex flex-col gap-3 border-b border-slate-100 p-4 dark:border-slate-800 sm:flex-row sm:items-center sm:justify-between"><div className="relative w-full sm:max-w-md"><Search size={17} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search count or warehouse..." className="w-full rounded-lg border border-slate-200 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white" /></div><select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"><option value="ALL">All statuses</option><option value="DRAFT">Draft</option><option value="COMPLETED">Submitted</option></select></div>
      <div className="overflow-x-auto"><table className="w-full min-w-[800px] text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800 dark:text-slate-400"><tr><th className="px-5 py-4">Count</th><th className="px-5 py-4">Warehouse</th><th className="px-5 py-4">Date</th><th className="px-5 py-4">Products Counted</th><th className="px-5 py-4">Variances</th><th className="px-5 py-4">Status</th><th className="px-5 py-4 text-right">Actions</th></tr></thead><tbody className="divide-y divide-slate-100 dark:divide-slate-800">
        {filteredCounts.length === 0 ? <tr><td colSpan="7" className="px-5 py-12 text-center text-slate-400">No stock counts found.</td></tr> : filteredCounts.map((count) => {
          const varianceCount = count.items.filter((item) => item.variance !== null && item.variance !== 0).length;
          const warehouse = warehouses.find((item) => item.id === count.warehouseId);
          return <tr key={count.id} className="hover:bg-emerald-50/40 dark:hover:bg-slate-800/50"><td className="px-5 py-4 font-semibold text-slate-800 dark:text-white">{count.id}</td><td className="px-5 py-4 text-slate-600 dark:text-slate-300">{warehouse?.name || count.warehouseId}</td><td className="px-5 py-4">{count.date}</td><td className="px-5 py-4">{count.items.filter((item) => item.countedQuantity !== null).length} / {count.items.length}</td><td className="px-5 py-4">{count.status === "COMPLETED" ? varianceCount : "—"}</td><td className="px-5 py-4"><span className={`rounded-full px-3 py-1 text-xs font-semibold ${count.status === "COMPLETED" ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}`}>{count.status === "COMPLETED" ? "Submitted" : "Draft"}</span></td><td className="px-5 py-4"><div className="flex justify-end gap-1"><button onClick={() => setEditingCount(count)} title={count.status === "COMPLETED" ? "View count" : "Continue count"} className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-emerald-700 dark:hover:bg-slate-700"><Eye size={17} /></button>{count.status === "DRAFT" && <button onClick={() => deleteDraft(count)} title="Delete draft" className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600"><Trash2 size={17} /></button>}</div></td></tr>;
        })}
      </tbody></table></div>
    </section>
    {editingCount !== null && <StockCountModal count={editingCount || null} warehouses={warehouses.filter((warehouse) => warehouse.status === "ACTIVE" || warehouse.id === editingCount?.warehouseId)} products={products} inventory={inventory} onClose={() => setEditingCount(null)} onSave={saveCount} />}
  </div>;
}

function StatCard({ title, value, icon: Icon }) {
  return <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"><div className="flex items-center justify-between"><p className="text-sm text-slate-500 dark:text-slate-400">{title}</p><div className="rounded-lg bg-emerald-50 p-2 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400"><Icon size={19} /></div></div><p className="mt-3 text-2xl font-bold text-slate-800 dark:text-white">{value}</p></div>;
}

export default StockCounts;
