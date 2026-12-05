import { useMemo, useState } from "react";
import { CheckCircle2, Plus, Search, Truck, XCircle } from "lucide-react";
import SupplierModal from "../components/suppliers/SupplierModal";
import SupplierTable from "../components/suppliers/SupplierTable";
import { getMockProducts, saveMockProducts } from "../services/mockCatalog";
import { getMockSuppliers, saveMockSuppliers } from "../services/mockSuppliers";
import { useAuth } from "../context/AuthContext";
import { addMockAuditLog } from "../services/mockAuditLogs";

function Suppliers() {
  const { currentUser } = useAuth();
  const [suppliers, setSuppliers] = useState(() => getMockSuppliers());
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [editingSupplier, setEditingSupplier] = useState(null);

  const filteredSuppliers = useMemo(() => suppliers.filter((supplier) => {
    const searchable = [supplier.name, supplier.contactPerson, supplier.phone, supplier.email, supplier.address].join(" ").toLowerCase();
    return searchable.includes(search.trim().toLowerCase()) &&
      (statusFilter === "ALL" || supplier.status === statusFilter);
  }), [suppliers, search, statusFilter]);

  const activeCount = suppliers.filter((supplier) => supplier.status === "ACTIVE").length;
  const inactiveCount = suppliers.length - activeCount;

  const saveSupplier = (form) => {
    const duplicate = suppliers.some((supplier) =>
      supplier.name.toLowerCase() === form.name.toLowerCase() &&
      supplier.id !== editingSupplier?.id
    );
    if (duplicate) return { error: "A supplier with this name already exists." };

    let updated;
    if (editingSupplier) {
      updated = suppliers.map((supplier) => supplier.id === editingSupplier.id
        ? { ...supplier, ...form }
        : supplier);
      if (editingSupplier.name !== form.name) {
        const products = getMockProducts();
        saveMockProducts(products.map((product) => product.supplier === editingSupplier.name
          ? { ...product, supplier: form.name }
          : product));
      }
    } else {
      updated = [{
        ...form,
        id: `SUP-${Date.now()}`,
        status: "ACTIVE",
        createdAt: new Date().toISOString().slice(0, 10),
      }, ...suppliers];
    }

    setSuppliers(updated);
    saveMockSuppliers(updated);
    addMockAuditLog({ action: editingSupplier ? "UPDATE" : "CREATE", entityType: "SUPPLIER", entityId: editingSupplier?.id || updated[0].id, performedBy: currentUser?.fullName || currentUser?.username || "Current User", beforeAfter: editingSupplier ? { before: editingSupplier, after: { ...editingSupplier, ...form } } : updated[0] });
    setEditingSupplier(null);
    return { success: true };
  };

  const toggleStatus = (supplier) => {
    const nextStatus = supplier.status === "ACTIVE" ? "INACTIVE" : "ACTIVE";
    const action = nextStatus === "ACTIVE" ? "reactivate" : "deactivate";
    if (!window.confirm(`Are you sure you want to ${action} “${supplier.name}”? Supplier records are retained for history.`)) return;
    const updated = suppliers.map((item) => item.id === supplier.id ? { ...item, status: nextStatus } : item);
    setSuppliers(updated);
    saveMockSuppliers(updated);
    addMockAuditLog({ action: nextStatus === "ACTIVE" ? "REACTIVATE" : "DEACTIVATE", entityType: "SUPPLIER", entityId: supplier.id, performedBy: currentUser?.fullName || currentUser?.username || "Current User", beforeAfter: { before: supplier.status, after: nextStatus } });
  };

  const cardClass = "rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900";

  return (
    <div className="mx-auto max-w-[1500px] space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div><div className="flex items-center gap-2 text-xs text-slate-400"><span>Master Data</span><span>/</span><span className="text-emerald-700 dark:text-emerald-400">Suppliers</span></div><h1 className="mt-2 text-2xl font-bold text-slate-800 dark:text-white">Supplier Management</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Maintain supplier contacts used on goods receipts.</p></div>
        <button onClick={() => setEditingSupplier(false)} className="inline-flex items-center gap-2 rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-emerald-800"><Plus size={18} />Create Supplier</button>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard title="Total Suppliers" value={suppliers.length} icon={Truck} className={cardClass} />
        <StatCard title="Active Suppliers" value={activeCount} icon={CheckCircle2} className={cardClass} />
        <StatCard title="Inactive Suppliers" value={inactiveCount} icon={XCircle} className={cardClass} />
      </div>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-col gap-3 border-b border-slate-100 p-4 dark:border-slate-800 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative w-full sm:max-w-md"><Search size={17} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search supplier, contact, phone or email..." className="w-full rounded-lg border border-slate-200 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white" /></div>
          <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"><option value="ALL">All statuses</option><option value="ACTIVE">Active</option><option value="INACTIVE">Inactive</option></select>
        </div>
        <div className="px-5 py-3 text-sm text-slate-400">Showing {filteredSuppliers.length} of {suppliers.length} suppliers</div>
        <SupplierTable suppliers={filteredSuppliers} onEdit={setEditingSupplier} onToggleStatus={toggleStatus} />
      </section>

      {editingSupplier !== null && <SupplierModal supplier={editingSupplier || null} onClose={() => setEditingSupplier(null)} onSave={saveSupplier} />}
    </div>
  );
}

function StatCard({ title, value, icon: Icon, className }) {
  return <div className={className}><div className="flex items-center justify-between"><p className="text-sm text-slate-500 dark:text-slate-400">{title}</p><div className="rounded-lg bg-emerald-50 p-2 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400"><Icon size={19} /></div></div><p className="mt-3 text-2xl font-bold text-slate-800 dark:text-white">{value}</p></div>;
}

export default Suppliers;
