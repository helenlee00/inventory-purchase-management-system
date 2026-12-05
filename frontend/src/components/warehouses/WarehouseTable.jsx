
import {
  Warehouse,
  Eye,
  Pencil,
  Power,
  MapPin,
} from "lucide-react";

export default function WarehouseTable({
  warehouses,
  onView,
  onEdit,
  onToggleStatus,
}) {
  if (warehouses.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-16 text-center">
        <Warehouse size={40} className="text-slate-300" />
        <p className="mt-4 font-semibold text-slate-700 dark:text-white">
          No warehouses found
        </p>
        <p className="mt-1 text-sm text-slate-400">
          Try changing your search or filter.
        </p>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[900px] text-left">
        <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800 dark:text-slate-400">
          <tr>
            <th className="px-6 py-4 font-semibold">Warehouse</th>
            <th className="px-6 py-4 font-semibold">Code</th>
            <th className="px-6 py-4 font-semibold">Address</th>
            <th className="px-6 py-4 font-semibold">Manager</th>
            <th className="px-6 py-4 font-semibold">Phone</th>
            <th className="px-6 py-4 font-semibold">Status</th>
            <th className="px-6 py-4 text-center font-semibold">Actions</th>
          </tr>
        </thead>

        <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
          {warehouses.map((warehouse) => (
            <tr
              key={warehouse.id}
              className="transition hover:bg-slate-50/80 dark:hover:bg-slate-800/50"
            >
              <td className="px-6 py-5">
                <div className="flex items-center gap-3">
                  <div className="rounded-lg bg-emerald-50 p-2.5 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400">
                    <Warehouse size={20} />
                  </div>
                  <div>
                    <p className="font-semibold text-slate-800 dark:text-white">
                      {warehouse.name}
                    </p>
                    <p className="mt-1 text-xs text-slate-400">
                      ID: {warehouse.id}
                    </p>
                  </div>
                </div>
              </td>

              <td className="px-6 py-5 text-sm font-medium text-slate-600 dark:text-slate-300">
                {warehouse.code}
              </td>

              <td className="px-6 py-5">
                <div className="flex max-w-[220px] items-start gap-2 text-sm text-slate-600 dark:text-slate-300">
                  <MapPin size={16} className="mt-0.5 shrink-0 text-slate-400" />
                  {warehouse.address || "—"}
                </div>
              </td>

              <td className="px-6 py-5 text-sm text-slate-600 dark:text-slate-300">
                {warehouse.manager || "—"}
              </td>

              <td className="px-6 py-5 text-sm text-slate-600 dark:text-slate-300">
                {warehouse.phone || "—"}
              </td>

              <td className="px-6 py-5">
                <span
                  className={`rounded-full px-3 py-1.5 text-xs font-semibold ${
                    warehouse.status === "ACTIVE"
                      ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400"
                      : "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400"
                  }`}
                >
                  {warehouse.status === "ACTIVE" ? "Active" : "Inactive"}
                </span>
              </td>

              <td className="px-6 py-5">
                <div className="flex items-center justify-center gap-3">
                  <button
                    onClick={() => onView(warehouse)}
                    title="View details"
                    className="text-slate-400 transition hover:text-emerald-600"
                  >
                    <Eye size={19} />
                  </button>

                  <button
                    onClick={() => onEdit(warehouse)}
                    title="Edit warehouse"
                    className="text-slate-400 transition hover:text-blue-600"
                  >
                    <Pencil size={19} />
                  </button>

                  <button
                    onClick={() => onToggleStatus(warehouse)}
                    title={
                      warehouse.status === "ACTIVE"
                        ? "Deactivate warehouse"
                        : "Activate warehouse"
                    }
                    className={`transition ${
                      warehouse.status === "ACTIVE"
                        ? "text-slate-400 hover:text-red-600"
                        : "text-slate-400 hover:text-emerald-600"
                    }`}
                  >
                    <Power size={19} />
                  </button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
