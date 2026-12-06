import { useState } from "react";
import { Truck, X } from "lucide-react";

const emptyForm = { name: "", contactPerson: "", phone: "", email: "", address: "" };

export default function SupplierModal({ supplier, onClose, onSave }) {
  const [form, setForm] = useState(() => supplier ? {
    name: supplier.name || "",
    contactPerson: supplier.contactPerson || "",
    phone: supplier.phone || "",
    email: supplier.email || "",
    address: supplier.address || "",
  } : emptyForm);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const change = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
    setError("");
  };

  const submit = async (event) => {
    event.preventDefault();
    const name = form.name.trim();
    if (!name) return setError("Supplier name is required.");
    if (form.email.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) {
      return setError("Enter a valid email address.");
    }
    if (form.phone.trim() && !/^[0-9+().\-\s]{6,20}$/.test(form.phone.trim())) {
      return setError("Enter a valid phone number.");
    }

    setSaving(true);
    try {
      const result = await onSave({
        ...form,
        name,
        contactPerson: form.contactPerson.trim(),
        phone: form.phone.trim(),
        email: form.email.trim(),
        address: form.address.trim(),
      });
      if (result?.error) setError(result.error);
      else if (result?.success) onClose();
    } catch (saveError) {
      setError(saveError.message || "Unable to save supplier.");
    } finally {
      setSaving(false);
    }
  };

  const inputClass = "mt-1.5 w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-emerald-600 disabled:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-white";
  const labelClass = "block text-sm font-medium text-slate-700 dark:text-slate-300";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white shadow-xl dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-100 p-5 dark:border-slate-800">
          <div className="flex items-center gap-3"><span className="rounded-xl bg-emerald-50 p-2.5 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400"><Truck size={21} /></span><div><h2 className="text-lg font-bold text-slate-800 dark:text-white">{supplier ? "Edit Supplier" : "Create Supplier"}</h2><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Manage basic supplier contact details.</p></div></div>
          <button type="button" onClick={onClose} aria-label="Close supplier dialog" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"><X size={20} /></button>
        </div>
        <form onSubmit={submit} className="space-y-5 p-5">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <label className={labelClass}>Supplier Name *<input autoFocus required maxLength={255} name="name" value={form.name} onChange={change} disabled={saving} className={inputClass} /></label>
            <label className={labelClass}>Contact Person<input maxLength={100} name="contactPerson" value={form.contactPerson} onChange={change} disabled={saving} className={inputClass} /></label>
            <label className={labelClass}>Phone<input maxLength={20} name="phone" value={form.phone} onChange={change} disabled={saving} className={inputClass} /></label>
            <label className={labelClass}>Email<input type="email" maxLength={254} name="email" value={form.email} onChange={change} disabled={saving} className={inputClass} /></label>
            <label className={`${labelClass} sm:col-span-2`}>Address<textarea rows={3} maxLength={500} name="address" value={form.address} onChange={change} disabled={saving} className={inputClass} /></label>
          </div>
          {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
          <div className="flex justify-end gap-3 border-t border-slate-100 pt-4 dark:border-slate-800"><button type="button" onClick={onClose} disabled={saving} className="rounded-lg border border-slate-200 px-4 py-2.5 text-sm text-slate-600 dark:border-slate-700 dark:text-slate-300">Cancel</button><button disabled={saving} className="rounded-lg bg-emerald-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-60">{saving ? "Saving…" : supplier ? "Save Changes" : "Create Supplier"}</button></div>
        </form>
      </div>
    </div>
  );
}
