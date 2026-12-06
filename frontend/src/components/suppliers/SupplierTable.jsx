import { Mail, MapPin, Pencil, Phone, Power, RotateCcw, Truck } from "lucide-react";

export default function SupplierTable({ suppliers, onEdit, onToggleStatus }) {
  if (!suppliers.length) {
    return <div className="flex flex-col items-center py-14 text-center"><Truck size={38} className="text-slate-300" /><p className="mt-3 font-semibold text-slate-700 dark:text-white">No suppliers found</p><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Try a different search or filter.</p></div>;
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[850px] text-left text-sm">
        <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800 dark:text-slate-400"><tr><th className="px-5 py-4">Supplier</th><th className="px-5 py-4">Contact</th><th className="px-5 py-4">Phone / Email</th><th className="px-5 py-4">Status</th><th className="px-5 py-4 text-right">Actions</th></tr></thead>
        <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
          {suppliers.map((supplier) => <tr key={supplier.id} className="hover:bg-emerald-50/40 dark:hover:bg-slate-800/50">
            <td className="px-5 py-4"><p className="font-semibold text-slate-800 dark:text-white">{supplier.name}</p><p className="mt-1 flex items-center gap-1 text-xs text-slate-500 dark:text-slate-400"><MapPin size={13} />{supplier.address || "Address not provided"}</p></td>
            <td className="px-5 py-4 text-slate-600 dark:text-slate-300">{supplier.contactPerson || "—"}</td>
            <td className="px-5 py-4"><p className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">{supplier.phone ? <><Phone size={14} />{supplier.phone}</> : "—"}</p><p className="mt-1 flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400">{supplier.email ? <><Mail size={13} />{supplier.email}</> : ""}</p></td>
            <td className="px-5 py-4"><span className={`rounded-full px-3 py-1 text-xs font-semibold ${supplier.status === "ACTIVE" ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"}`}>{supplier.status === "ACTIVE" ? "Active" : "Inactive"}</span></td>
            <td className="px-5 py-4"><div className="flex justify-end gap-1"><button onClick={() => onEdit(supplier)} title="Edit supplier" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-blue-600 dark:hover:bg-slate-700"><Pencil size={17} /></button><button onClick={() => onToggleStatus(supplier)} title={supplier.status === "ACTIVE" ? "Deactivate supplier" : "Reactivate supplier"} className={`rounded-lg p-2 text-slate-400 ${supplier.status === "ACTIVE" ? "hover:bg-amber-50 hover:text-amber-700" : "hover:bg-emerald-50 hover:text-emerald-700"}`}>{supplier.status === "ACTIVE" ? <Power size={17} /> : <RotateCcw size={17} />}</button></div></td>
          </tr>)}
        </tbody>
      </table>
    </div>
  );
}
