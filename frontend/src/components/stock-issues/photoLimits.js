// Same rules as the backend (stock_issues/service.py); the backend has the last word.
export const PHOTO_TYPES = ["image/png", "image/jpeg", "image/webp"];
export const MAX_PHOTO_BYTES = 5 * 1024 * 1024;
export const MAX_PHOTOS = 10;
// Every non-sale issue needs evidence before it can be submitted for approval.
export const PHOTO_REQUIRED_TYPES = ["DAMAGED_EXPIRED", "INTERNAL_USE", "OTHER"];

/** The first problem with the picked files, or "" when they can be uploaded. */
export function checkPhotoFiles(files, alreadyAttached) {
  const wrongType = files.find((file) => file.type && !PHOTO_TYPES.includes(file.type)); // unknown type: the server checks the bytes
  if (wrongType) return `${wrongType.name}: only PNG, JPEG or WebP photos.`;
  const tooBig = files.find((file) => file.size > MAX_PHOTO_BYTES);
  if (tooBig) return `${tooBig.name} is larger than 5 MB.`;
  if (alreadyAttached + files.length > MAX_PHOTOS) return `An issue can have at most ${MAX_PHOTOS} photos.`;
  return "";
}

/** A non-sale draft without a photo cannot be submitted for approval yet. */
export const needsPhoto = (issue) => issue.status === "DRAFT" && PHOTO_REQUIRED_TYPES.includes(issue.issue_type) && !issue.attachments?.length;
