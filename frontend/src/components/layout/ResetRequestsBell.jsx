import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bell, KeyRound } from "lucide-react";
import { getApiErrorMessage } from "../../services/api";
import { listResetRequests, RESET_REQUESTS_CHANGED } from "../../services/passwordResetsApi";

/** Administrator bell: 'forgot password' requests waiting to be handled. */
export default function ResetRequestsBell() {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [requests, setRequests] = useState([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const page = await listResetRequests({ status: "PENDING", limit: 10 });
      setRequests(page.items);
      setTotal(page.total);
      setError("");
    } catch (loadError) {
      setError(getApiErrorMessage(loadError, "Unable to load password requests."));
    }
  }, []);

  // Every minute, when the window gets focus, and when the Users page handles one.
  useEffect(() => {
    const timeout = window.setTimeout(load, 0);
    const interval = window.setInterval(load, 60_000);
    window.addEventListener("focus", load);
    window.addEventListener(RESET_REQUESTS_CHANGED, load);
    return () => {
      window.clearTimeout(timeout);
      window.clearInterval(interval);
      window.removeEventListener("focus", load);
      window.removeEventListener(RESET_REQUESTS_CHANGED, load);
    };
  }, [load]);

  const openUsers = () => {
    setOpen(false);
    navigate("/users");
  };

  return <div className="relative">
    <button
      onClick={() => { setOpen(!open); if (!open) load(); }}
      aria-label={total ? `${total} password reset requests` : "Notifications"}
      aria-expanded={open}
      title="Password reset requests"
      className="relative rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
    >
      <Bell size={20} />
      {total > 0 && <span className="absolute -right-0.5 -top-0.5 flex min-h-4 min-w-4 items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-bold leading-none text-white">{total > 99 ? "99+" : total}</span>}
    </button>
    {open && <div className="absolute right-0 top-12 z-50 w-80 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl sm:w-96 dark:border-slate-700 dark:bg-slate-900">
      <div className="flex items-start justify-between border-b border-slate-100 px-4 py-3 dark:border-slate-800">
        <div><p className="font-semibold text-slate-800 dark:text-white">Password reset requests</p><p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">Sent from "Forgot password" on the login page</p></div>
        {total > 0 && <span className="rounded-full bg-red-50 px-2 py-1 text-xs font-semibold text-red-700 dark:bg-red-950/50 dark:text-red-300">{total}</span>}
      </div>
      <div className="max-h-80 overflow-y-auto">
        {error && <p role="alert" className="px-4 py-6 text-center text-sm text-red-600">{error}</p>}
        {!error && requests.length === 0 && <p className="px-4 py-6 text-center text-sm text-slate-500 dark:text-slate-400">No requests waiting.</p>}
        {!error && requests.map((request) => <button key={request.id} type="button" onClick={openUsers} className="flex w-full items-start gap-3 border-b border-slate-100 px-4 py-3 text-left last:border-0 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800">
          <span className="mt-0.5 rounded-lg bg-amber-50 p-2 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300"><KeyRound size={16} /></span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-slate-800 dark:text-white">{request.full_name} <span className="text-xs font-normal text-slate-500">({request.username} · {request.role})</span></p>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{new Date(request.created_at).toLocaleString()}</p>
            {request.note && <p className="mt-1 truncate text-xs text-slate-600 dark:text-slate-300">“{request.note}”</p>}
          </div>
        </button>)}
      </div>
      <button type="button" onClick={openUsers} className="w-full border-t border-slate-100 px-4 py-3 text-left text-xs font-semibold text-emerald-700 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800">Handle them in Users →</button>
    </div>}
  </div>;
}