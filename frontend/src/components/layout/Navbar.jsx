import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Menu, Search, Bell, Sun, Moon, ChevronDown, LogOut, UserRound, KeyRound, AlertTriangle,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { getApiErrorMessage } from "../../services/api";
import { listLowStockAlerts } from "../../services/stockAlertsApi";

const roleLabels = {
  WH: "Warehouse Staff",
  MGR: "Manager",
  ADM: "Administrator",
};

function Navbar({ onToggleSidebar, darkMode, onToggleTheme }) {
  const { currentUser, logout } = useAuth();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [lowStockAlerts, setLowStockAlerts] = useState([]);
  const [alertsLoading, setAlertsLoading] = useState(false);
  const [alertsError, setAlertsError] = useState("");
  const isManager = currentUser?.role === "MGR";

  const refreshAlerts = useCallback(async () => {
    try {
      const alerts = await listLowStockAlerts();
      setLowStockAlerts(alerts);
      setAlertsError("");
    } catch (error) {
      setAlertsError(getApiErrorMessage(error, "Unable to load low-stock alerts."));
    } finally {
      setAlertsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!isManager) return undefined;

    let active = true;
    let requestInProgress = false;
    const loadAlerts = async () => {
      if (requestInProgress) return;
      requestInProgress = true;
      try {
        const alerts = await listLowStockAlerts();
        if (active) {
          setLowStockAlerts(alerts);
          setAlertsError("");
        }
      } catch (error) {
        if (active) setAlertsError(getApiErrorMessage(error, "Unable to load low-stock alerts."));
      } finally {
        requestInProgress = false;
      }
    };

    loadAlerts();
    const intervalId = window.setInterval(loadAlerts, 60_000);
    window.addEventListener("focus", loadAlerts);
    return () => {
      active = false;
      window.clearInterval(intervalId);
      window.removeEventListener("focus", loadAlerts);
    };
  }, [isManager]);

  const handleLogout = () => {
    logout();
    navigate("/login", { replace: true });
  };

  const initials = (currentUser?.fullName || "User")
    .split(" ")
    .filter(Boolean)
    .slice(-2)
    .map((part) => part[0])
    .join("")
    .toUpperCase();

  return (
    <header className="sticky top-0 z-30 flex h-[72px] items-center justify-between border-b border-slate-200 bg-white px-6 dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-center gap-4">
        <button onClick={onToggleSidebar} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800" title="Toggle sidebar">
          <Menu size={21} />
        </button>
        <div className="hidden items-center gap-2 rounded-lg bg-slate-100 px-3 py-2 sm:flex dark:bg-slate-800">
          <Search size={17} className="text-slate-400" />
          <input type="text" placeholder="Search..." className="w-48 bg-transparent text-sm text-slate-700 outline-none placeholder:text-slate-400 dark:text-white" />
        </div>
      </div>

      <div className="flex items-center gap-3">
        <button onClick={onToggleTheme} title="Toggle theme" className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800">
          {darkMode ? <Sun size={20} /> : <Moon size={20} />}
        </button>
        {isManager && <div className="relative">
          <button
            onClick={() => {
              const opening = !notificationsOpen;
              setNotificationsOpen(opening);
              if (opening) {
                setAlertsLoading(true);
                refreshAlerts();
              }
            }}
            aria-label={lowStockAlerts.length ? `${lowStockAlerts.length} low-stock alerts` : "Notifications"}
            aria-expanded={notificationsOpen}
            className="relative rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            title="Low stock notifications"
          >
            <Bell size={20} />
            {lowStockAlerts.length > 0 && <span className="absolute -right-0.5 -top-0.5 flex min-h-4 min-w-4 items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-bold leading-none text-white">{lowStockAlerts.length > 99 ? "99+" : lowStockAlerts.length}</span>}
          </button>
          {notificationsOpen && <div className="absolute right-0 top-12 z-50 w-80 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl sm:w-96 dark:border-slate-700 dark:bg-slate-900">
            <div className="flex items-start justify-between border-b border-slate-100 px-4 py-3 dark:border-slate-800">
              <div><p className="font-semibold text-slate-800 dark:text-white">Low stock alerts</p><p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">Products below minimum stock</p></div>
              {lowStockAlerts.length > 0 && <span className="rounded-full bg-red-50 px-2 py-1 text-xs font-semibold text-red-700 dark:bg-red-950/50 dark:text-red-300">{lowStockAlerts.length}</span>}
            </div>
            <div className="max-h-80 overflow-y-auto">
              {alertsLoading && <p className="px-4 py-6 text-center text-sm text-slate-500 dark:text-slate-400">Checking inventory…</p>}
              {!alertsLoading && alertsError && <p role="alert" className="px-4 py-6 text-center text-sm text-red-600">{alertsError}</p>}
              {!alertsLoading && !alertsError && lowStockAlerts.length === 0 && <p className="px-4 py-6 text-center text-sm text-slate-500 dark:text-slate-400">No low-stock products right now.</p>}
              {!alertsLoading && !alertsError && lowStockAlerts.map((alert) => <div key={alert.id} className="flex items-start gap-3 border-b border-slate-100 px-4 py-3 last:border-0 dark:border-slate-800">
                <span className={`mt-0.5 rounded-lg p-2 ${alert.stockStatus === "OUT_OF_STOCK" ? "bg-red-50 text-red-600 dark:bg-red-950/40 dark:text-red-300" : "bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300"}`}><AlertTriangle size={16} /></span>
                <div className="min-w-0 flex-1"><p className="truncate text-sm font-medium text-slate-800 dark:text-white">{alert.productName}</p><p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{alert.sku} · {alert.stockStatus === "OUT_OF_STOCK" ? "Out of stock" : "Low stock"}</p><p className="mt-1 text-xs font-medium text-slate-600 dark:text-slate-300">Available: {alert.quantity} · Minimum: {alert.minimumStock}</p></div>
              </div>)}
            </div>
            <p className="border-t border-slate-100 px-4 py-3 text-xs text-slate-400 dark:border-slate-800">Alerts refresh automatically every minute.</p>
          </div>}
        </div>}

        <div className="relative ml-2 border-l border-slate-200 pl-4 dark:border-slate-700">
          <button onClick={() => setMenuOpen((open) => !open)} className="flex items-center gap-2 rounded-lg p-1.5 hover:bg-slate-50 dark:hover:bg-slate-800">
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-emerald-100 text-sm font-bold text-emerald-800 dark:bg-emerald-900 dark:text-emerald-200">{initials}</div>
            <div className="hidden text-left sm:block">
              <p className="text-sm font-semibold text-slate-800 dark:text-white">{currentUser?.fullName || "User"}</p>
              <p className="text-xs text-slate-500 dark:text-slate-400">{roleLabels[currentUser?.role] || "User"}</p>
            </div>
            <ChevronDown size={16} className="hidden text-slate-400 sm:block" />
          </button>

          {menuOpen && (
            <div className="absolute right-0 top-12 z-50 w-56 rounded-xl border border-slate-200 bg-white p-2 shadow-lg dark:border-slate-700 dark:bg-slate-900">
              <div className="border-b border-slate-100 px-3 py-2 dark:border-slate-800">
                <p className="text-xs text-slate-500 dark:text-slate-400">Signed in as</p>
                <p className="truncate text-sm font-semibold text-slate-800 dark:text-white">{currentUser?.username}</p>
              </div>
              <div className="px-3 py-2 text-xs text-slate-500 dark:text-slate-400"><UserRound size={13} className="mr-1 inline" />{roleLabels[currentUser?.role]}</div>
              <button onClick={() => { setMenuOpen(false); navigate("/change-password"); }} className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800">
                <KeyRound size={16} /> Change Password
              </button>
              <button onClick={handleLogout} className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm font-medium text-red-600 hover:bg-red-50 dark:hover:bg-red-950/30">
                <LogOut size={16} /> Sign Out
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}

export default Navbar;
