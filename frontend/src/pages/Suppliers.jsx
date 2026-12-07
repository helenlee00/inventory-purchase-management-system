import { useCallback, useEffect, useMemo, useState } from "react";
import { CheckCircle2, Plus, Search, Truck, XCircle } from "lucide-react";
import SupplierModal from "../components/suppliers/SupplierModal";
import SupplierTable from "../components/suppliers/SupplierTable";
import { getApiErrorMessage } from "../services/api";
import { createSupplier, listSuppliers, setSupplierStatus, updateSupplier } from "../services/suppliersApi";
import useUrlSearch from "../hooks/useUrlSearch";

function Suppliers() {
  const [suppliers, setSuppliers] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useUrlSearch();
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [editingSupplier, setEditingSupplier] = useState(null);

  const fetchSuppliers = useCallback(() => listSuppliers(), []);

  useEffect(() => {
    let active = true;
    fetchSuppliers()
      .then((result) => {
        if (!active) return;
        setSuppliers(result.suppliers);
        setTotal(result.total);
        setError("");
      })
      .catch((requestError) => {
        if (active) setError(getApiErrorMessage(requestError, "Unable to load suppliers."));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [fetchSuppliers]);

  const refreshSuppliers = async () => {
    const result = await fetchSuppliers();
    setSuppliers(result.suppliers);
    setTotal(result.total);
    setError("");
  };

  const filteredSuppliers = useMemo(() => suppliers.filter((supplier) => {
    const searchable = [supplier.name, supplier.contactPerson, supplier.phone, supplier.email, supplier.address].join(" ").toLowerCase();
    return searchable.includes(search.trim().toLowerCase()) &&
      (statusFilter === "ALL" || supplier.status === statusFilter);
  }), [suppliers, search, statusFilter]);

  const activeCount = suppliers.filter((supplier) => supplier.status === "ACTIVE").length;
  const inactiveCount = suppliers.filter((supplier) => supplier.status === "INACTIVE").length;

  const saveSupplier = async (form) => {
    try {
      if (editingSupplier) await updateSupplier(editingSupplier.id, form);
      else await createSupplier(form);
      await refreshSuppliers();
      return { success: true };
    } catch (requestError) {
      return { error: getApiErrorMessage(requestError, "Unable to save supplier.") };
    }
  };

  const toggleStatus = async (supplier) => {
    const active = supplier.status !== "ACTIVE";
    const action = active ? "reactivate" : "deactivate";
    if (!window.confirm(`Are you sure you want to ${action} “${supplier.name}”? Supplier records are retained for history.`)) return;
    setError("");
    try {
      await setSupplierStatus(supplier.id, active);
      await refreshSuppliers();
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, `Unable to ${action} supplier.`));
    }
  };

  const cardClass = "rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900";

  return (
    <div className="mx-auto max-w-[1500px] space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div><div className="flex items-center gap-2 text-xs text-slate-400"><span>Master Data</span><span>/</span><span className="text-emerald-700 dark:text-emerald-400">Suppliers</span></div><h1 className="mt-2 text-2xl font-bold text-slate-800 dark:text-white">Supplier Management</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Maintain supplier contacts used on goods receipts.</p></div>
        <button onClick={() => setEditingSupplier(false)} className="inline-flex items-center gap-2 rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-emerald-800"><Plus size={18} />Create Supplier</button>
      </div>

      {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">{error}</div>}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard title="Total Suppliers" value={total} icon={Truck} className={cardClass} />
        <StatCard title="Active Suppliers" value={activeCount} icon={CheckCircle2} className={cardClass} />
        <StatCard title="Inactive Suppliers" value={inactiveCount} icon={XCircle} className={cardClass} />
      </div>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-col gap-3 border-b border-slate-100 p-4 dark:border-slate-800 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative w-full sm:max-w-md"><Search size={17} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search supplier, contact, phone or email..." className="w-full rounded-lg border border-slate-200 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white" /></div>
          <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"><option value="ALL">All statuses</option><option value="ACTIVE">Active</option><option value="INACTIVE">Inactive</option></select>
        </div>
        <div className="px-5 py-3 text-sm text-slate-400">{loading ? "Loading suppliers…" : `Showing ${filteredSuppliers.length} of ${total} suppliers`}</div>
        {!loading && <SupplierTable suppliers={filteredSuppliers} onEdit={setEditingSupplier} onToggleStatus={toggleStatus} />}
      </section>

      {editingSupplier !== null && <SupplierModal supplier={editingSupplier || null} onClose={() => setEditingSupplier(null)} onSave={saveSupplier} />}
    </div>
  );
}

function StatCard({ title, value, icon: Icon, className }) {
  return <div className={className}><div className="flex items-center justify-between"><p className="text-sm text-slate-500 dark:text-slate-400">{title}</p><div className="rounded-lg bg-emerald-50 p-2 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400"><Icon size={19} /></div></div><p className="mt-3 text-2xl font-bold text-slate-800 dark:text-white">{value}</p></div>;
}

export default Suppliers;
