export type DocumentStatus = "uploaded" | "processing" | "ready" | "failed";
export type JobStatus = "queued" | "running" | "completed" | "failed";
export type ArtifactKind = "summary" | "quiz" | "script" | "audio";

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

export type StudioArtifact = Record<string, unknown>;

export type QACitation = {
  n: number;
  doc_id: string;
  doc_name: string;
  page?: number;
  pages?: number[];
  page_label?: string;
  text: string;
  score?: number;
};

export type QAResult = {
  question: string;
  answer: string;
  grounded: boolean;
  citations: QACitation[];
  retrieved: QACitation[];
};

const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${apiBase}${path}`, init);
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
    }
    throw new Error(`API ${response.status}: ${detail}`);
  }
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
  createArtifact: (documentId: string, kind: ArtifactKind) =>
    request<{ artifact: StudioArtifact }>(`/api/artifacts/${documentId}/${kind}`, { method: "POST" }),
  getArtifact: (documentId: string, kind: ArtifactKind) =>
    request<{ artifact: StudioArtifact }>(`/api/artifacts/${documentId}/${kind}`),
  downloadArtifact: (documentId: string, kind: ArtifactKind) =>
    `${apiBase}/api/artifacts/${documentId}/${kind}/download`,
  askQuestion: (question: string, docIds: string[]) =>
    request<QAResult>("/api/qa", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, doc_ids: docIds }),
    }),
};
