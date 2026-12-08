import { StickyNote } from "lucide-react";

/** What the warehouse staff recorded on a count: who counted and their note. */
export default function CountEvidence({ count }) {
  const submitted = count.completed_at ? ` · submitted ${new Date(count.completed_at).toLocaleString()}` : "";
  return <div className="space-y-2 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
    <p className="text-xs text-slate-500 dark:text-slate-400">{count.code} · counted by <span className="font-semibold text-slate-700 dark:text-slate-200">{count.created_by_name}</span> on {count.count_date}{submitted}</p>
    <h4 className="flex items-center gap-2 text-sm font-semibold text-slate-700 dark:text-slate-200"><StickyNote size={16} />Staff Note</h4>
    {count.note ? <p className="whitespace-pre-wrap rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700 dark:bg-slate-800 dark:text-slate-200">{count.note}</p> : <p className="text-sm italic text-slate-400">No note.</p>}
  </div>;
}
