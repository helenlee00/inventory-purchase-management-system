import { useCallback, useEffect, useState } from "react";
import { Copy, KeyRound, RefreshCw, Wand2, X } from "lucide-react";
import { getApiErrorMessage } from "../../services/api";
import {
  announceResetRequestsChanged,
  generateTemporaryPassword,
  listResetRequests,
  rejectResetRequest,
  resolveResetRequest,
  RESET_REQUESTS_CHANGED,
} from "../../services/passwordResetsApi";

const roleLabels = { WH: "Warehouse Staff", MGR: "Manager" };

/** Set a temporary password for one request, then show it so the admin can pass it on. */
function ResolveDialog({ request, onClose, onDone }) {
  const [password, setPassword] = useState(() => generateTemporaryPassword());
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  const [copied, setCopied] = useState(false);

  const submit = async (event) => {
    event.preventDefault();
    if (password.length < 8) return setError("The temporary password needs at least 8 characters.");
    setSaving(true);
    setError("");
    try {
      await resolveResetRequest(request.id, password);
      setDone(true);
      onDone();
    } catch (resolveError) {
      setError(getApiErrorMessage(resolveError, "Unable to set the temporary password."));
    } finally {
      setSaving(false);
    }
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(password);
      setCopied(true);
    } catch {
      setCopied(false); // clipboard blocked (e.g. plain http): the admin copies by hand
    }
  };

  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
    <form onSubmit={submit} className="w-full max-w-md space-y-4 rounded-2xl bg-white p-6 shadow-xl dark:bg-slate-900">
      <div className="flex items-start justify-between gap-3">
        <div><h2 className="text-lg font-bold text-slate-800 dark:text-white">{done ? "Temporary password set" : "Set a temporary password"}</h2><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{request.full_name} ({request.username} · {roleLabels[request.role] || request.role})</p></div>
        <button type="button" onClick={onClose} aria-label="Close" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"><X size={18} /></button>
      </div>
      {request.note && <p className="rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-600 dark:bg-slate-800 dark:text-slate-300">Contact: {request.note}</p>}
      <div>
        <label htmlFor="temporary-password" className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">Temporary password</label>
        <div className="flex gap-2">
          <input id="temporary-password" value={password} readOnly={done} minLength={8} maxLength={128} onChange={(event) => setPassword(event.target.value)} className="w-full rounded-lg border border-slate-200 px-3 py-2.5 font-mono text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white" />
          {done
            ? <button type="button" onClick={copy} className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 text-sm dark:border-slate-700"><Copy size={15} />{copied ? "Copied" : "Copy"}</button>
            : <button type="button" onClick={() => setPassword(generateTemporaryPassword())} title="Generate another" className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 text-sm dark:border-slate-700"><Wand2 size={15} />New</button>}
        </div>
      </div>
      {done
        ? <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">Give this password to {request.full_name} in person or by phone/Zalo. It is not shown again. They must choose a new password when they sign in.</p>
        : <p className="text-xs text-slate-500 dark:text-slate-400">Check that the request really comes from this person before you give them the password.</p>}
      {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      <div className="flex justify-end gap-2 border-t border-slate-100 pt-4 dark:border-slate-800">
        {done
          ? <button type="button" onClick={onClose} className="rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white">Done</button>
          : <><button type="button" onClick={onClose} className="rounded-lg border border-slate-200 px-4 py-2.5 text-sm dark:border-slate-700">Cancel</button><button disabled={saving} className="rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50">{saving ? "Saving..." : "Set Password"}</button></>}
      </div>
    </form>
  </div>;
}

/** Users page: 'forgot password' requests waiting for an administrator. Hidden when none. */
export default function ResetRequestsPanel({ onChanged }) {
  const [requests, setRequests] = useState([]);
  const [error, setError] = useState("");
  const [resolving, setResolving] = useState(null);

  const load = useCallback(async () => {
    try {
      setRequests((await listResetRequests({ status: "PENDING" })).items);
      setError("");
    } catch (loadError) {
      setError(getApiErrorMessage(loadError, "Unable to load password reset requests."));
    }
  }, []);

  useEffect(() => {
    const timeout = window.setTimeout(load, 0);
    window.addEventListener(RESET_REQUESTS_CHANGED, load);
    return () => {
      window.clearTimeout(timeout);
      window.removeEventListener(RESET_REQUESTS_CHANGED, load);
    };
  }, [load]);

  const handled = () => {
    announceResetRequestsChanged(); // the bell and this list reload
    onChanged?.();
  };

  const reject = async (request) => {
    if (!window.confirm(`Reject the request of ${request.username}? Their password does not change.`)) return;
    try {
      await rejectResetRequest(request.id);
      handled();
    } catch (rejectError) {
      setError(getApiErrorMessage(rejectError, "Unable to reject the request."));
    }
  };

  // Outside the list: it must stay open (showing the password) after the last request is handled.
  const dialog = resolving && <ResolveDialog request={resolving} onClose={() => setResolving(null)} onDone={handled} />;
  if (!requests.length && !error) return dialog || null;
  return <><section className="overflow-hidden rounded-xl border border-amber-200 bg-amber-50/60 dark:border-amber-900 dark:bg-amber-950/20">
    <div className="flex items-center justify-between gap-3 border-b border-amber-200 px-5 py-3 dark:border-amber-900">
      <div className="flex items-center gap-2"><KeyRound size={18} className="text-amber-700 dark:text-amber-300" /><h2 className="font-semibold text-slate-800 dark:text-white">Password reset requests ({requests.length})</h2></div>
      <button onClick={load} title="Refresh requests" className="rounded-lg p-2 text-slate-600 hover:bg-amber-100 dark:text-slate-300 dark:hover:bg-amber-900/30"><RefreshCw size={16} /></button>
    </div>
    {error && <p role="alert" className="m-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p>}
    <div className="divide-y divide-amber-200 dark:divide-amber-900">
      {requests.map((request) => <div key={request.id} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0">
          <p className="font-medium text-slate-800 dark:text-white">{request.full_name} <span className="text-sm font-normal text-slate-500 dark:text-slate-400">{request.username} · {roleLabels[request.role] || request.role}</span>{request.user_status !== "ACTIVE" && <span className="ml-2 rounded-full bg-red-50 px-2 py-0.5 text-xs font-semibold text-red-700">Locked</span>}</p>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">Asked {new Date(request.created_at).toLocaleString()}</p>
          {request.note && <p className="mt-1 text-sm text-slate-700 dark:text-slate-300">Contact: {request.note}</p>}
        </div>
        <div className="flex shrink-0 gap-2">
          <button onClick={() => setResolving(request)} className="inline-flex items-center gap-1 rounded-lg bg-emerald-700 px-3 py-2 text-sm font-semibold text-white hover:bg-emerald-800"><KeyRound size={15} />Set Temporary Password</button>
          <button onClick={() => reject(request)} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300">Reject</button>
        </div>
      </div>)}
    </div>
  </section>{dialog}</>;
}