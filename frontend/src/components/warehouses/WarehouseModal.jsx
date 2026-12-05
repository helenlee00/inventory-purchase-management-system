
import { useState } from "react";
import { X, Warehouse } from "lucide-react";

const initialForm = {
  code: "",
  name: "",
  address: "",
  manager: "",
  phone: "",
  description: "",
  status: "ACTIVE",
};

function WarehouseModal({ warehouse, viewMode, onClose, onSave }) {
  const [form, setForm] = useState(() => warehouse
    ? {
        ...initialForm,
        code: warehouse.code || "",
        name: warehouse.name || "",
        address: warehouse.address || "",
        manager: warehouse.manager || "",
        phone: warehouse.phone || "",
        description: warehouse.description || "",
        status: warehouse.status || "ACTIVE",
      }
    : initialForm);
  const [errors, setErrors] = useState({});

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
    setErrors((prev) => ({ ...prev, [name]: "" }));
  };

  const handleSubmit = (e) => {
    e.preventDefault();

    const newErrors = {};

    if (!form.code.trim()) newErrors.code = "Warehouse code is required.";
    if (!form.name.trim()) newErrors.name = "Warehouse name is required.";

    if (form.phone && !/^[0-9+\-\s()]{8,20}$/.test(form.phone)) {
      newErrors.phone = "Please enter a valid phone number.";
    }

    setErrors(newErrors);

    if (Object.keys(newErrors).length > 0 || viewMode) return;

    const result = onSave({
      ...form,
      code: form.code.trim().toUpperCase(),
      name: form.name.trim(),
      address: form.address.trim(),
      manager: form.manager.trim(),
      phone: form.phone.trim(),
      description: form.description.trim(),
    });
    if (result?.error) setErrors({ form: result.error });
  };

  const inputClass =
    "mt-2 w-full rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm outline-none focus:border-emerald-500 disabled:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-white";

  const title = viewMode
    ? "Warehouse Details"
    : warehouse
      ? "Edit Warehouse"
      : "Create Warehouse";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white shadow-xl dark:bg-slate-900">
        <div className="flex items-center justify-between border-b p-6 dark:border-slate-800">
          <div className="flex items-center gap-3">
            <Warehouse className="text-emerald-700" size={24} />
            <h2 className="text-lg font-bold text-slate-800 dark:text-white">
              {title}
            </h2>
          </div>
          <button type="button" onClick={onClose} aria-label="Close warehouse dialog">
            <X size={21} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5 p-6">
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
            <div>
              <label className="text-sm font-medium">Warehouse Code *</label>
              <input
                name="code"
                value={form.code}
                onChange={handleChange}
                disabled={viewMode || Boolean(warehouse)}
                required
                maxLength={30}
                placeholder="WH-HCM-01"
                className={inputClass}
              />
              {errors.code && (
                <p className="mt-1 text-xs text-red-500">{errors.code}</p>
              )}
            </div>

            <div>
              <label className="text-sm font-medium">Warehouse Name *</label>
              <input
                name="name"
                value={form.name}
                onChange={handleChange}
                disabled={viewMode}
                required
                maxLength={120}
                placeholder="Warehouse name"
                className={inputClass}
              />
              {errors.name && (
                <p className="mt-1 text-xs text-red-500">{errors.name}</p>
              )}
            </div>

            <div className="sm:col-span-2">
              <label className="text-sm font-medium">Address</label>
              <input
                name="address"
                value={form.address}
                onChange={handleChange}
                disabled={viewMode}
                maxLength={250}
                className={inputClass}
              />
            </div>

            <div>
              <label className="text-sm font-medium">Warehouse Manager</label>
              <input
                name="manager"
                value={form.manager}
                onChange={handleChange}
                disabled={viewMode}
                maxLength={120}
                className={inputClass}
              />
            </div>

            <div>
              <label className="text-sm font-medium">Phone Number</label>
              <input
                name="phone"
                value={form.phone}
                onChange={handleChange}
                disabled={viewMode}
                maxLength={20}
                className={inputClass}
              />
              {errors.phone && (
                <p className="mt-1 text-xs text-red-500">{errors.phone}</p>
              )}
            </div>

            <div className="sm:col-span-2">
              <label className="text-sm font-medium">Description</label>
              <textarea
                name="description"
                value={form.description}
                onChange={handleChange}
                disabled={viewMode}
                maxLength={500}
                rows={3}
                className={inputClass}
              />
            </div>

          </div>

          {errors.form && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{errors.form}</p>}

          <div className="flex justify-end gap-3 border-t pt-5 dark:border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border px-5 py-2.5 text-sm"
            >
              {viewMode ? "Close" : "Cancel"}
            </button>

            {!viewMode && (
              <button
                type="submit"
                className="rounded-lg bg-emerald-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800"
              >
                {warehouse ? "Save Changes" : "Create Warehouse"}
              </button>
            )}
          </div>
        </form>
      </div>
    </div>
  );
}

export default WarehouseModal;
