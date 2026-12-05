
import { useMemo, useState } from "react";
import {
  Warehouse,
  CheckCircle2,
  XCircle,
  Search,
  Plus,
  RefreshCw,
} from "lucide-react";

import WarehouseTable from "../components/warehouses/WarehouseTable";
import WarehouseModal from "../components/warehouses/WarehouseModal";
import { getMockWarehouses, saveMockWarehouses } from "../services/mockWarehouses";
import { useAuth } from "../context/AuthContext";
import { addMockAuditLog } from "../services/mockAuditLogs";

function StatCard({ title, value, icon: Icon, color }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-center justify-between">
        <p className="text-sm text-slate-500 dark:text-slate-400">{title}</p>
        <div className={`rounded-lg p-2 ${color}`}>
          <Icon size={20} />
        </div>
      </div>
      <p className="mt-4 text-3xl font-bold text-slate-800 dark:text-white">
        {value}
      </p>
    </div>
  );
}

export default function Warehouses() {
  const { currentUser } = useAuth();
  const [warehouses, setWarehouses] = useState(() => getMockWarehouses());
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [modalOpen, setModalOpen] = useState(false);
  const [selectedWarehouse, setSelectedWarehouse] = useState(null);
  const [viewMode, setViewMode] = useState(false);

  const activeCount = warehouses.filter(
    (item) => item.status === "ACTIVE"
  ).length;

  const inactiveCount = warehouses.filter(
    (item) => item.status === "INACTIVE"
  ).length;

  const filteredWarehouses = useMemo(() => {
    return warehouses.filter((item) => {
      const keyword = search.toLowerCase();

      const matchesSearch =
        item.name.toLowerCase().includes(keyword) ||
        item.code.toLowerCase().includes(keyword) ||
        item.address.toLowerCase().includes(keyword) ||
        item.manager.toLowerCase().includes(keyword) ||
        item.phone.toLowerCase().includes(keyword);

      const matchesStatus =
        statusFilter === "ALL" || item.status === statusFilter;

      return matchesSearch && matchesStatus;
    });
  }, [warehouses, search, statusFilter]);

  const openCreateModal = () => {
    setSelectedWarehouse(null);
    setViewMode(false);
    setModalOpen(true);
  };

  const openEditModal = (warehouse) => {
    setSelectedWarehouse(warehouse);
    setViewMode(false);
    setModalOpen(true);
  };

  const openViewModal = (warehouse) => {
    setSelectedWarehouse(warehouse);
    setViewMode(true);
    setModalOpen(true);
  };

  const saveWarehouse = (formData) => {
    const duplicateCode = warehouses.some((warehouse) =>
      warehouse.code.toLowerCase() === formData.code.toLowerCase() &&
      warehouse.id !== selectedWarehouse?.id
    );
    if (duplicateCode) return { error: "A warehouse with this code already exists." };

    let updated;
    if (selectedWarehouse) {
      updated = warehouses.map((item) =>
          item.id === selectedWarehouse.id
            ? { ...item, ...formData }
            : item
      );
    } else {
      const newWarehouse = {
        ...formData,
        id: `WH-${String(Date.now()).slice(-6)}`,
        createdAt: new Date().toISOString().slice(0, 10),
      };

      updated = [newWarehouse, ...warehouses];
    }

    setWarehouses(updated);
    saveMockWarehouses(updated);
    addMockAuditLog({ action: selectedWarehouse ? "UPDATE" : "CREATE", entityType: "WAREHOUSE", entityId: selectedWarehouse?.id || updated[0].id, performedBy: currentUser?.fullName || currentUser?.username || "Current User", beforeAfter: selectedWarehouse ? { before: selectedWarehouse, after: { ...selectedWarehouse, ...formData } } : updated[0] });

    setModalOpen(false);
    setSelectedWarehouse(null);
    return { success: true };
  };

  const toggleStatus = (warehouse) => {
    const nextStatus =
      warehouse.status === "ACTIVE" ? "INACTIVE" : "ACTIVE";

    const confirmed = window.confirm(
      `Are you sure you want to ${
        nextStatus === "ACTIVE" ? "activate" : "deactivate"
      } ${warehouse.name}?`
    );

    if (!confirmed) return;

    const updated = warehouses.map((item) =>
        item.id === warehouse.id
          ? { ...item, status: nextStatus }
          : item
    );
    setWarehouses(updated);
    saveMockWarehouses(updated);
    addMockAuditLog({ action: nextStatus === "ACTIVE" ? "REACTIVATE" : "DEACTIVATE", entityType: "WAREHOUSE", entityId: warehouse.id, performedBy: currentUser?.fullName || currentUser?.username || "Current User", beforeAfter: { before: warehouse.status, after: nextStatus } });
  };

  const refreshData = () => {
    setSearch("");
    setStatusFilter("ALL");
  };

  return (
    <div className="mx-auto max-w-[1500px] space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-sm text-slate-400">
            Master Data / Warehouses
          </p>
          <h1 className="mt-2 text-2xl font-bold text-slate-800 dark:text-white">
            Warehouse Management
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Manage warehouse locations and information.
          </p>
        </div>

        <button
          onClick={openCreateModal}
          className="flex items-center gap-2 rounded-lg bg-emerald-700 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-800"
        >
          <Plus size={18} />
          Create Warehouse
        </button>
      </div>

      {/* Statistics */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-3">
        <StatCard
          title="Total Warehouses"
          value={warehouses.length}
          icon={Warehouse}
          color="bg-blue-50 text-blue-600"
        />
        <StatCard
          title="Active Warehouses"
          value={activeCount}
          icon={CheckCircle2}
          color="bg-emerald-50 text-emerald-600"
        />
        <StatCard
          title="Inactive Warehouses"
          value={inactiveCount}
          icon={XCircle}
          color="bg-red-50 text-red-600"
        />
      </div>

      {/* Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-col gap-4 border-b border-slate-100 p-5 dark:border-slate-800 lg:flex-row lg:items-center lg:justify-between">
          <div className="relative w-full lg:max-w-md">
            <Search
              size={19}
              className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400"
            />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search warehouse name, code or address..."
              className="w-full rounded-lg border border-slate-200 py-3 pl-11 pr-4 text-sm outline-none transition focus:border-emerald-500 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            />
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-lg border border-slate-200 px-4 py-3 text-sm text-slate-600 outline-none focus:border-emerald-500 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            >
              <option value="ALL">All Status</option>
              <option value="ACTIVE">Active</option>
              <option value="INACTIVE">Inactive</option>
            </select>

            <button
              onClick={refreshData}
              title="Reset filters"
              className="rounded-lg border border-slate-200 p-3 text-slate-500 hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              <RefreshCw size={18} />
            </button>
          </div>
        </div>

        <div className="px-5 py-3 text-sm text-slate-400">
          Showing {filteredWarehouses.length} of {warehouses.length} warehouses
        </div>

        <WarehouseTable
          warehouses={filteredWarehouses}
          onView={openViewModal}
          onEdit={openEditModal}
          onToggleStatus={toggleStatus}
        />
      </div>

      {/* Modal */}
      {modalOpen && (
        <WarehouseModal
          key={`${selectedWarehouse?.id || "new"}-${viewMode ? "view" : "edit"}`}
          warehouse={selectedWarehouse}
          viewMode={viewMode}
          onClose={() => setModalOpen(false)}
          onSave={saveWarehouse}
        />
      )}
    </div>
  );
}
