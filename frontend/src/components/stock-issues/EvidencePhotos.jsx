import { useEffect, useState } from "react";
import { ImageOff, Loader2, Trash2, X } from "lucide-react";
import { getIssueAttachmentBlob } from "../../services/operationsApi";

const formatSize = (bytes) => (bytes >= 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`);

/** Load a stored photo with the user's token and give back a temporary URL for <img>. */
function usePhotoUrl(issueId, photoId) {
  const [state, setState] = useState({ url: null, failed: false });
  useEffect(() => {
    let alive = true;
    let objectUrl = null;
    getIssueAttachmentBlob(issueId, photoId)
      .then((blob) => {
        if (!alive) return;
        objectUrl = URL.createObjectURL(blob);
        setState({ url: objectUrl, failed: false });
      })
      .catch(() => alive && setState({ url: null, failed: true }));
    return () => {
      alive = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [issueId, photoId]);
  return state;
}

function PhotoTile({ url, failed, label, detail, badge, onOpen, onRemove }) {
  return <figure className="group relative overflow-hidden rounded-lg border border-slate-200 bg-slate-50 dark:border-slate-700 dark:bg-slate-800">
    <button type="button" disabled={!url} onClick={() => onOpen(url, label)} title={detail} className="flex aspect-[4/3] w-full items-center justify-center">
      {url ? <img src={url} alt={label} className="h-full w-full object-cover" /> : failed ? <ImageOff size={22} className="text-slate-400" /> : <Loader2 size={20} className="animate-spin text-slate-400" />}
    </button>
    <figcaption className="truncate px-2 py-1.5 text-xs text-slate-600 dark:text-slate-300" title={label}>{label}</figcaption>
    {badge && <span className="absolute left-1.5 top-1.5 rounded bg-amber-500 px-1.5 py-0.5 text-[10px] font-semibold text-white">{badge}</span>}
    {onRemove && <button type="button" onClick={onRemove} aria-label={`Remove ${label}`} className="absolute right-1.5 top-1.5 rounded-md bg-white/90 p-1 text-red-600 shadow hover:bg-white dark:bg-slate-900/90"><Trash2 size={14} /></button>}
  </figure>;
}

function StoredPhoto({ issueId, photo, onOpen, onRemove }) {
  const { url, failed } = usePhotoUrl(issueId, photo.id);
  const detail = `${photo.file_name} · ${formatSize(photo.size_bytes)} · uploaded by ${photo.uploaded_by_name} · ${new Date(photo.created_at).toLocaleString()}`;
  return <PhotoTile url={url} failed={failed} label={photo.caption || photo.file_name} detail={detail} onOpen={onOpen} onRemove={onRemove && (() => onRemove(photo))} />;
}

function PhotoViewer({ url, label, onClose }) {
  useEffect(() => {
    const onKey = (event) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return <div className="fixed inset-0 z-[60] flex flex-col items-center justify-center gap-3 bg-slate-950/85 p-6" onMouseDown={(event) => { event.stopPropagation(); onClose(); }}>
    <button type="button" aria-label="Close photo" className="absolute right-4 top-4 rounded-lg p-2 text-white hover:bg-white/10"><X size={22} /></button>
    <img src={url} alt={label} className="max-h-[80vh] max-w-full rounded-lg object-contain" />
    <p className="text-sm text-white">{label}</p>
  </div>;
}

/**
 * Evidence photos of one stock issue.
 * - photos: stored photos (from the API). onRemove(photo) shows a delete button.
 * - queued: files picked but not uploaded yet ({ key, file, caption, url }). onRemoveQueued(item).
 */
export default function EvidencePhotos({ issueId, photos = [], queued = [], onRemove, onRemoveQueued, emptyText = "No photos attached." }) {
  const [viewing, setViewing] = useState(null);
  const open = (url, label) => setViewing({ url, label });
  if (!photos.length && !queued.length) return <p className="text-sm text-slate-500 dark:text-slate-400">{emptyText}</p>;
  return <>
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-5">
      {photos.map((photo) => <StoredPhoto key={photo.id} issueId={issueId} photo={photo} onOpen={open} onRemove={onRemove} />)}
      {queued.map((item) => <PhotoTile key={item.key} url={item.url} label={item.caption || item.file.name} detail={`${item.file.name} · ${formatSize(item.file.size)} · uploaded when the issue is saved`} badge="Not uploaded" onOpen={open} onRemove={onRemoveQueued && (() => onRemoveQueued(item))} />)}
    </div>
    {viewing && <PhotoViewer url={viewing.url} label={viewing.label} onClose={() => setViewing(null)} />}
  </>;
}
