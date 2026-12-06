import { useEffect, useState } from "react";
import { MapPin, Pencil, RefreshCw, Warehouse } from "lucide-react";
import { getApiErrorMessage } from "../services/api";
import { listWarehouses, updateWarehouse } from "../services/operationsApi";

export default function Warehouses() {
  const [warehouses, setWarehouses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(null);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({ name: "", address: "" });
  const refresh = () => listWarehouses().then(setWarehouses).catch((e) => setError(getApiErrorMessage(e, "Unable to load warehouse."))).finally(() => setLoading(false));
  useEffect(() => { refresh(); }, []);
  const save = async (event) => {
    event.preventDefault(); setSaving(true); setError("");
    try { await updateWarehouse(editing.id, { name: form.name.trim(), address: form.address.trim() || null }); await refresh(); setEditing(null); }
    catch (e) { setError(getApiErrorMessage(e, "Unable to save warehouse.")); }
    finally { setSaving(false); }
  };
  return <div className="mx-auto max-w-[1500px] space-y-6">
    <div className="flex items-center justify-between"><div><p className="text-xs text-slate-400">Master Data / Warehouses</p><h1 className="mt-2 text-2xl font-bold text-slate-800 dark:text-white">Warehouse</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">This system currently uses one warehouse record.</p></div><button onClick={refresh} className="rounded-lg border border-slate-200 p-3 text-slate-500 dark:text-slate-400 dark:border-slate-700"><RefreshCw size={18}/></button></div>
    {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"><div className="border-b border-slate-100 p-5 text-sm text-slate-500 dark:text-slate-400 dark:border-slate-800">{loading ? "Loading warehouse…" : `${warehouses.length} warehouse`}</div>{warehouses.map((warehouse) => <div key={warehouse.id} className="flex flex-wrap items-center justify-between gap-4 p-6"><div className="flex items-center gap-4"><div className="rounded-xl bg-emerald-50 p-3 text-emerald-700"><Warehouse/></div><div><h2 className="font-semibold text-slate-800 dark:text-white">{warehouse.name}</h2><p className="mt-1 flex items-center gap-1 text-sm text-slate-500 dark:text-slate-400"><MapPin size={14}/>{warehouse.address || "No address set"}</p></div></div><button onClick={() => { setEditing(warehouse); setForm({ name: warehouse.name || "", address: warehouse.address || "" }); setError(""); }} className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600 dark:text-slate-300 dark:border-slate-700"><Pencil size={16}/>Edit details</button></div>)}</section>
    {editing && <div className="fixed inset-0 z-50 grid place-items-center bg-slate-950/50 p-4"><form onSubmit={save} className="w-full max-w-lg space-y-4 rounded-2xl bg-white p-6 dark:bg-slate-900"><h2 className="text-lg font-bold">Edit warehouse</h2><label className="block text-sm">Name<input required maxLength={120} value={form.name} onChange={(e) => setForm({...form,name:e.target.value})} className="mt-1 w-full rounded-lg border p-3 dark:border-slate-700 dark:bg-slate-800"/></label><label className="block text-sm">Address<input maxLength={250} value={form.address} onChange={(e) => setForm({...form,address:e.target.value})} className="mt-1 w-full rounded-lg border p-3 dark:border-slate-700 dark:bg-slate-800"/></label>{error && <p role="alert" className="text-sm text-red-600">{error}</p>}<div className="flex justify-end gap-2"><button type="button" onClick={() => setEditing(null)} className="rounded-lg border px-4 py-2">Cancel</button><button disabled={saving} className="rounded-lg bg-emerald-700 px-4 py-2 text-white">{saving?"Saving…":"Save"}</button></div></form></div>}
  </div>;
}
