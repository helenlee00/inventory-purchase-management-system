import { useState } from "react";
import { Camera } from "lucide-react";
import EvidencePhotos from "./EvidencePhotos";
import PhotoPicker from "./PhotoPicker";
import { checkPhotoFiles, MAX_PHOTOS, PHOTO_REQUIRED_TYPES } from "./photoLimits";
import { getApiErrorMessage } from "../../services/api";
import { deleteIssueAttachment, uploadIssueAttachment } from "../../services/operationsApi";

/** Photos of a saved issue (details row). Staff add or remove them while it is a draft. */
export default function IssuePhotos({ issue, canEdit, onChanged }) {
  const photos = issue.attachments || [];
  const editable = canEdit && issue.status === "DRAFT";
  const required = PHOTO_REQUIRED_TYPES.includes(issue.issue_type);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  const add = async (files, caption) => {
    const problem = checkPhotoFiles(files, photos.length);
    if (problem) return setError(problem);
    setError("");
    setUploading(true);
    try {
      for (const file of files) await uploadIssueAttachment(issue.id, file, caption);
    } catch (uploadError) {
      setError(getApiErrorMessage(uploadError, "Unable to upload the photo."));
    } finally {
      setUploading(false);
      onChanged();
    }
  };

  const remove = async (photo) => {
    if (!window.confirm(`Remove photo ${photo.file_name}?`)) return;
    try {
      await deleteIssueAttachment(issue.id, photo.id);
      onChanged();
    } catch (removeError) {
      setError(getApiErrorMessage(removeError, "Unable to remove the photo."));
    }
  };

  const hint = issue.status !== "DRAFT"
    ? "Photos cannot be changed after the issue is confirmed or cancelled."
    : `${required ? "Required before this damaged/expired issue can be confirmed." : "Optional."} PNG, JPEG or WebP, up to 5 MB each, at most ${MAX_PHOTOS}.`;

  return <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-900">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><h4 className="flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-white"><Camera size={16} />Evidence Photos ({photos.length})</h4><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{hint}</p></div>
      {editable && <PhotoPicker busy={uploading} full={photos.length >= MAX_PHOTOS} onPick={add} />}
    </div>
    <EvidencePhotos issueId={issue.id} photos={photos} onRemove={editable ? remove : undefined} emptyText={required && issue.status === "DRAFT" ? "No photos yet: add at least one before confirming." : "No photos attached."} />
    {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
  </div>;
}
