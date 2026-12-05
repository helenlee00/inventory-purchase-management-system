import { useState } from "react";
import { Download, Eye, FileClock, Search } from "lucide-react";
import { getMockAuditLogs } from "../services/mockAuditLogs";

function AuditLogs() {
  const [logs] = useState(() => getMockAuditLogs());
  const [search, setSearch] = useState("");
  const [entityFilter, setEntityFilter] = useState("ALL");
  const [expandedId, setExpandedId] = useState(null);

  const entities = [...new Set(logs.map((log) => log.entityType).filter(Boolean))].sort();
  const filtered = logs.filter((log) => {
    const query = search.trim().toLowerCase();
    const searchable = [log.id, log.action, log.entityType, log.entityId, log.performedBy, log.reason].join(" ").toLowerCase();
    return searchable.includes(query) && (entityFilter === "ALL" || log.entityType === entityFilter);
  });

  const exportCsv = () => {
    const rows = [["Timestamp", "Actor", "Action", "Entity Type", "Entity ID", "Reason"], ...filtered.map((log) => [log.timestamp, log.performedBy, log.action, log.entityType, log.entityId, log.reason || ""])];
    const csv = rows.map((row) => row.map((value) => `"${String(value ?? "").replace(/"/g, '""')}"`).join(",")).join("\n");
    const url = URL.createObjectURL(new Blob(["\uFEFF", csv], { type: "text/csv;charset=utf-8;" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "stockflow-audit-logs.csv";
    link.click();
    URL.revokeObjectURL(url);
  };

  return <div className="mx-auto max-w-[1500px] space-y-6">
    <div><div className="flex items-center gap-2 text-xs text-slate-400"><span>Administration</span><span>/</span><span className="text-emerald-700 dark:text-emerald-400">Audit Logs</span></div><h1 className="mt-2 text-2xl font-bold text-slate-800 dark:text-white">Audit Logs</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Read-only history of recorded changes and inventory operations.</p></div>
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
      <div className="flex flex-col gap-3 border-b border-slate-100 p-4 dark:border-slate-800 lg:flex-row lg:items-center lg:justify-between"><div className="relative w-full lg:max-w-md"><Search size={17} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search actor, action, record or reason..." className="w-full rounded-lg border border-slate-200 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white" /></div><div className="flex flex-wrap items-center gap-2"><select value={entityFilter} onChange={(event) => setEntityFilter(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"><option value="ALL">All record types</option>{entities.map((entity) => <option key={entity} value={entity}>{entity.replaceAll("_", " ")}</option>)}</select><button disabled={!filtered.length} onClick={exportCsv} className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2.5 text-sm text-slate-600 hover:bg-slate-50 disabled:opacity-40 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"><Download size={16} />Export CSV</button></div></div>
      <div className="flex items-center justify-between px-5 py-3 text-sm text-slate-400"><span>{filtered.length} recorded events</span><span className="inline-flex items-center gap-1"><FileClock size={15} />Read only</span></div>
      <div className="overflow-x-auto"><table className="w-full min-w-[850px] text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800 dark:text-slate-400"><tr><th className="px-5 py-4">Time</th><th className="px-5 py-4">User</th><th className="px-5 py-4">Action</th><th className="px-5 py-4">Record</th><th className="px-5 py-4">Reason / Summary</th><th className="px-5 py-4 text-right">Details</th></tr></thead><tbody className="divide-y divide-slate-100 dark:divide-slate-800">{filtered.length === 0 ? <tr><td colSpan="6" className="px-5 py-12 text-center text-slate-400">No audit entries found.</td></tr> : filtered.map((log) => <AuditRow key={log.id} log={log} expanded={expandedId === log.id} onToggle={() => setExpandedId(expandedId === log.id ? null : log.id)} />)}</tbody></table></div>
    </section>
  </div>;
}

function AuditRow({ log, expanded, onToggle }) {
  return <>
    <tr className="hover:bg-slate-50 dark:hover:bg-slate-800/50"><td className="whitespace-nowrap px-5 py-4 text-slate-500">{new Date(log.timestamp).toLocaleString()}</td><td className="px-5 py-4 font-medium text-slate-700 dark:text-slate-200">{log.performedBy || "Unknown"}</td><td className="px-5 py-4"><span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700">{log.action}</span></td><td className="px-5 py-4"><p className="font-medium text-slate-800 dark:text-white">{log.entityType?.replaceAll("_", " ")}</p><p className="text-xs text-slate-500">{log.entityId}</p></td><td className="max-w-[300px] truncate px-5 py-4 text-slate-500" title={log.reason}>{log.reason || "—"}</td><td className="px-5 py-4 text-right"><button onClick={onToggle} title="View event details" className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-emerald-700 dark:hover:bg-slate-700"><Eye size={17} /></button></td></tr>
    {expanded && <tr><td colSpan="6" className="bg-slate-50 px-5 py-4 dark:bg-slate-800/50"><p className="text-xs text-slate-500">Event ID: {log.id}</p>{log.beforeAfter && <pre className="mt-3 overflow-x-auto rounded-lg bg-white p-3 text-xs text-slate-600 dark:bg-slate-900 dark:text-slate-300">{JSON.stringify(log.beforeAfter, null, 2)}</pre>}</td></tr>}
  </>;
}

export default AuditLogs;
