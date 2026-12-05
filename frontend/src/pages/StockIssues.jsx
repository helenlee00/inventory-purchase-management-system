import { useMemo, useState } from "react";
import { CheckCircle2, ClipboardList, Clock3, Eye, Plus, Search, Trash2 } from "lucide-react";
import StockIssueModal from "../components/stock-issues/StockIssueModal";
import { getMockProducts } from "../services/mockCatalog";
import { getMockInventory, getMockMovements, saveMockInventory, saveMockMovements } from "../services/mockInventory";
import { getMockWarehouses } from "../services/mockWarehouses";
import { getMockStockIssues, saveMockStockIssues } from "../services/mockStockIssues";
import { useAuth } from "../context/AuthContext";
import { addMockAuditLog } from "../services/mockAuditLogs";

const typeLabels = { SALE: "Sale", DAMAGED_EXPIRED: "Damaged / Expired", INTERNAL_USE: "Internal Use", OTHER: "Other" };

function StockIssues() {
  const { currentUser } = useAuth();
  const [issues, setIssues] = useState(() => getMockStockIssues());
  const [products] = useState(() => getMockProducts());
  const [warehouses] = useState(() => getMockWarehouses().filter((warehouse) => warehouse.status === "ACTIVE"));
  const [showModal, setShowModal] = useState(false);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [typeFilter, setTypeFilter] = useState("ALL");
  const [expandedId, setExpandedId] = useState(null);

  const filteredIssues = useMemo(() => issues.filter((issue) => {
    const query = search.trim().toLowerCase();
    const searchable = [issue.id, issue.reason, issue.note, ...(issue.items || []).flatMap((item) => [item.productName, item.sku])].join(" ").toLowerCase();
    return searchable.includes(query) &&
      (statusFilter === "ALL" || issue.status === statusFilter) &&
      (typeFilter === "ALL" || issue.type === typeFilter);
  }), [issues, search, statusFilter, typeFilter]);

  const saveDraft = (form) => {
    const nextNumber = Math.max(0, ...issues.map((issue) => Number(issue.id.replace("SI-", "")) || 0)) + 1;
    const issue = {
      ...form,
      id: `SI-${String(nextNumber).padStart(3, "0")}`,
      status: "DRAFT",
      createdAt: new Date().toISOString(),
    };
    const updated = [issue, ...issues];
    saveMockStockIssues(updated);
    setIssues(updated);
    addMockAuditLog({ action: "CREATE_DRAFT", entityType: "STOCK_ISSUE", entityId: issue.id, performedBy: currentUser?.fullName || currentUser?.username || "Current User", reason: issue.reason || issue.note });
    setShowModal(false);
    return { success: true };
  };

  const confirmIssue = (issue) => {
    const currentInventory = getMockInventory().map((balance) => ({ ...balance }));
    const currentMovements = getMockMovements();
    const warehouse = warehouses.find((item) => item.id === issue.warehouseId);
    if (!warehouse) return window.alert("This warehouse is no longer active. The draft was kept unchanged.");

    const insufficient = issue.items.find((line) => {
      const available = currentInventory
        .filter((balance) => Number(balance.productId) === Number(line.productId) && balance.warehouseId === issue.warehouseId)
        .reduce((total, balance) => total + Number(balance.quantity), 0);
      return available < line.quantity;
    });
    if (insufficient) {
      const available = currentInventory
        .filter((balance) => Number(balance.productId) === Number(insufficient.productId) && balance.warehouseId === issue.warehouseId)
        .reduce((total, balance) => total + Number(balance.quantity), 0);
      return window.alert(`Not enough stock for ${insufficient.productName}. Available: ${available}; requested: ${insufficient.quantity}.`);
    }
    if (!window.confirm(`Confirm ${issue.id}? This will reduce inventory at ${warehouse.name}.`)) return;

    const updatedInventory = currentInventory;
    const updatedMovements = [...currentMovements];
    issue.items.forEach((line) => {
      const balance = updatedInventory.find((item) => Number(item.productId) === Number(line.productId) && item.warehouseId === issue.warehouseId);
      balance.quantity -= line.quantity;
      const nextMovementId = Math.max(0, ...updatedMovements.map((movement) => Number(movement.id) || 0)) + 1;
      updatedMovements.push({
        id: nextMovementId,
        productId: line.productId,
        warehouseId: issue.warehouseId,
        type: "STOCK_ISSUE",
        issueType: issue.type,
        quantityChange: -line.quantity,
        reference: issue.id,
        date: issue.date,
        note: issue.reason || issue.note || "Sale",
      });
    });

    const updatedIssues = issues.map((item) => item.id === issue.id
      ? { ...item, status: "CONFIRMED", confirmedAt: new Date().toISOString() }
      : item);
    try {
      saveMockInventory(updatedInventory);
      saveMockMovements(updatedMovements);
      saveMockStockIssues(updatedIssues);
      setIssues(updatedIssues);
      addMockAuditLog({ action: "CONFIRM", entityType: "STOCK_ISSUE", entityId: issue.id, performedBy: currentUser?.fullName || currentUser?.username || "Current User", reason: issue.reason || issue.note, beforeAfter: issue.items });
      window.alert("Stock issue confirmed. Inventory and movement history have been updated.");
    } catch {
      window.alert("The issue could not be saved. Please check browser storage and try again.");
    }
  };

  const deleteDraft = (issue) => {
    if (issue.status !== "DRAFT" || !window.confirm(`Delete draft ${issue.id}? Confirmed issues cannot be deleted.`)) return;
    const updated = issues.filter((item) => item.id !== issue.id);
    saveMockStockIssues(updated);
    setIssues(updated);
    addMockAuditLog({ action: "DELETE_DRAFT", entityType: "STOCK_ISSUE", entityId: issue.id, performedBy: currentUser?.fullName || currentUser?.username || "Current User" });
  };

  const confirmedCount = issues.filter((issue) => issue.status === "CONFIRMED").length;
  const draftCount = issues.filter((issue) => issue.status === "DRAFT").length;

  return (
    <div className="mx-auto max-w-[1500px] space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4"><div><div className="flex items-center gap-2 text-xs text-slate-400"><span>Inventory Operations</span><span>/</span><span className="text-emerald-700 dark:text-emerald-400">Stock Issues</span></div><h1 className="mt-2 text-2xl font-bold text-slate-800 dark:text-white">Stock Issues</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Record sales, damaged goods, internal use, and other stock issues.</p></div><button onClick={() => setShowModal(true)} className="inline-flex items-center gap-2 rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800"><Plus size={18} />Create Stock Issue</button></div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3"><StatCard title="Total Issues" value={issues.length} icon={ClipboardList} /><StatCard title="Confirmed" value={confirmedCount} icon={CheckCircle2} /><StatCard title="Drafts" value={draftCount} icon={Clock3} /></div>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-col gap-3 border-b border-slate-100 p-4 dark:border-slate-800 xl:flex-row xl:items-center xl:justify-between"><div className="relative w-full xl:max-w-md"><Search size={17} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search issue, product, SKU or reason..." className="w-full rounded-lg border border-slate-200 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white" /></div><div className="flex flex-wrap gap-2"><select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"><option value="ALL">All statuses</option><option value="DRAFT">Draft</option><option value="CONFIRMED">Confirmed</option></select><select value={typeFilter} onChange={(event) => setTypeFilter(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"><option value="ALL">All issue types</option>{Object.entries(typeLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></div></div>
        <div className="overflow-x-auto"><table className="w-full min-w-[820px] text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800 dark:text-slate-400"><tr><th className="px-5 py-4">Issue</th><th className="px-5 py-4">Date</th><th className="px-5 py-4">Warehouse</th><th className="px-5 py-4">Type</th><th className="px-5 py-4">Lines / Qty</th><th className="px-5 py-4">Status</th><th className="px-5 py-4 text-right">Actions</th></tr></thead><tbody className="divide-y divide-slate-100 dark:divide-slate-800">
          {filteredIssues.length === 0 ? <tr><td colSpan="7" className="px-5 py-12 text-center text-slate-400">No stock issues match these filters.</td></tr> : filteredIssues.map((issue) => {
            const warehouse = warehouses.find((item) => item.id === issue.warehouseId);
            const totalQuantity = issue.items.reduce((sum, item) => sum + item.quantity, 0);
            const expanded = expandedId === issue.id;
            return <FragmentRows key={issue.id} issue={issue} warehouseName={warehouse?.name || issue.warehouseId} totalQuantity={totalQuantity} expanded={expanded} onExpand={() => setExpandedId(expanded ? null : issue.id)} onConfirm={() => confirmIssue(issue)} onDelete={() => deleteDraft(issue)} />;
          })}
        </tbody></table></div>
      </section>
      {showModal && <StockIssueModal products={products} warehouses={warehouses} inventory={getMockInventory()} onClose={() => setShowModal(false)} onSave={saveDraft} />}
    </div>
  );
}

function FragmentRows({ issue, warehouseName, totalQuantity, expanded, onExpand, onConfirm, onDelete }) {
  return <>
    <tr className="hover:bg-emerald-50/40 dark:hover:bg-slate-800/50"><td className="px-5 py-4 font-semibold text-slate-800 dark:text-white">{issue.id}</td><td className="px-5 py-4 text-slate-600 dark:text-slate-300">{issue.date}</td><td className="px-5 py-4 text-slate-600 dark:text-slate-300">{warehouseName}</td><td className="px-5 py-4">{typeLabels[issue.type] || issue.type}</td><td className="px-5 py-4">{issue.items.length} / {totalQuantity}</td><td className="px-5 py-4"><span className={`rounded-full px-3 py-1 text-xs font-semibold ${issue.status === "CONFIRMED" ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}`}>{issue.status === "CONFIRMED" ? "Confirmed" : "Draft"}</span></td><td className="px-5 py-4"><div className="flex justify-end gap-1"><button onClick={onExpand} title="View lines" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-emerald-700 dark:hover:bg-slate-700"><Eye size={17} /></button>{issue.status === "DRAFT" && <><button onClick={onConfirm} className="rounded-lg px-3 py-2 text-xs font-semibold text-emerald-700 hover:bg-emerald-50">Confirm</button><button onClick={onDelete} title="Delete draft" className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600"><Trash2 size={17} /></button></>}</div></td></tr>
    {expanded && <tr><td colSpan="7" className="bg-slate-50 px-5 py-4 dark:bg-slate-800/50"><div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-sm font-medium text-slate-700 dark:text-slate-200">{issue.reason || (issue.type === "SALE" ? "Sale" : "No reason")}</p>{issue.note && <p className="mt-1 text-sm text-slate-500">{issue.note}</p>}</div><div className="space-y-1">{issue.items.map((item) => <p key={item.productId} className="text-sm text-slate-600 dark:text-slate-300">{item.productName} ({item.sku}): <strong>{item.quantity}</strong></p>)}</div></div></td></tr>}
  </>;
}

function StatCard({ title, value, icon: Icon }) {
  return <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"><div className="flex items-center justify-between"><p className="text-sm text-slate-500 dark:text-slate-400">{title}</p><div className="rounded-lg bg-emerald-50 p-2 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400"><Icon size={19} /></div></div><p className="mt-3 text-2xl font-bold text-slate-800 dark:text-white">{value}</p></div>;
}

export default StockIssues;
