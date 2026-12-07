import { Camera, StickyNote } from "lucide-react";
import EvidencePhotos from "../stock-counts/EvidencePhotos";

/** What the warehouse staff recorded on a count: who counted, their note and their photos. */
export default function CountEvidence({ count }) {
  const photos = count.attachments || [];
  const submitted = count.completed_at ? ` · submitted ${new Date(count.completed_at).toLocaleString()}` : "";
  return <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
    <p className="text-xs text-slate-500 dark:text-slate-400">Staff evidence for {count.code} · counted by <span className="font-semibold text-slate-700 dark:text-slate-200">{count.created_by_name}</span> on {count.count_date}{submitted}</p>
    <div>
      <h4 className="flex items-center gap-2 text-sm font-semibold text-slate-700 dark:text-slate-200"><StickyNote size={16} />Staff Note</h4>
      {count.note ? <p className="mt-1.5 whitespace-pre-wrap rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700 dark:bg-slate-800 dark:text-slate-200">{count.note}</p> : <p className="mt-1.5 text-sm italic text-slate-400">No note.</p>}
    </div>
    <div>
      <h4 className="flex items-center gap-2 text-sm font-semibold text-slate-700 dark:text-slate-200"><Camera size={16} />Evidence Photos ({photos.length})</h4>
      <div className="mt-2"><EvidencePhotos key={count.id} countId={count.id} photos={photos} emptyText="No photos were attached to this count." /></div>
    </div>
  </div>;
}