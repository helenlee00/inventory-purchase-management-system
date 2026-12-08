import { useEffect, useRef, useState } from "react";
import { Camera, Plus, Trash2, X } from "lucide-react";
import EvidencePhotos from "./EvidencePhotos";
import PhotoPicker from "./PhotoPicker";
import { checkPhotoFiles, MAX_PHOTOS, PHOTO_REQUIRED_TYPES } from "./photoLimits";
import { uploadIssueAttachment } from "../../services/operationsApi";
import ProductSearchSelect from "./ProductSearchSelect";

export default function StockIssueModal({ products, warehouses, inventory, onClose, onSave }) {
  const [form, setForm] = useState(() => ({
    date: new Date().toISOString().slice(0, 10),
    warehouseId: "",
    type: "SALE",
    reason: "",
    note: "",
    items: [{ productId: "", quantity: "" }],
  }));
  const [error, setError] = useState("");
  // Photos are kept here and uploaded once the draft exists. If saving fails half way,
  // the draft that was created is kept so a retry continues it instead of adding another.
  const [queued, setQueued] = useState([]);
  const [uploadedPhotoCount, setUploadedPhotoCount] = useState(0);
  const [created, setCreated] = useState(null);
  const queuedRef = useRef(queued);
  useEffect(() => { queuedRef.current = queued; }, [queued]);
  useEffect(() => () => queuedRef.current.forEach((item) => URL.revokeObjectURL(item.url)), []);
  const photoRequired = PHOTO_REQUIRED_TYPES.includes(form.type);

  const addPhotos = (files, caption) => {
    const problem = checkPhotoFiles(files, queued.length + uploadedPhotoCount + (created?.attachments?.length || 0));
    if (problem) return setError(problem);
    setError("");
    setQueued((current) => [...current, ...files.map((file, index) => ({ key: `${Date.now()}-${index}-${file.name}`, file, caption, url: URL.createObjectURL(file) }))]);
  };

  const removeQueued = (item) => {
    URL.revokeObjectURL(item.url);
    setQueued((current) => current.filter((other) => other.key !== item.key));
  };

  // Called by the page once the draft exists.
  const uploadQueued = async (issueId) => {
    for (const item of queued) {
      await uploadIssueAttachment(issueId, item.file, item.caption);
      setUploadedPhotoCount((count) => count + 1);
      removeQueued(item);
    }
  };

  const available = (productId) => inventory
    // The current inventory API returns balances for the default warehouse and
    // does not include warehouse_id, so match by product only.
    .filter((balance) => Number(balance.productId) === Number(productId))
    .reduce((sum, balance) => sum + Number(balance.quantity), 0);

  const updateItem = (index, field, value) => setForm((current) => ({
    ...current,
    items: current.items.map((item, itemIndex) => itemIndex === index ? { ...item, [field]: value } : item),
  }));

  const submit = async (event) => {
    event.preventDefault();
    if (!form.warehouseId || !form.date) return setError("Select a warehouse and issue date.");
    if (form.type !== "SALE" && !form.reason.trim()) return setError("A reason is required for non-sale issues.");
    if (photoRequired && queued.length + uploadedPhotoCount + (created?.attachments?.length || 0) === 0) return setError("Attach at least one evidence photo before submitting this issue for approval.");

    const items = form.items.map((item) => {
      const productId = Number(item.productId);
      const product = products.find((candidate) => Number(candidate.id) === productId);
      return { productId, sku: product?.sku, productName: product?.name, quantity: Number(item.quantity) };
    });
    if (items.some((item) => !item.productName || !Number.isFinite(item.quantity) || item.quantity <= 0 || Number(item.quantity.toFixed(3)) !== item.quantity)) {
      return setError("Select a product and enter a quantity greater than zero with at most 3 decimal places for every line.");
    }
    if (new Set(items.map((item) => item.productId)).size !== items.length) {
      return setError("Each product can appear only once. Combine duplicate product lines.");
    }

    const result = await onSave({
      date: form.date,
      warehouseId: form.warehouseId,
      type: form.type,
      reason: form.reason.trim(),
      note: form.note.trim(),
      items,
      existing: created,
      uploadPhotos: uploadQueued,
    });
    if (result?.issue) setCreated(result.issue);
    if (result?.error) setError(result.error);
  };

  const inputClass = "w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <div className="max-h-[92vh] w-full max-w-3xl overflow-y-auto rounded-2xl bg-white shadow-xl dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-100 p-5 dark:border-slate-800"><div><h2 className="text-lg font-bold text-slate-800 dark:text-white">{created ? `Stock Issue ${created.code}` : "Create Stock Issue"}</h2><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{form.type === "SALE" ? "Confirming reduces inventory immediately." : "Submit for Manager approval. Inventory changes only after approval."}</p></div><button onClick={onClose} aria-label="Close" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"><X size={20} /></button></div>
        <form onSubmit={submit} className="space-y-5 p-5">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <label className="text-sm font-medium text-slate-700 dark:text-slate-300">Warehouse *<select required value={form.warehouseId} onChange={(event) => setForm({ ...form, warehouseId: event.target.value })} className={`${inputClass} mt-1.5`}><option value="">Select warehouse</option>{warehouses.map((warehouse) => <option key={warehouse.id} value={warehouse.id}>{warehouse.name}</option>)}</select></label>
            <label className="text-sm font-medium text-slate-700 dark:text-slate-300">Issue Date *<input required type="date" value={form.date} onChange={(event) => setForm({ ...form, date: event.target.value })} className={`${inputClass} mt-1.5`} /></label>
            <label className="text-sm font-medium text-slate-700 dark:text-slate-300">Issue Type *<select value={form.type} onChange={(event) => setForm({ ...form, type: event.target.value })} className={`${inputClass} mt-1.5`}><option value="SALE">Sale</option><option value="DAMAGED_EXPIRED">Damaged / Expired</option><option value="INTERNAL_USE">Internal Use</option><option value="OTHER">Other</option></select></label>
          </div>
          {form.type !== "SALE" && <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">Reason *<input required maxLength={300} value={form.reason} onChange={(event) => setForm({ ...form, reason: event.target.value })} className={`${inputClass} mt-1.5`} /></label>}
          {form.type === "SALE" && <p className="rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-500 dark:bg-slate-800 dark:text-slate-400">Sales issues record quantities only. Customer details are not collected.</p>}
          <div className="space-y-3"><div className="flex items-center justify-between"><h3 className="font-semibold text-slate-800 dark:text-white">Products</h3><button type="button" onClick={() => setForm({ ...form, items: [...form.items, { productId: "", quantity: "" }] })} className="inline-flex items-center gap-1 rounded-lg px-3 py-2 text-sm font-medium text-emerald-700 hover:bg-emerald-50"><Plus size={16} />Add line</button></div>
            {form.items.map((item, index) => <div key={index} className="grid grid-cols-1 items-end gap-3 rounded-lg border border-slate-100 p-3 dark:border-slate-800 sm:grid-cols-[1fr_150px_140px_40px]">
              <label className="text-xs font-medium text-slate-500 dark:text-slate-400">Product *<ProductSearchSelect products={products} value={item.productId} onChange={(value) => updateItem(index, "productId", value)} inputClass={inputClass} /></label>
              <div className="text-xs text-slate-500 dark:text-slate-400">Available<p className="mt-1.5 rounded-lg bg-slate-50 px-3 py-2.5 text-sm font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-200">{form.warehouseId && item.productId ? available(item.productId) : "—"}</p></div>
              <label className="text-xs font-medium text-slate-500 dark:text-slate-400">Quantity *<input required type="number" min="0.001" step="0.001" value={item.quantity} onChange={(event) => updateItem(index, "quantity", event.target.value)} className={`${inputClass} mt-1.5`} /></label>
              <button type="button" disabled={form.items.length === 1} onClick={() => setForm({ ...form, items: form.items.filter((_, itemIndex) => itemIndex !== index) })} aria-label="Remove line" className="rounded-lg p-2.5 text-slate-400 hover:bg-red-50 hover:text-red-600 disabled:opacity-30"><Trash2 size={17} /></button>
            </div>)}
          </div>
          <section className="space-y-3 rounded-xl border border-slate-200 p-4 dark:border-slate-800">
            <div className="flex flex-wrap items-start justify-between gap-3"><div><h3 className="flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-white"><Camera size={16} />Evidence Photos{photoRequired ? " *" : ""} ({queued.length + uploadedPhotoCount + (created?.attachments?.length || 0)})</h3><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{photoRequired ? "At least one photo is required for Manager approval." : "Optional."} PNG, JPEG or WebP, up to 5 MB each, at most {MAX_PHOTOS}.</p></div>
              <PhotoPicker full={queued.length >= MAX_PHOTOS} onPick={addPhotos} /></div>
            <EvidencePhotos queued={queued} onRemoveQueued={removeQueued} emptyText="No photos yet." />
          </section>
          <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">Notes<textarea rows={2} maxLength={500} value={form.note} onChange={(event) => setForm({ ...form, note: event.target.value })} className={`${inputClass} mt-1.5`} /></label>
          {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
          <div className="flex justify-end gap-3 border-t border-slate-100 pt-4 dark:border-slate-800"><button type="button" onClick={onClose} className="rounded-lg border border-slate-200 px-4 py-2.5 text-sm text-slate-600 dark:border-slate-700 dark:text-slate-300">Cancel</button><button className="rounded-lg bg-emerald-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800">{form.type === "SALE" ? "Confirm Issue" : "Submit for Approval"}</button></div>
        </form>
      </div>
    </div>
  );
}
