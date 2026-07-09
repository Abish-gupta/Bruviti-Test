"use client";

import { useState } from "react";
import { studioApi, type StudioDocument, type StudioJob } from "@/lib/api";

const demoDocuments: StudioDocument[] = [
  { id: "doc_demo_01", filename: "lease-redlines.pdf", status: "ready" },
  { id: "doc_demo_02", filename: "clinical-study-notes.pdf", status: "processing" },
  { id: "doc_demo_03", filename: "board-packet-q2.pdf", status: "uploaded" },
];

const demoJob: StudioJob = {
  id: "job_demo_01",
  doc_id: "doc_demo_02",
  kind: "process",
  status: "running",
  progress: 0.64,
  message: "Reading tables and citations",
};

const artifactTabs = ["Summary", "Podcast", "Quiz", "Study guide"];
const clientMethods = Object.keys(studioApi).join(" · ");

function StatusPill({ status }: { status: StudioDocument["status"] | StudioJob["status"] }) {
  return (
    <span className="rounded-full border border-ink/15 bg-white/55 px-2.5 py-1 text-[11px] font-semibold uppercase tracking-[0.18em] text-blueprint">
      {status}
    </span>
  );
}

export default function Home() {
  const [documents, setDocuments] = useState(demoDocuments);
  const [job, setJob] = useState<StudioJob>(demoJob);
  const [notice, setNotice] = useState("Demo data shown until the backend is running.");

  async function upload(files: FileList | null) {
    if (!files?.length) return;
    try {
      setNotice("Uploading PDFs…");
      const result = await studioApi.uploadDocuments(files);
      setDocuments(result.documents);
      setNotice("Upload complete.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Upload failed.");
    }
  }

  async function process(documentId: string) {
    try {
      setNotice("Queued processing job.");
      const result = await studioApi.processDocument(documentId);
      setJob(result.job);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Processing failed.");
    }
  }

  return (
    <main className="min-h-screen px-4 py-5 font-sans sm:px-6 lg:px-8">
      <section className="mx-auto grid max-w-7xl gap-4 lg:grid-cols-[1.1fr_0.9fr]">
        <div className="rounded-[2rem] border border-ink/10 bg-vellum/80 p-6 shadow-studio backdrop-blur md:p-8">
          <div className="mb-8 flex items-start justify-between gap-4">
            <div>
              <p className="font-mono text-xs uppercase tracking-[0.28em] text-marker">Document Intelligence Studio</p>
              <h1 className="mt-4 max-w-3xl font-display text-5xl leading-[0.95] tracking-[-0.05em] text-ink md:text-7xl">
                A workbench for PDFs that still shows its evidence.
              </h1>
            </div>
            <div className="hidden rounded-full bg-ink px-4 py-2 font-mono text-xs text-vellum md:block">alpha</div>
          </div>

          <div className="grid gap-4 xl:grid-cols-[0.95fr_1.05fr]">
            <label className="group flex min-h-72 cursor-pointer flex-col justify-between rounded-[1.5rem] border-2 border-dashed border-blueprint/35 bg-white/50 p-5 transition hover:-translate-y-0.5 hover:border-marker focus-within:ring-4 focus-within:ring-marker/20">
              <input className="sr-only" type="file" accept="application/pdf" multiple onChange={(event) => upload(event.currentTarget.files)} />
              <span>
                <span className="font-mono text-xs uppercase tracking-[0.22em] text-graphite">Upload panel</span>
                <span className="mt-5 block font-display text-3xl leading-none tracking-[-0.04em]">Drop PDFs into the intake tray.</span>
              </span>
              <span className="rounded-full bg-marker px-4 py-3 text-center text-sm font-bold text-white shadow-lg shadow-marker/20 transition group-hover:bg-ink">
                Choose PDFs
              </span>
            </label>

            <div className="rounded-[1.5rem] bg-ink p-5 text-vellum">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="font-display text-2xl tracking-[-0.03em]">Documents</h2>
                <span className="font-mono text-xs text-vellum/60">placeholder list</span>
              </div>
              <div className="space-y-3">
                {documents.map((document) => (
                  <article key={document.id} className="rounded-2xl border border-white/10 bg-white/10 p-4">
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <h3 className="font-semibold">{document.filename}</h3>
                        <p className="mt-1 font-mono text-xs text-vellum/55">{document.id}</p>
                      </div>
                      <div className="flex flex-col items-end gap-2">
                        <StatusPill status={document.status} />
                        <button className="font-mono text-[11px] uppercase tracking-[0.18em] text-marker hover:text-vellum focus:outline-none focus:ring-2 focus:ring-marker" onClick={() => process(document.id)}>
                          Process
                        </button>
                      </div>
                    </div>
                  </article>
                ))}
              </div>
              <p className="mt-4 font-mono text-xs text-vellum/55">{notice}</p>
            </div>
          </div>
        </div>

        <aside className="grid gap-4">
          <section className="rounded-[2rem] border border-ink/10 bg-white/60 p-5 shadow-studio backdrop-blur">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-display text-3xl tracking-[-0.04em]">Processing</h2>
              <StatusPill status={job.status} />
            </div>
            <p className="text-sm text-graphite">{job.message}</p>
            <div className="mt-5 h-3 rounded-full bg-glass">
              <div className="h-3 rounded-full bg-marker" style={{ width: `${job.progress * 100}%` }} />
            </div>
            <p className="mt-3 font-mono text-xs text-graphite">{Math.round(job.progress * 100)}% · {job.id}</p>
          </section>

          <section className="rounded-[2rem] border border-ink/10 bg-white/60 p-5 shadow-studio backdrop-blur">
            <h2 className="font-display text-3xl tracking-[-0.04em]">Artifacts</h2>
            <div className="mt-4 flex flex-wrap gap-2">
              {artifactTabs.map((tab) => (
                <button key={tab} className="rounded-full border border-ink/15 px-4 py-2 text-sm font-semibold hover:border-marker hover:text-marker focus:outline-none focus:ring-4 focus:ring-marker/20">
                  {tab}
                </button>
              ))}
            </div>
            <div className="mt-5 rounded-2xl bg-vellum p-4 text-sm text-graphite">Generated artifacts will appear here after processing.</div>
          </section>

          <section className="rounded-[2rem] border border-ink/10 bg-blueprint p-5 text-vellum shadow-studio">
            <h2 className="font-display text-3xl tracking-[-0.04em]">Ask with citations</h2>
            <div className="mt-4 rounded-2xl bg-white/10 p-4">
              <p className="text-sm text-vellum/75">Question rail placeholder</p>
              <p className="mt-3 font-mono text-xs text-vellum/55">Client methods: {clientMethods}</p>
            </div>
          </section>
        </aside>
      </section>
    </main>
  );
}
