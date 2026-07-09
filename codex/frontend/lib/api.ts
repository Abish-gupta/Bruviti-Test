export type DocumentStatus = "uploaded" | "processing" | "ready" | "failed";
export type JobStatus = "queued" | "running" | "completed" | "failed";

export type StudioDocument = {
  id: string;
  filename: string;
  status: DocumentStatus;
};

export type StudioJob = {
  id: string;
  doc_id: string;
  kind: "process";
  status: JobStatus;
  progress: number;
  message?: string | null;
};

const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${apiBase}${path}`, init);
  if (!response.ok) throw new Error(`API ${response.status}: ${response.statusText}`);
  return response.json() as Promise<T>;
}

export const studioApi = {
  listDocuments: () => request<{ documents: StudioDocument[] }>("/api/documents"),
  uploadDocuments: (files: FileList) => {
    const form = new FormData();
    Array.from(files).forEach((file) => form.append("files", file));
    return request<{ documents: StudioDocument[] }>("/api/documents", { method: "POST", body: form });
  },
  processDocument: (documentId: string) =>
    request<{ job: StudioJob }>(`/api/documents/${documentId}/process`, { method: "POST" }),
  getJob: (jobId: string) => request<{ job: StudioJob }>(`/api/jobs/${jobId}`),
};
