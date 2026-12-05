
import { useState } from "react";
import { X, Package } from "lucide-react";

const emptyForm = {
  name: "",
  sku: "",
  category: "",
  supplier: "",
  costPrice: "",
  sellingPrice: "",
  minimumStock: "10",
  status: "Active",
  description: "",
};

function ProductModal({ mode, product, categories, suppliers, onClose, onSave }) {
  const [form, setForm] = useState(() => product ? {
    ...emptyForm,
    ...product,
    costPrice: String(product.costPrice ?? ""),
    sellingPrice: String(product.sellingPrice ?? ""),
    minimumStock: String(product.minimumStock ?? 10),
  } : emptyForm);
  const [error, setError] = useState("");

  const readOnly = mode === "view";

  const handleChange = (event) => {
    const { name, value } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));
    setError("");
  };

  const handleSubmit = (event) => {
    event.preventDefault();

    const result = onSave({
      ...form,
      name: form.name.trim(),
      sku: form.sku.trim().toUpperCase(),
      minimumStock: Number(form.minimumStock),
      costPrice: Number(form.costPrice),
      sellingPrice: Number(form.sellingPrice),
    });
    if (result?.error) setError(result.error);
  };

  const title = {
    add: "Create Product",
    edit: "Edit Product",
    view: "Product Details",
  }[mode];

  const inputClass = `w-full rounded-lg border border-slate-200 bg-white
    px-3 py-2.5 text-sm text-slate-700 outline-none transition
    focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100
    disabled:bg-slate-50 disabled:text-slate-500
    dark:border-slate-700 dark:bg-slate-800 dark:text-white
    dark:focus:border-emerald-500 dark:disabled:bg-slate-800`;

  const labelClass = "mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300";

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center
        overflow-y-auto bg-slate-950/40 p-4 backdrop-blur-[2px]"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="my-auto w-full max-w-2xl rounded-2xl bg-white shadow-2xl
        dark:bg-slate-900">

        <div className="flex items-center justify-between border-b
          border-slate-100 px-6 py-5 dark:border-slate-800">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-emerald-50 p-2.5 text-emerald-700
              dark:bg-emerald-900/30 dark:text-emerald-400">
              <Package size={21} />
            </div>
            <div>
              <h2 className="text-lg font-bold text-slate-800 dark:text-white">
                {title}
              </h2>
              <p className="mt-0.5 text-xs text-slate-500">
                Enter the product information below.
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="rounded-lg p-2 text-slate-400 hover:bg-slate-100
              dark:hover:bg-slate-800"
            aria-label="Close"
          >
            <X size={20} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="grid grid-cols-1 gap-5 p-6 sm:grid-cols-2">

            <div>
              <label className={labelClass}>Product Name *</label>
              <input
                name="name"
                value={form.name}
                onChange={handleChange}
                className={inputClass}
                placeholder="Enter product name"
                required
                disabled={readOnly}
              />
            </div>

            <div>
              <label className={labelClass}>SKU *</label>
              <input
                name="sku"
                value={form.sku}
                onChange={handleChange}
                className={inputClass}
                placeholder="e.g. ELC-001"
                required
                disabled={readOnly}
              />
            </div>

            <div>
              <label className={labelClass}>Category *</label>
              <select
                name="category"
                value={form.category}
                onChange={handleChange}
                className={inputClass}
                required
                disabled={readOnly}
              >
                <option value="">Select category</option>
                {categories.map((category) => (
                  <option key={category} value={category}>{category}</option>
                ))}
              </select>
            </div>

            <div>
              <label className={labelClass}>Supplier *</label>
              <select
                name="supplier"
                value={form.supplier}
                onChange={handleChange}
                className={inputClass}
                required
                disabled={readOnly}
              >
                <option value="">Select supplier</option>
                {suppliers.map((supplier) => (
                  <option key={supplier} value={supplier}>{supplier}</option>
                ))}
              </select>
            </div>

            <div>
              <label className={labelClass}>Cost Price *</label>
              <input
                type="number"
                name="costPrice"
                min="0"
                step="0.01"
                value={form.costPrice}
                onChange={handleChange}
                className={inputClass}
                placeholder="0.00"
                required
                disabled={readOnly}
              />
            </div>

            <div>
              <label className={labelClass}>Selling Price *</label>
              <input
                type="number"
                name="sellingPrice"
                min="0"
                step="0.01"
                value={form.sellingPrice}
                onChange={handleChange}
                className={inputClass}
                placeholder="0.00"
                required
                disabled={readOnly}
              />
            </div>

            <div>
              <label className={labelClass}>Minimum Stock *</label>
              <input
                type="number"
                name="minimumStock"
                min="0"
                step="1"
                value={form.minimumStock}
                onChange={handleChange}
                className={inputClass}
                required
                disabled={readOnly}
              />
              <p className="mt-1 text-xs text-slate-400">Low stock means the current quantity is below this value.</p>
            </div>

            <div>
              <label className={labelClass}>Product Status</label>
              <select
                name="status"
                value={form.status}
                onChange={handleChange}
                className={inputClass}
                disabled={readOnly}
              >
                <option value="Active">Active</option>
                <option value="Inactive">Inactive</option>
              </select>
            </div>

            <div className="sm:col-span-2">
              <label className={labelClass}>Description</label>
              <textarea
                name="description"
                value={form.description}
                onChange={handleChange}
                className={inputClass}
                rows={3}
                placeholder="Enter product description..."
                disabled={readOnly}
              />
            </div>
          </div>

          {error && <p role="alert" className="mx-6 mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}

          <div className="flex justify-end gap-3 border-t border-slate-100
            px-6 py-4 dark:border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-200 px-4 py-2.5
                text-sm font-medium text-slate-600 hover:bg-slate-50
                dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {readOnly ? "Close" : "Cancel"}
            </button>

            {!readOnly && (
              <button
                type="submit"
                className="rounded-lg bg-emerald-700 px-5 py-2.5
                  text-sm font-semibold text-white transition
                  hover:bg-emerald-800"
              >
                {mode === "add" ? "Create Product" : "Save Changes"}
              </button>
            )}
          </div>
        </form>
      </div>
    </div>
  );
}

export default ProductModal;
