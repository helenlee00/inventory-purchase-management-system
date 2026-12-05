import { useMemo, useState } from "react";
import { CheckCircle2, Pencil, Power, Plus, Search, Tags, X, XCircle } from "lucide-react";
import { getMockCategories, getMockProducts, saveMockCategories, saveMockProducts } from "../services/mockCatalog";
import { useAuth } from "../context/AuthContext";
import { addMockAuditLog } from "../services/mockAuditLogs";

const emptyForm = { name: "", description: "" };

function ProductCategories() {
  const { currentUser } = useAuth();
  const [categories, setCategories] = useState(() => getMockCategories());
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [editingCategory, setEditingCategory] = useState(null);
  const [form, setForm] = useState(emptyForm);
  const [error, setError] = useState("");

  const filteredCategories = useMemo(() => categories.filter((category) => {
    const matchesSearch = `${category.name} ${category.description}`.toLowerCase().includes(search.trim().toLowerCase());
    return matchesSearch && (statusFilter === "ALL" || category.status === statusFilter);
  }), [categories, search, statusFilter]);

  const activeCount = categories.filter((category) => category.status === "ACTIVE").length;
  const inactiveCount = categories.length - activeCount;

  const closeModal = () => {
    setEditingCategory(null);
    setForm(emptyForm);
    setError("");
  };

  const openCreate = () => {
    setEditingCategory(false);
    setForm(emptyForm);
    setError("");
  };

  const openEdit = (category) => {
    setEditingCategory(category);
    setForm({ name: category.name, description: category.description || "" });
    setError("");
  };

  const saveCategory = (event) => {
    event.preventDefault();
    const name = form.name.trim();
    if (!name) {
      setError("Enter a category name.");
      return;
    }
    if (categories.some((category) => category.name.toLowerCase() === name.toLowerCase() && category.id !== editingCategory?.id)) {
      setError("A category with this name already exists.");
      return;
    }

    const updated = editingCategory
      ? categories.map((category) => category.id === editingCategory.id
        ? { ...category, name, description: form.description.trim() }
        : category)
      : [{
          id: `cat-${Date.now()}`,
          name,
          description: form.description.trim(),
          status: "ACTIVE",
        }, ...categories];

    if (editingCategory && editingCategory.name !== name) {
      const products = getMockProducts();
      saveMockProducts(products.map((product) => product.category === editingCategory.name
        ? { ...product, category: name }
        : product));
    }

    setCategories(updated);
    saveMockCategories(updated);
    addMockAuditLog({ action: editingCategory ? "UPDATE" : "CREATE", entityType: "PRODUCT_CATEGORY", entityId: editingCategory?.id || updated[0].id, performedBy: currentUser?.fullName || currentUser?.username || "Current User", beforeAfter: editingCategory ? { before: editingCategory, after: { ...editingCategory, name, description: form.description.trim() } } : updated[0] });
    closeModal();
  };

  const toggleStatus = (category) => {
    const nextStatus = category.status === "ACTIVE" ? "INACTIVE" : "ACTIVE";
    const action = nextStatus === "ACTIVE" ? "reactivate" : "deactivate";
    if (!window.confirm(`Are you sure you want to ${action} “${category.name}”?`)) return;
    const updated = categories.map((item) => item.id === category.id ? { ...item, status: nextStatus } : item);
    setCategories(updated);
    saveMockCategories(updated);
    addMockAuditLog({ action: nextStatus === "ACTIVE" ? "REACTIVATE" : "DEACTIVATE", entityType: "PRODUCT_CATEGORY", entityId: category.id, performedBy: currentUser?.fullName || currentUser?.username || "Current User", beforeAfter: { before: category.status, after: nextStatus } });
  };

  const cardClass = "rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900";

  return (
    <div className="mx-auto max-w-[1500px] space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-xs text-slate-400"><span>Product Management</span><span>/</span><span className="text-emerald-700 dark:text-emerald-400">Categories</span></div>
          <h1 className="mt-2 text-2xl font-bold text-slate-800 dark:text-white">Product Categories</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Organize products with reusable categories.</p>
        </div>
        <button onClick={openCreate} className="inline-flex items-center gap-2 rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-emerald-800"><Plus size={18} />Create Category</button>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard title="Total Categories" value={categories.length} icon={Tags} className={cardClass} />
        <StatCard title="Active Categories" value={activeCount} icon={CheckCircle2} className={cardClass} />
        <StatCard title="Inactive Categories" value={inactiveCount} icon={XCircle} className={cardClass} />
      </div>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-col gap-3 border-b border-slate-100 p-4 dark:border-slate-800 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative w-full sm:max-w-md">
            <Search size={17} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search category name or description..." className="w-full rounded-lg border border-slate-200 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white" />
          </div>
          <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white">
            <option value="ALL">All statuses</option><option value="ACTIVE">Active</option><option value="INACTIVE">Inactive</option>
          </select>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[650px] text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800 dark:text-slate-400"><tr><th className="px-5 py-4">Category</th><th className="px-5 py-4">Description</th><th className="px-5 py-4">Status</th><th className="px-5 py-4 text-right">Actions</th></tr></thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {filteredCategories.length === 0 ? <tr><td colSpan="4" className="px-5 py-12 text-center text-slate-400">No categories match your search.</td></tr> : filteredCategories.map((category) => (
                <tr key={category.id} className="hover:bg-emerald-50/40 dark:hover:bg-slate-800/50">
                  <td className="px-5 py-4 font-semibold text-slate-800 dark:text-white">{category.name}</td>
                  <td className="px-5 py-4 text-slate-500 dark:text-slate-300">{category.description || "—"}</td>
                  <td className="px-5 py-4"><span className={`rounded-full px-3 py-1 text-xs font-semibold ${category.status === "ACTIVE" ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"}`}>{category.status === "ACTIVE" ? "Active" : "Inactive"}</span></td>
                  <td className="px-5 py-4"><div className="flex justify-end gap-1">
                    <button onClick={() => openEdit(category)} title="Edit category" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-blue-600 dark:hover:bg-slate-700"><Pencil size={17} /></button>
                    <button onClick={() => toggleStatus(category)} title={category.status === "ACTIVE" ? "Deactivate category" : "Reactivate category"} className={`rounded-lg p-2 ${category.status === "ACTIVE" ? "text-slate-400 hover:bg-amber-50 hover:text-amber-700" : "text-slate-400 hover:bg-emerald-50 hover:text-emerald-700"}`}>
                      {category.status === "ACTIVE" ? <Power size={17} /> : <CheckCircle2 size={17} />}
                    </button>
                  </div></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {editingCategory !== null && <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/40 p-4" onMouseDown={(event) => { if (event.target === event.currentTarget) closeModal(); }}>
        <div className="w-full max-w-lg rounded-2xl bg-white shadow-2xl dark:bg-slate-900">
          <div className="flex items-center justify-between border-b border-slate-100 p-5 dark:border-slate-800"><div><h2 className="text-lg font-bold text-slate-800 dark:text-white">{editingCategory ? "Edit Category" : "Create Category"}</h2><p className="mt-1 text-sm text-slate-500">Category changes are saved to the local demo data.</p></div><button onClick={closeModal} aria-label="Close" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"><X size={19} /></button></div>
          <form onSubmit={saveCategory} className="space-y-4 p-5">
            <label className="block"><span className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">Category Name *</span><input autoFocus required maxLength={80} value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white" /></label>
            <label className="block"><span className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">Description</span><textarea rows={3} maxLength={300} value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white" /></label>
            {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
            <div className="flex justify-end gap-3 border-t border-slate-100 pt-4 dark:border-slate-800"><button type="button" onClick={closeModal} className="rounded-lg border border-slate-200 px-4 py-2.5 text-sm text-slate-600 dark:border-slate-700 dark:text-slate-300">Cancel</button><button className="rounded-lg bg-emerald-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800">{editingCategory ? "Save Changes" : "Create Category"}</button></div>
          </form>
        </div>
      </div>}
    </div>
  );
}

function StatCard({ title, value, icon: Icon, className }) {
  return <div className={className}><div className="flex items-center justify-between"><p className="text-sm text-slate-500 dark:text-slate-400">{title}</p><div className="rounded-lg bg-emerald-50 p-2 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400"><Icon size={19} /></div></div><p className="mt-3 text-2xl font-bold text-slate-800 dark:text-white">{value}</p></div>;
}

export default ProductCategories;
