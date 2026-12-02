
import { useState } from "react";
import {
  LayoutDashboard,
  Package,
  Warehouse,
  ShoppingCart,
  Truck,
  BarChart3,
  Users,
  ChevronDown,
  ChevronRight,
  PanelLeftClose,
  Boxes,
} from "lucide-react";
import { NavLink, useLocation } from "react-router-dom";

function Sidebar({ collapsed, onToggle }) {
  const [productOpen, setProductOpen] = useState(true);
  const location = useLocation();

  const isProductActive = location.pathname.startsWith("/products");

  const navClass = ({ isActive }) =>
    `flex items-center gap-3 rounded-lg px-3 py-3 text-sm transition ${
      isActive
        ? "bg-emerald-100 font-semibold text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300"
        : "text-teal-50 hover:bg-white/10"
    }`;

  const menuItems = [
    { label: "Dashboard", path: "/", icon: LayoutDashboard },
    { label: "Manage Inventory", path: "/inventory", icon: Warehouse },
    { label: "Purchase Orders", path: "/purchase-orders", icon: ShoppingCart },
    { label: "Suppliers", path: "/suppliers", icon: Truck },
    { label: "Reports", path: "/reports", icon: BarChart3 },
    { label: "Users", path: "/users", icon: Users },
  ];

  return (
    <aside
      className={`fixed left-0 top-0 z-40 flex h-screen flex-col
        bg-[#07565B] text-white transition-all duration-300
        ${collapsed ? "w-[76px]" : "w-[260px]"}`}
    >
      {/* Logo */}
      <div className="flex h-[72px] shrink-0 items-center justify-between px-5">
        <div className="flex items-center gap-3 overflow-hidden">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center
            rounded-xl bg-white/15 text-white">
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
        <NavLink to="/" end className={navClass} title={collapsed ? "Dashboard" : ""}>
          <LayoutDashboard size={19} className="shrink-0" />
          {!collapsed && <span>Dashboard</span>}
        </NavLink>

        {/* Product section */}
        {!collapsed && (
          <p className="mb-2 mt-8 px-3 text-[10px] font-semibold
            uppercase tracking-widest text-emerald-200">
            Product Management
          </p>
        )}

        {collapsed ? (
          <NavLink
            to="/products"
            title="Manage Products"
            className={navClass}
          >
            <Package size={19} className="shrink-0" />
          </NavLink>
        ) : (
          <>
            <button
              onClick={() => setProductOpen(!productOpen)}
              className={`flex w-full items-center justify-between rounded-lg
                px-3 py-3 text-sm transition ${
                  isProductActive
                    ? "bg-emerald-100 font-semibold text-emerald-800"
                    : "text-teal-50 hover:bg-white/10"
                }`}
            >
              <span className="flex items-center gap-3">
                <Package size={19} />
                Manage Products
              </span>
              {productOpen ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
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
          <p className="mb-2 mt-8 px-3 text-[10px] font-semibold
            uppercase tracking-widest text-emerald-200">
            Operations
          </p>
        )}

        <div className="space-y-1">
          {menuItems.slice(1, 4).map((item) => {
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

        {!collapsed && (
          <p className="mb-2 mt-8 px-3 text-[10px] font-semibold
            uppercase tracking-widest text-emerald-200">
            Administration
          </p>
        )}

        {menuItems.slice(4).map((item) => {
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
      </nav>

      {/* Expand button */}
      {collapsed && (
        <div className="border-t border-white/10 p-3">
          <button
            onClick={onToggle}
            title="Expand sidebar"
            className="flex w-full justify-center rounded-lg p-3
              text-teal-100 hover:bg-white/10"
          >
            <ChevronRight size={19} />
          </button>
        </div>
      )}
    </aside>
  );
}

export default Sidebar;
