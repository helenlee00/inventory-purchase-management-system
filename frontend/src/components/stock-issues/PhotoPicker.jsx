import { useState } from "react";
import { Camera, Loader2 } from "lucide-react";
import { PHOTO_TYPES } from "./photoLimits";

/** Optional caption + "Add Photos" button. onPick(files, caption) gets the picked files. */
export default function PhotoPicker({ busy = false, full = false, onPick }) {
  const [caption, setCaption] = useState("");
  const pick = (event) => {
    const files = Array.from(event.target.files || []);
    event.target.value = ""; // picking the same file again fires onChange again
    if (!files.length) return;
    onPick(files, caption.trim() || null);
    setCaption("");
  };
  return <div className="flex flex-wrap items-center gap-2">
    <input value={caption} maxLength={200} onChange={(event) => setCaption(event.target.value)} placeholder="Caption (optional), e.g. Dented cans" aria-label="Photo caption" className="w-56 rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white" />
    <label className={`inline-flex cursor-pointer items-center gap-2 rounded-lg border border-emerald-700 px-3 py-2.5 text-sm font-semibold text-emerald-700 hover:bg-emerald-50 dark:hover:bg-emerald-900/20 ${busy || full ? "pointer-events-none opacity-40" : ""}`}>
      {busy ? <Loader2 size={16} className="animate-spin" /> : <Camera size={16} />}{busy ? "Uploading…" : "Add Photos"}
      <input type="file" accept={PHOTO_TYPES.join(",")} multiple disabled={busy || full} onChange={pick} className="sr-only" />
    </label>
  </div>;
}
