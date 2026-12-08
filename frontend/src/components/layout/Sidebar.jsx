
import { useState } from "react";
import {
  LayoutDashboard,
  Package,
  Warehouse,
  Truck,
  BarChart3,
  Users,
  ChevronDown,
  ChevronRight,
  PanelLeftClose,
  Boxes,
  PackagePlus,
  Building2,
  ClipboardCheck,
  ArrowDownToLine,
  SlidersHorizontal,
  FileClock,
} from "lucide-react";

import { NavLink, useLocation } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";

function Sidebar({ collapsed, onToggle }) {
  const location = useLocation();
  const { currentUser } = useAuth();

  const isProductActive = location.pathname.startsWith("/products");
  const [productOpen, setProductOpen] = useState(isProductActive);

  const permissions = currentUser?.permissions || [];
  const can = (permission) => permissions.includes(permission);

  const navClass = ({ isActive }) =>
    `flex items-center gap-3 rounded-lg px-3 py-3 text-sm transition ${
      isActive
        ? "bg-emerald-100 font-semibold text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300"
        : "text-teal-50 hover:bg-white/10"
    }`;

  // Operations menu
  const operationsItems = [
    ...(can("INVENTORY_VIEW")
      ? [
          {
            label: "Manage Inventory",
            path: "/inventory",
            icon: Warehouse,
          },
        ]
      : []),

    ...(can("GOODS_RECEIPT_MANAGE")
      ? [
          {
            label: "Goods Receipts",
            path: "/goods-receipts",
            icon: PackagePlus,
          },
        ]
      : []),

    // Managers need to open Stock Issues to review submissions even though they
    // cannot create issues themselves. The page still gates create/approval
    // actions by their specific permissions.
    ...(can("INVENTORY_VIEW")
      ? [{ label: "Stock Issues", path: "/stock-issues", icon: ArrowDownToLine }]
      : []),

    ...(can("STOCK_COUNT_MANAGE")
      ? [{ label: "Stock Counts", path: "/stock-counts", icon: ClipboardCheck }]
      : []),

    ...(can("STOCK_ADJUST")
      ? [{ label: "Stock Adjustments", path: "/stock-adjustments", icon: SlidersHorizontal }]
      : []),

  ];

  // Administration menu
  const administrationItems = [
    ...(can("REPORT_VIEW")
      ? [
          {
            label: "Reports",
            path: "/reports",
            icon: BarChart3,
          },
        ]
      : []),

    ...(can("USER_MANAGE")
      ? [
          {
            label: "Users",
            path: "/users",
            icon: Users,
          },
        ]
      : []),

    ...(can("AUDIT_LOG_VIEW")
      ? [{ label: "Audit Logs", path: "/audit-logs", icon: FileClock }]
      : []),
  ];

  return (
    <aside
      className={`fixed left-0 top-0 z-40 flex h-screen flex-col bg-[#07565B] text-white transition-all duration-300 ${
        collapsed ? "w-[76px]" : "w-[260px]"
      }`}
    >
      {/* Logo */}
      <div className="flex h-[72px] shrink-0 items-center justify-between px-5">
        <div className="flex items-center gap-3 overflow-hidden">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white/15 dark:bg-slate-900">
            <Boxes size={22} />
          </div>

          {!collapsed && (
            <span className="whitespace-nowrap text-xl font-bold tracking-tight">
              StockFlow
            </span>
          )}
        </div>

        {!collapsed && (
          <button
            onClick={onToggle}
            title="Collapse sidebar"
            className="rounded-lg p-1.5 text-teal-100 hover:bg-white/10"
          >
            <PanelLeftClose size={18} />
          </button>
        )}
      </div>

      {/* Navigation */}
      <nav className="flex-1 overflow-y-auto px-3 py-4">
        {/* Dashboard */}
        <NavLink
          to="/"
          end
          title={collapsed ? "Dashboard" : ""}
          className={navClass}
        >
          <LayoutDashboard size={19} className="shrink-0" />
          {!collapsed && <span>Dashboard</span>}
        </NavLink>

        {/* Product Management */}
        {can("MASTER_DATA_MANAGE") && (
          <>
            {!collapsed && (
              <p className="mb-2 mt-8 px-3 text-[10px] font-semibold uppercase tracking-widest text-emerald-200">
                Product Management
              </p>
            )}

            {collapsed ? (
              <>
                <NavLink to="/products" title="Manage Products" className={navClass}>
                  <Package size={19} />
                </NavLink>
                <NavLink to="/warehouses" title="Warehouses" className={navClass}>
                  <Building2 size={19} />
                </NavLink>
                <NavLink to="/suppliers" title="Suppliers" className={navClass}>
                  <Truck size={19} />
                </NavLink>
              </>
            ) : (
              <>
                <button
                  onClick={() => setProductOpen((open) => !open)}
                  className={`flex w-full items-center justify-between rounded-lg px-3 py-3 text-sm transition ${
                    isProductActive
                      ? "bg-emerald-100 font-semibold text-emerald-800"
                      : "text-teal-50 hover:bg-white/10"
                  }`}
                >
                  <span className="flex items-center gap-3">
                    <Package size={19} />
                    Manage Products
                  </span>

                  {productOpen ? (
                    <ChevronDown size={16} />
                  ) : (
                    <ChevronRight size={16} />
                  )}
                </button>

                {productOpen && (
                  <div className="ml-6 mt-2 space-y-1 border-l border-teal-300/40 pl-4">
                    <NavLink
                      to="/products"
                      end
                      className={({ isActive }) =>
                        `block rounded-md px-3 py-2 text-sm transition ${
                          isActive
                            ? "font-semibold text-emerald-200"
                            : "text-teal-100 hover:text-white"
                        }`
                      }
                    >
                      All Products
                    </NavLink>

                    <NavLink
                      to="/products/categories"
                      className={({ isActive }) =>
                        `block rounded-md px-3 py-2 text-sm transition ${
                          isActive
                            ? "font-semibold text-emerald-200"
                            : "text-teal-100 hover:text-white"
                        }`
                      }
                    >
                      Categories
                    </NavLink>
                  </div>
                )}
              </>
            )}
            {!collapsed && (
              <>
                <NavLink to="/warehouses" title="Warehouses" className={navClass}>
                  <Building2 size={19} className="shrink-0" />
                  <span>Warehouses</span>
                </NavLink>
                <NavLink to="/suppliers" title="Suppliers" className={navClass}>
                  <Truck size={19} className="shrink-0" />
                  <span>Suppliers</span>
                </NavLink>
              </>
            )}
          </>
        )}

        {/* Operations */}
        {operationsItems.length > 0 && (
          <>
            {!collapsed && (
              <p className="mb-2 mt-8 px-3 text-[10px] font-semibold uppercase tracking-widest text-emerald-200">
                Operations
              </p>
            )}

            <div className="space-y-1">
              {operationsItems.map((item) => {
                const Icon = item.icon;

                return (
                  <NavLink
                    key={item.path}
                    to={item.path}
                    title={collapsed ? item.label : ""}
                    className={navClass}
                  >
                    <Icon size={19} className="shrink-0" />
                    {!collapsed && <span>{item.label}</span>}
                  </NavLink>
                );
              })}
            </div>
          </>
        )}

        {/* Administration */}
        {administrationItems.length > 0 && (
          <>
            {!collapsed && (
              <p className="mb-2 mt-8 px-3 text-[10px] font-semibold uppercase tracking-widest text-emerald-200">
                Administration
              </p>
            )}

            <div className="space-y-1">
              {administrationItems.map((item) => {
                const Icon = item.icon;

                return (
                  <NavLink
                    key={item.path}
                    to={item.path}
                    title={collapsed ? item.label : ""}
                    className={navClass}
                  >
                    <Icon size={19} className="shrink-0" />
                    {!collapsed && <span>{item.label}</span>}
                  </NavLink>
                );
              })}
            </div>
          </>
        )}
      </nav>

      {/* Expand sidebar */}
      {collapsed && (
        <div className="border-t border-white/10 p-3">
          <button
            onClick={onToggle}
            title="Expand sidebar"
            className="flex w-full justify-center rounded-lg p-3 text-teal-100 hover:bg-white/10"
          >
            <ChevronRight size={19} />
          </button>
        </div>
      )}
    </aside>
  );
}

export default Sidebar;
