import { useEffect, useRef, useState } from "react";
import { Camera, ClipboardCheck, Loader2, X } from "lucide-react";
import EvidencePhotos from "./EvidencePhotos";
import { MAX_PHOTO_BYTES, MAX_PHOTOS, PHOTO_TYPES } from "./photoLimits";
import { getApiErrorMessage } from "../../services/api";
import { deleteCountAttachment, uploadCountAttachment } from "../../services/operationsApi";

const TODAY = new Date().toISOString().slice(0, 10);

export default function StockCountModal({ count, warehouses, products, inventory, onClose, onSave, onPhotosChanged }) {
  const [warehouseId, setWarehouseId] = useState(count?.warehouseId || (warehouses[0] ? String(warehouses[0].id) : ""));
  const [countDate, setCountDate] = useState(count?.date || TODAY);
  const [note, setNote] = useState(count?.note || "");
  const [actual, setActual] = useState(() => Object.fromEntries((count?.items || []).map((item) => [item.productId, String(item.countedQuantity ?? "")])));
  const [error, setError] = useState("");
  const readOnly = Boolean(count && count.status !== "DRAFT");
  // Evidence photos: required when a product differs. A saved draft uploads at once;
  // a new count keeps the files in a queue and uploads them when it is saved.
  const [created, setCreated] = useState(null); // count created by a save that then failed
  const savedId = count?.id ?? created?.id ?? null;
  const [photos, setPhotos] = useState(count?.attachments || []);
  const [queued, setQueued] = useState([]);
  const [photoCaption, setPhotoCaption] = useState("");
  const [uploading, setUploading] = useState(false);
  const queuedRef = useRef(queued);
  useEffect(() => { queuedRef.current = queued; }, [queued]);
  useEffect(() => () => queuedRef.current.forEach((item) => URL.revokeObjectURL(item.url)), []);

  const addPhotos = async (event) => {
    const files = Array.from(event.target.files || []);
    event.target.value = "";
    if (!files.length) return;
    const wrongType = files.find((file) => file.type && !PHOTO_TYPES.includes(file.type)); // unknown type: the server checks the bytes
    const tooBig = files.find((file) => file.size > MAX_PHOTO_BYTES);
    if (wrongType) return setError(`${wrongType.name}: only PNG, JPEG or WebP photos.`);
    if (tooBig) return setError(`${tooBig.name} is larger than 5 MB.`);
    if (photos.length + queued.length + files.length > MAX_PHOTOS) return setError(`A count can have at most ${MAX_PHOTOS} photos.`);
    setError("");
    const caption = photoCaption.trim() || null;
    setPhotoCaption("");
    if (!savedId) {
      setQueued((current) => [...current, ...files.map((file, index) => ({ key: `${Date.now()}-${index}-${file.name}`, file, caption, url: URL.createObjectURL(file) }))]);
      return;
    }
    setUploading(true);
    try {
      for (const file of files) {
        const photo = await uploadCountAttachment(savedId, file, caption);
        setPhotos((current) => [...current, photo]);
      }
    } catch (uploadError) {
      setError(getApiErrorMessage(uploadError, "Unable to upload the photo."));
    } finally {
      setUploading(false);
      onPhotosChanged?.();
    }
  };

  const removePhoto = async (photo) => {
    if (!window.confirm(`Remove photo ${photo.file_name}?`)) return;
    try {
      await deleteCountAttachment(savedId, photo.id);
      setPhotos((current) => current.filter((item) => item.id !== photo.id));
      onPhotosChanged?.();
    } catch (removeError) {
      setError(getApiErrorMessage(removeError, "Unable to remove the photo."));
    }
  };

  const removeQueued = (item) => {
    URL.revokeObjectURL(item.url);
    setQueued((current) => current.filter((other) => other.key !== item.key));
  };

  // Called by the page once the count exists, before it is submitted.
  const uploadQueued = async (countId) => {
    for (const item of queued) {
      const photo = await uploadCountAttachment(countId, item.file, item.caption);
      removeQueued(item);
      setPhotos((current) => [...current, photo]);
    }
  };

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
    if (status === "COMPLETED" && countItems.some((item) => item.variance) && !photos.length && !queued.length) {
      return setError("Some products differ from the system: attach at least one photo as evidence before submitting.");
    }
    const result = await onSave({
      warehouseId,
      date: countDate,
      note: note.trim(),
      items: countItems,
      status,
      existing: created,
      uploadPhotos: uploadQueued,
    });
    if (result?.count && !count) setCreated(result.count);
    if (result?.error) setError(result.error);
  };

  const inputClass = "w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-emerald-600 disabled:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-white";

  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="max-h-[92vh] w-full max-w-4xl overflow-y-auto rounded-2xl bg-white shadow-xl dark:bg-slate-900">
      <div className="flex items-center justify-between border-b border-slate-100 p-5 dark:border-slate-800"><div className="flex items-center gap-3"><span className="rounded-xl bg-emerald-50 p-2.5 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400"><ClipboardCheck size={21} /></span><div><h2 className="text-lg font-bold text-slate-800 dark:text-white">{readOnly ? `Stock Count ${count.displayId}` : count ? `Continue Stock Count ${count.displayId}` : "Create Stock Count"}</h2><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Submission records the count and variances; it does not change stock.</p></div></div><button onClick={onClose} aria-label="Close" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"><X size={20} /></button></div>
      <form className="space-y-5 p-5" onSubmit={(event) => submit(event, "COMPLETED")}>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3"><label className="text-sm font-medium text-slate-700 dark:text-slate-300">Warehouse *<select required disabled={Boolean(count) || readOnly} value={warehouseId} onChange={(event) => { setWarehouseId(event.target.value); setActual({}); }} className={`${inputClass} mt-1.5`}><option value="">Select warehouse</option>{warehouses.map((warehouse) => <option key={warehouse.id} value={warehouse.id}>{warehouse.name}</option>)}</select></label><label className="text-sm font-medium text-slate-700 dark:text-slate-300">Count Date *<input required type="date" disabled={readOnly} value={countDate} onChange={(event) => setCountDate(event.target.value)} className={`${inputClass} mt-1.5`} /></label><label className="text-sm font-medium text-slate-700 dark:text-slate-300">Counted Products<p className="mt-1.5 rounded-lg bg-slate-50 px-3 py-2.5 text-sm dark:bg-slate-800">{items.length}</p></label></div>
        <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800"><table className="w-full min-w-[650px] text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800 dark:text-slate-400"><tr><th className="px-4 py-3">Product</th><th className="px-4 py-3">System Qty</th><th className="px-4 py-3">Counted Qty *</th><th className="px-4 py-3">Variance</th></tr></thead><tbody className="divide-y divide-slate-100 dark:divide-slate-800">{items.map((item) => { const value = actual[item.productId] ?? item.countedQuantity ?? ""; const variance = value === "" ? null : Number(value) - item.systemQuantity; return <tr key={item.productId}><td className="px-4 py-3"><p className="font-medium text-slate-800 dark:text-white">{item.productName}</p><p className="text-xs text-slate-500 dark:text-slate-400">{item.sku}</p></td><td className="px-4 py-3 font-semibold">{item.systemQuantity}</td><td className="px-4 py-3"><input aria-label={`Counted quantity for ${item.productName}`} type="number" min="0" step="0.001" disabled={readOnly} value={value} onChange={(event) => setActual((current) => ({ ...current, [item.productId]: event.target.value }))} className={`${inputClass} max-w-[150px]`} /></td><td className={`px-4 py-3 font-semibold ${variance === null || variance === 0 ? "text-slate-500" : variance > 0 ? "text-emerald-700" : "text-red-700"}`}>{variance === null ? "—" : variance > 0 ? `+${variance}` : variance}</td></tr>; })}</tbody></table></div>
        <section className="space-y-3 rounded-xl border border-slate-200 p-4 dark:border-slate-800">
          <div className="flex flex-wrap items-start justify-between gap-3"><div><h3 className="flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-white"><Camera size={16} />Evidence Photos ({photos.length + queued.length})</h3><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{readOnly ? "Photos taken during the count. They cannot be changed after submission." : `Required when any product differs from the system. PNG, JPEG or WebP, up to 5 MB each, at most ${MAX_PHOTOS}.`}</p></div>
            {!readOnly && <div className="flex flex-wrap items-center gap-2"><input value={photoCaption} maxLength={200} onChange={(event) => setPhotoCaption(event.target.value)} placeholder="Caption (optional), e.g. Shelf A3" aria-label="Photo caption" className={`${inputClass} w-56`} /><label className={`inline-flex cursor-pointer items-center gap-2 rounded-lg border border-emerald-700 px-3 py-2.5 text-sm font-semibold text-emerald-700 hover:bg-emerald-50 dark:hover:bg-emerald-900/20 ${uploading || photos.length + queued.length >= MAX_PHOTOS ? "pointer-events-none opacity-40" : ""}`}>{uploading ? <Loader2 size={16} className="animate-spin" /> : <Camera size={16} />}{uploading ? "Uploading…" : "Add Photos"}<input type="file" accept={PHOTO_TYPES.join(",")} multiple disabled={uploading} onChange={addPhotos} className="sr-only" /></label></div>}
          </div>
          <EvidencePhotos countId={savedId} photos={photos} queued={queued} onRemove={readOnly ? undefined : removePhoto} onRemoveQueued={readOnly ? undefined : removeQueued} emptyText={readOnly ? "No photos attached." : "No photos yet."} />
        </section>
        <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">Notes<textarea rows={2} maxLength={500} disabled={readOnly} value={note} onChange={(event) => setNote(event.target.value)} className={`${inputClass} mt-1.5`} /></label>
        {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
        <div className="flex flex-wrap justify-end gap-3 border-t border-slate-100 pt-4 dark:border-slate-800">{readOnly ? <button type="button" onClick={onClose} className="rounded-lg border border-slate-200 px-4 py-2.5 text-sm dark:border-slate-700">Close</button> : <><button type="button" onClick={onClose} className="rounded-lg border border-slate-200 px-4 py-2.5 text-sm dark:border-slate-700">Cancel</button><button type="button" onClick={(event) => submit(event, "DRAFT")} className="rounded-lg border border-slate-200 px-4 py-2.5 text-sm dark:border-slate-700">Save Draft</button><button className="rounded-lg bg-emerald-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800">Submit Count</button></>}</div>
      </form>
    </div>
  </div>;
}