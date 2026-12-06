import { useState } from "react";
import { Package, X } from "lucide-react";

const emptyForm = { name: "", sku: "", category: "", baseUnit: "pcs", minimumStock: "0" };

export default function ProductModal({ mode, product, categories, onClose, onSave }) {
  const [form, setForm] = useState(() => product ? {
    name: product.name || "",
    sku: product.sku || "",
    category: product.category || "",
    baseUnit: product.baseUnit || "pcs",
    minimumStock: String(product.minimumStock ?? 0),
  } : emptyForm);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const readOnly = mode === "view";
  const title = { add: "Create Product", edit: "Edit Product", view: "Product Details" }[mode];
  const inputClass = "w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-700 outline-none focus:border-emerald-600 disabled:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-white";
  const labelClass = "mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300";

  const handleChange = (event) => {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }));
    setError("");
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      const result = await onSave({
        ...form,
        name: form.name.trim(),
        sku: form.sku.trim().toUpperCase(),
        baseUnit: form.baseUnit.trim(),
        minimumStock: Number(form.minimumStock),
      });
      if (result?.error) setError(result.error);
      else if (result?.success) onClose();
    } catch (saveError) {
      setError(saveError.message || "Unable to save product.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-slate-950/40 p-4 backdrop-blur-[2px]" onMouseDown={(event) => { if (event.target === event.currentTarget && !saving) onClose(); }}>
      <div className="my-auto w-full max-w-2xl rounded-2xl bg-white shadow-2xl dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-5 dark:border-slate-800">
          <div className="flex items-center gap-3"><div className="rounded-xl bg-emerald-50 p-2.5 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400"><Package size={21} /></div><div><h2 className="text-lg font-bold text-slate-800 dark:text-white">{title}</h2><p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">Product master data is stored by the backend.</p></div></div>
          <button type="button" onClick={onClose} disabled={saving} aria-label="Close" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 disabled:opacity-50 dark:hover:bg-slate-800"><X size={20} /></button>
        </div>
        <form onSubmit={handleSubmit}>
          <div className="grid grid-cols-1 gap-5 p-6 sm:grid-cols-2">
            <label className={labelClass}>Product Name *<input name="name" value={form.name} onChange={handleChange} className={inputClass} maxLength={255} required disabled={readOnly || saving} /></label>
            <label className={labelClass}>SKU *<input name="sku" value={form.sku} onChange={handleChange} className={inputClass} maxLength={50} placeholder="e.g. ELC-001" required disabled={readOnly || saving} /></label>
            <label className={labelClass}>Category *<select name="category" value={form.category} onChange={handleChange} className={inputClass} required disabled={readOnly || saving}><option value="">Select category</option>{categories.map((category) => <option key={category.id} value={category.name}>{category.name}</option>)}</select></label>
            <label className={labelClass}>Base Unit *<input name="baseUnit" value={form.baseUnit} onChange={handleChange} className={inputClass} maxLength={20} required disabled={readOnly || saving} placeholder="pcs, box, kg…" /></label>
            <label className={labelClass}>Minimum Stock *<input type="number" name="minimumStock" min="0" step="0.001" value={form.minimumStock} onChange={handleChange} className={inputClass} required disabled={readOnly || saving} /><span className="mt-1 block text-xs font-normal text-slate-400">Low stock means quantity is below this value.</span></label>
            {readOnly && <label className={labelClass}>Product Status<input value={product?.status || "—"} readOnly className={inputClass} /></label>}
          </div>
          {error && <p role="alert" className="mx-6 mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
          <div className="flex justify-end gap-3 border-t border-slate-100 px-6 py-4 dark:border-slate-800"><button type="button" onClick={onClose} disabled={saving} className="rounded-lg border border-slate-200 px-4 py-2.5 text-sm font-medium text-slate-600 disabled:opacity-50 dark:border-slate-700 dark:text-slate-300">{readOnly ? "Close" : "Cancel"}</button>{!readOnly && <button type="submit" disabled={saving} className="rounded-lg bg-emerald-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-60">{saving ? "Saving…" : mode === "add" ? "Create Product" : "Save Changes"}</button>}</div>
        </form>
      </div>
    </div>
  );
}
