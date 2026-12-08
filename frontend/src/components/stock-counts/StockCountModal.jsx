import { useState } from "react";
import { ClipboardCheck, X } from "lucide-react";

const TODAY = new Date().toISOString().slice(0, 10);

export default function StockCountModal({ count, warehouses, products, inventory, onClose, onSave }) {
  const [warehouseId, setWarehouseId] = useState(count?.warehouseId || (warehouses[0] ? String(warehouses[0].id) : ""));
  const [countDate, setCountDate] = useState(count?.date || TODAY);
  const [note, setNote] = useState(count?.note || "");
  const [actual, setActual] = useState(() => Object.fromEntries((count?.items || []).map((item) => [item.productId, String(item.countedQuantity ?? "")])));
  const [error, setError] = useState("");
  const readOnly = Boolean(count && count.status !== "DRAFT");

  const items = count?.items || products.map((product) => {
    const quantity = inventory
      .filter((balance) => Number(balance.productId) === Number(product.id) && balance.warehouseId === warehouseId)
      .reduce((total, balance) => total + Number(balance.quantity), 0);
    return { productId: product.id, sku: product.sku, productName: product.name, systemQuantity: quantity };
  });

  const submit = async (event, status) => {
    event.preventDefault();
    if (!warehouseId || !countDate) return setError("Select a warehouse and count date.");
    if (status === "COMPLETED" && items.some((item) => actual[item.productId] === undefined || actual[item.productId] === "" || !Number.isFinite(Number(actual[item.productId])) || Number(actual[item.productId]) < 0 || Number(Number(actual[item.productId]).toFixed(3)) !== Number(actual[item.productId]))) {
      return setError("Enter a quantity from zero with no more than 3 decimal places for every product before submitting.");
    }
    const countItems = items.map((item) => {
      const countedValue = actual[item.productId];
      const countedQuantity = countedValue === undefined || countedValue === "" ? null : Number(countedValue);
      return { ...item, countedQuantity, variance: countedQuantity === null ? null : countedQuantity - item.systemQuantity };
    });
    const result = await onSave({
      warehouseId,
      date: countDate,
      note: note.trim(),
      items: countItems,
      status,
    });
    if (result?.error) setError(result.error);
  };

  const inputClass = "w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-emerald-600 disabled:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-white";

  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="max-h-[92vh] w-full max-w-4xl overflow-y-auto rounded-2xl bg-white shadow-xl dark:bg-slate-900">
      <div className="flex items-center justify-between border-b border-slate-100 p-5 dark:border-slate-800"><div className="flex items-center gap-3"><span className="rounded-xl bg-emerald-50 p-2.5 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400"><ClipboardCheck size={21} /></span><div><h2 className="text-lg font-bold text-slate-800 dark:text-white">{readOnly ? `Stock Count ${count.displayId}` : count ? `Continue Stock Count ${count.displayId}` : "Create Stock Count"}</h2><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Submission records the count and variances; it does not change stock.</p></div></div><button onClick={onClose} aria-label="Close" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"><X size={20} /></button></div>
      <form className="space-y-5 p-5" onSubmit={(event) => submit(event, "COMPLETED")}>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3"><label className="text-sm font-medium text-slate-700 dark:text-slate-300">Warehouse *<select required disabled={Boolean(count) || readOnly} value={warehouseId} onChange={(event) => { setWarehouseId(event.target.value); setActual({}); }} className={`${inputClass} mt-1.5`}><option value="">Select warehouse</option>{warehouses.map((warehouse) => <option key={warehouse.id} value={warehouse.id}>{warehouse.name}</option>)}</select></label><label className="text-sm font-medium text-slate-700 dark:text-slate-300">Count Date *<input required type="date" disabled={readOnly} value={countDate} onChange={(event) => setCountDate(event.target.value)} className={`${inputClass} mt-1.5`} /></label><label className="text-sm font-medium text-slate-700 dark:text-slate-300">Counted Products<p className="mt-1.5 rounded-lg bg-slate-50 px-3 py-2.5 text-sm dark:bg-slate-800">{items.length}</p></label></div>
        <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800"><table className="w-full min-w-[650px] text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800 dark:text-slate-400"><tr><th className="px-4 py-3">Product</th><th className="px-4 py-3">System Qty</th><th className="px-4 py-3">Counted Qty *</th><th className="px-4 py-3">Variance</th></tr></thead><tbody className="divide-y divide-slate-100 dark:divide-slate-800">{items.map((item) => { const value = actual[item.productId] ?? item.countedQuantity ?? ""; const variance = value === "" ? null : Number(value) - item.systemQuantity; return <tr key={item.productId}><td className="px-4 py-3"><p className="font-medium text-slate-800 dark:text-white">{item.productName}</p><p className="text-xs text-slate-500 dark:text-slate-400">{item.sku}</p></td><td className="px-4 py-3 font-semibold">{item.systemQuantity}</td><td className="px-4 py-3"><input aria-label={`Counted quantity for ${item.productName}`} type="number" min="0" step="0.001" disabled={readOnly} value={value} onChange={(event) => setActual((current) => ({ ...current, [item.productId]: event.target.value }))} className={`${inputClass} max-w-[150px]`} /></td><td className={`px-4 py-3 font-semibold ${variance === null || variance === 0 ? "text-slate-500" : variance > 0 ? "text-emerald-700" : "text-red-700"}`}>{variance === null ? "—" : variance > 0 ? `+${variance}` : variance}</td></tr>; })}</tbody></table></div>
        <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">Notes<textarea rows={2} maxLength={500} disabled={readOnly} value={note} onChange={(event) => setNote(event.target.value)} className={`${inputClass} mt-1.5`} /></label>
        {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
        <div className="flex flex-wrap justify-end gap-3 border-t border-slate-100 pt-4 dark:border-slate-800">{readOnly ? <button type="button" onClick={onClose} className="rounded-lg border border-slate-200 px-4 py-2.5 text-sm dark:border-slate-700">Close</button> : <><button type="button" onClick={onClose} className="rounded-lg border border-slate-200 px-4 py-2.5 text-sm dark:border-slate-700">Cancel</button><button type="button" onClick={(event) => submit(event, "DRAFT")} className="rounded-lg border border-slate-200 px-4 py-2.5 text-sm dark:border-slate-700">Save Draft</button><button className="rounded-lg bg-emerald-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800">Submit Count</button></>}</div>
      </form>
    </div>
  </div>;
}
