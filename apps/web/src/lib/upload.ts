/** Client-side upload checks that mirror the API, so a bad file fails before it is sent. */

export const MAX_BYTES = 200 * 1024 * 1024;
export const EXTENSIONS = [".mp4", ".mov", ".webm", ".m4v", ".mkv"] as const;
export const ACCEPT = "video/mp4,video/quicktime,video/webm,video/x-m4v,video/x-matroska,.mp4,.mov,.webm,.m4v,.mkv";

export function checkFile(name: string, size: number): string | null {
  const dot = name.lastIndexOf(".");
  const ext = dot >= 0 ? name.slice(dot).toLowerCase() : "";
  if (!(EXTENSIONS as readonly string[]).includes(ext)) {
    return "Hook Lab reads MP4, MOV, WEBM, M4V or MKV files.";
  }
  if (size <= 0) return "This file is empty.";
  if (size > MAX_BYTES) return "Files can be up to 200 MB. Trim the video or export it at a lower bitrate.";
  return null;
}

export function uploadError(status: number, detail: string | null): string {
  if (status === 413) return "That file is over 200 MB. Trim the video or export it at a lower bitrate.";
  if (status === 415) return "That doesn't look like a video file. Use MP4, MOV, WEBM, M4V or MKV.";
  if (status === 401) return "Your session ended. Log in again to upload.";
  if (detail) return detail;
  return "The upload failed. Check your connection and try again.";
}
