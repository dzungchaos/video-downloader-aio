export const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

export type MediaType = "video" | "audio";

export interface JobItem {
  url: string;
  status: "pending" | "downloading" | "done" | "error";
  title: string | null;
  error: string | null;
  percent: number;
  resolved_target: number | null;
  best_available: number | null;
}

export interface JobStatus {
  id: string;
  status: "pending" | "processing" | "done" | "error";
  media_type: MediaType;
  quality: string;
  result_is_zip: boolean;
  result_filename: string | null;
  items: JobItem[];
}

function authHeaders(accessCode: string): HeadersInit {
  return accessCode ? { "X-Access-Code": accessCode } : {};
}

export async function fetchQualities(): Promise<{ video: string[]; audio: string[] }> {
  const res = await fetch(`${API_BASE}/api/qualities`);
  if (!res.ok) throw new Error("Không lấy được danh sách chất lượng từ server");
  return res.json();
}

export async function createJob(
  urls: string[],
  mediaType: MediaType,
  quality: string,
  accessCode: string
): Promise<string> {
  const res = await fetch(`${API_BASE}/api/jobs`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders(accessCode) },
    body: JSON.stringify({ urls, media_type: mediaType, quality }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Tạo job thất bại (${res.status})`);
  }
  const data = await res.json();
  return data.job_id as string;
}

export async function getJob(jobId: string, accessCode: string): Promise<JobStatus> {
  const res = await fetch(`${API_BASE}/api/jobs/${jobId}`, {
    headers: authHeaders(accessCode),
  });
  if (!res.ok) throw new Error(`Không lấy được trạng thái job (${res.status})`);
  return res.json();
}

export async function downloadJobFile(jobId: string, filename: string, accessCode: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/jobs/${jobId}/download`, {
    headers: authHeaders(accessCode),
  });
  if (!res.ok) throw new Error(`Tải file thất bại (${res.status})`);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
