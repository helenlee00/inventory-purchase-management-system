import { useState } from "react";
import { AlertTriangle, SlidersHorizontal, X } from "lucide-react";
import CountEvidence from "./CountEvidence";

const TODAY = new Date().toISOString().slice(0, 10);

export default function StockAdjustmentModal({ counts, onClose, onConfirm }) {
  const [countId, setCountId] = useState(counts[0]?.id || "");
  const [reason, setReason] = useState("");
  const [adjustmentDate, setAdjustmentDate] = useState(TODAY);
  const [error, setError] = useState("");
  const count = counts.find((item) => Number(item.id) === Number(countId));
  const varianceLines = count?.items.filter((item) => Number(item.variance) !== 0) || [];

  const submit = async (event) => {
    event.preventDefault();
    if (!countId) return setError("Select a submitted stock count.");
    if (!reason.trim()) return setError("An adjustment reason is required.");
    const result = await onConfirm({ countId: Number(countId), reason: reason.trim(), date: adjustmentDate });
    if (result?.error) setError(result.error);
  };

  const inputClass = "w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white";

  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="max-h-[92vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white shadow-xl dark:bg-slate-900">
      <div className="flex items-center justify-between border-b border-slate-100 p-5 dark:border-slate-800"><div className="flex items-center gap-3"><span className="rounded-xl bg-amber-50 p-2.5 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400"><SlidersHorizontal size={21} /></span><div><h2 className="text-lg font-bold text-slate-800 dark:text-white">Confirm Stock Adjustment</h2><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">This applies submitted count variances immediately.</p></div></div><button onClick={onClose} aria-label="Close" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"><X size={20} /></button></div>
      <form onSubmit={submit} className="space-y-5 p-5">
        <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">Submitted Stock Count *<select required value={countId} onChange={(event) => setCountId(event.target.value)} className={`${inputClass} mt-1.5`}><option value="">Select stock count</option>{counts.map((item) => <option key={item.id} value={item.id}>{item.displayId} · {item.date} · counted by {item.created_by_name} · {item.warehouseName}</option>)}</select></label>
        {count && <div className="rounded-xl border border-slate-200 dark:border-slate-800"><div className="border-b border-slate-100 px-4 py-3 text-sm font-semibold text-slate-700 dark:border-slate-800 dark:text-slate-200">Count variances · {count.displayId} · {count.warehouseName}</div><div className="max-h-52 divide-y divide-slate-100 overflow-y-auto dark:divide-slate-800">{varianceLines.map((item) => <div key={item.productId} className="flex items-center justify-between gap-4 px-4 py-3 text-sm"><span className="text-slate-700 dark:text-slate-200">{item.productName} <span className="text-xs text-slate-400">{item.sku}</span></span><span className="font-semibold">{item.systemQuantity} → {item.countedQuantity} <span className={item.variance > 0 ? "text-emerald-700" : "text-red-700"}>({item.variance > 0 ? "+" : ""}{item.variance})</span></span></div>)}{varianceLines.length === 0 && <p className="px-4 py-5 text-sm text-slate-500 dark:text-slate-400">This count has no variances to adjust.</p>}</div></div>}
        {count && <CountEvidence count={count} />}
        <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">Adjustment Date *<input required type="date" value={adjustmentDate} onChange={(event) => setAdjustmentDate(event.target.value)} className={`${inputClass} mt-1.5`} /></label>
        <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">Reason *<textarea required minLength={3} maxLength={500} rows={3} value={reason} onChange={(event) => { setReason(event.target.value); setError(""); }} placeholder="Explain why this adjustment is required" className={`${inputClass} mt-1.5`} /></label>
        <div className="flex gap-2 rounded-lg bg-amber-50 p-3 text-xs leading-5 text-amber-800"><AlertTriangle size={16} className="mt-0.5 shrink-0" /><p>The adjustment is available to users with the STOCK_ADJUST permission. If stock has changed since the count, a new count is required before applying it.</p></div>
        {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
        <div className="flex justify-end gap-3 border-t border-slate-100 pt-4 dark:border-slate-800"><button type="button" onClick={onClose} className="rounded-lg border border-slate-200 px-4 py-2.5 text-sm dark:border-slate-700">Cancel</button><button disabled={!varianceLines.length} className="rounded-lg bg-amber-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-amber-700 disabled:cursor-not-allowed disabled:opacity-40">Confirm Adjustment</button></div>
      </form>
    </div>
  </div>;
}