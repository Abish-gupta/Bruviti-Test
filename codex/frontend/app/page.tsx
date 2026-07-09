"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import { studioApi, type ArtifactKind, type QAResult, type StudioArtifact, type StudioDocument, type StudioJob } from "@/lib/api";

const artifactTabs: Array<{ label: string; kind: ArtifactKind }> = [
  { label: "Summary", kind: "summary" },
  { label: "Quiz", kind: "quiz" },
  { label: "Script", kind: "script" },
  { label: "Audio", kind: "audio" },
];

function StatusPill({ status }: { status: StudioDocument["status"] | StudioJob["status"] }) {
  const tone =
    status === "ready" || status === "completed"
      ? "border-emerald-200 bg-emerald-50 text-emerald-700"
      : status === "failed"
        ? "border-rose-200 bg-rose-50 text-rose-700"
        : status === "processing" || status === "running" || status === "queued"
          ? "border-amber-200 bg-amber-50 text-amber-700"
          : "border-slate-200 bg-slate-50 text-slate-600";

  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-1 text-[11px] font-bold uppercase tracking-[0.16em] ${tone}`}>
      {status}
    </span>
  );
}

function SectionLabel({ children, inverse = false }: { children: string; inverse?: boolean }) {
  return (
    <p className={`font-mono text-[11px] font-semibold uppercase tracking-[0.24em] ${inverse ? "text-vellum/60" : "text-graphite"}`}>
      {children}
    </p>
  );
}

function renderArtifact(artifact: StudioArtifact | null) {
  if (!artifact) return <p className="text-sm text-graphite">No artifact loaded yet.</p>;

  if ("executive_summary" in artifact) {
    const concepts = Array.isArray(artifact.key_concepts) ? artifact.key_concepts : [];
    const takeaways = Array.isArray(artifact.takeaways) ? artifact.takeaways : [];

    return (
      <div className="space-y-4 text-sm text-graphite">
        <section>
          <h3 className="font-mono text-xs uppercase tracking-[0.18em] text-marker">Executive Summary</h3>
          <p className="mt-2 leading-6">{String(artifact.executive_summary ?? "")}</p>
        </section>
        <section>
          <h3 className="font-mono text-xs uppercase tracking-[0.18em] text-marker">Key Concepts</h3>
          <div className="mt-2 space-y-2">
            {concepts.map((concept, index) => {
              const item = concept as Record<string, unknown>;
              return (
                <div key={`${String(item.term ?? "concept")}-${index}`} className="rounded-xl bg-white/70 p-3">
                  <p className="font-semibold text-ink">{String(item.term ?? `Concept ${index + 1}`)}</p>
                  <p className="mt-1 leading-5">{String(item.explanation ?? "")}</p>
                </div>
              );
            })}
          </div>
        </section>
        <section>
          <h3 className="font-mono text-xs uppercase tracking-[0.18em] text-marker">Important Takeaways</h3>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {takeaways.map((takeaway, index) => <li key={index}>{String(takeaway)}</li>)}
          </ul>
        </section>
      </div>
    );
  }

  if ("questions" in artifact && Array.isArray(artifact.questions)) {
    return (
      <div className="space-y-3 text-sm text-graphite">
        {artifact.questions.map((question, index) => {
          const item = question as Record<string, unknown>;
          const options = Array.isArray(item.options) ? item.options : [];
          const answerIndex = Number(item.answer_index ?? -1);
          return (
            <section key={index} className="rounded-xl bg-white/70 p-3">
              <h3 className="font-semibold text-ink">{index + 1}. {String(item.question ?? "")}</h3>
              <ul className="mt-2 space-y-1">
                {options.map((option, optionIndex) => (
                  <li key={optionIndex} className={optionIndex === answerIndex ? "font-semibold text-marker" : ""}>
                    {String.fromCharCode(65 + optionIndex)}. {String(option)}
                  </li>
                ))}
              </ul>
              <p className="mt-2 text-xs leading-5">{String(item.explanation ?? "")}</p>
            </section>
          );
        })}
      </div>
    );
  }

  if ("turns" in artifact && Array.isArray(artifact.turns)) {
    return (
      <div className="space-y-3 text-sm text-graphite">
        <h3 className="font-semibold text-ink">{String(artifact.title ?? "Podcast Script")}</h3>
        {artifact.turns.map((turn, index) => {
          const item = turn as Record<string, unknown>;
          return (
            <p key={index} className="rounded-xl bg-white/70 p-3 leading-6">
              <span className="font-semibold text-marker">{String(item.speaker ?? "Speaker")}:</span> {String(item.text ?? "")}
            </p>
          );
        })}
      </div>
    );
  }

  if (artifact.kind === "audio") {
    return (
      <div className="space-y-2 text-sm text-graphite">
        <h3 className="font-mono text-xs uppercase tracking-[0.18em] text-marker">Audio Ready</h3>
        <p className="leading-6">Your audio file is ready. Use the Download button above to save it.</p>
        <p className="font-mono text-xs text-graphite/75">
          {String(artifact.filename ?? "audio.wav")} · {String(artifact.content_type ?? "audio/wav")} · {Number(artifact.bytes ?? 0).toLocaleString()} bytes
        </p>
      </div>
    );
  }

  return <pre className="whitespace-pre-wrap text-xs text-graphite">{JSON.stringify(artifact, null, 2)}</pre>;
}

export default function Home() {
  const [documents, setDocuments] = useState<StudioDocument[]>([]);
  const [selectedDocumentId, setSelectedDocumentId] = useState("");
  const [job, setJob] = useState<StudioJob | null>(null);
  const [notice, setNotice] = useState("Loading documents from the backend…");
  const [activeArtifact, setActiveArtifact] = useState<ArtifactKind>("summary");
  const [artifacts, setArtifacts] = useState<Partial<Record<ArtifactKind, StudioArtifact>>>({});
  const [artifactNotice, setArtifactNotice] = useState("Select a ready document, then generate an artifact.");
  const [artifactLoading, setArtifactLoading] = useState(false);
  const [question, setQuestion] = useState("");
  const [qaResult, setQaResult] = useState<QAResult | null>(null);
  const [qaLoading, setQaLoading] = useState(false);
  const pollTimeouts = useRef<Record<string, ReturnType<typeof setTimeout>>>({});
  const initialAutoProcessStarted = useRef(false);

  const selectedDocument = documents.find((document) => document.id === selectedDocumentId) ?? null;
  const currentArtifact = artifacts[activeArtifact] ?? null;

  useEffect(() => {
    let isMounted = true;

    studioApi
      .listDocuments()
      .then((result) => {
        if (!isMounted) return;
        setDocuments(result.documents);
        setSelectedDocumentId((current) => current || result.documents[0]?.id || "");
        setNotice(result.documents.length ? "Documents loaded." : "Upload PDFs to begin.");
        const uploadedDocument = result.documents.find((document) => document.status === "uploaded");
        if (uploadedDocument && !initialAutoProcessStarted.current) {
          initialAutoProcessStarted.current = true;
          setNotice("Found an uploaded PDF. Processing started.");
          void process(uploadedDocument.id, { autoSummary: true });
        } else if (result.documents[0]?.status === "ready") {
          void loadArtifact("summary", result.documents[0].id);
        }
      })
      .catch((error) => {
        if (!isMounted) return;
        setNotice(error instanceof Error ? error.message : "Could not load documents.");
      });

    return () => {
      isMounted = false;
      Object.values(pollTimeouts.current).forEach(clearTimeout);
      pollTimeouts.current = {};
    };
  }, []);

  async function refreshDocuments() {
    const result = await studioApi.listDocuments();
    setDocuments(result.documents);
    setSelectedDocumentId((current) => current || result.documents[0]?.id || "");
    return result.documents;
  }

  function pollJob(jobId: string, options: { autoSummary?: boolean } = {}) {
    if (pollTimeouts.current[jobId]) clearTimeout(pollTimeouts.current[jobId]);

    pollTimeouts.current[jobId] = setTimeout(async () => {
      try {
        const result = await studioApi.getJob(jobId);
        setJob(result.job);

        if (result.job.status === "completed") {
          delete pollTimeouts.current[jobId];
          setNotice("Processing completed.");
          const refreshed = await refreshDocuments();
          if (options.autoSummary) {
            const readyDocument = refreshed.find((document) => document.id === result.job.doc_id);
            if (readyDocument?.status === "ready") {
              await generateArtifact("summary", readyDocument.id);
            }
          }
          return;
        }

        if (result.job.status === "failed") {
          delete pollTimeouts.current[jobId];
          setNotice(result.job.message ?? "Processing failed.");
          await refreshDocuments();
          return;
        }

        pollJob(jobId, options);
      } catch (error) {
        delete pollTimeouts.current[jobId];
        setNotice(error instanceof Error ? error.message : "Could not poll processing job.");
      }
    }, 1200);
  }

  async function upload(files: FileList | null) {
    if (!files?.length) return;
    try {
      setNotice("Uploading PDFs…");
      const result = await studioApi.uploadDocuments(files);
      setDocuments(result.documents);
      const firstDocumentId = result.documents[0]?.id || "";
      setSelectedDocumentId(firstDocumentId);
      setArtifacts({});
      setQaResult(null);
      setNotice(firstDocumentId ? "Upload complete. Processing started." : "Upload complete.");
      await Promise.all(result.documents.map((document, index) => process(document.id, { autoSummary: index === 0, select: index === 0 })));
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Upload failed.");
    }
  }

  async function process(documentId: string, options: { autoSummary?: boolean; select?: boolean } = {}) {
    try {
      if (options.select !== false) setSelectedDocumentId(documentId);
      setNotice("Queued processing job.");
      const result = await studioApi.processDocument(documentId);
      setJob(result.job);
      pollJob(result.job.id, options);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Processing failed.");
    }
  }

  function selectDocument(documentId: string) {
    setSelectedDocumentId(documentId);
    setArtifacts({});
    setQaResult(null);
    setArtifactNotice("Generate or load an artifact for the selected document.");
  }

  async function loadArtifact(kind: ArtifactKind, documentId = selectedDocumentId) {
    setActiveArtifact(kind);
    if (!documentId || artifacts[kind]) return;

    try {
      setArtifactLoading(true);
      setArtifactNotice(`Loading ${kind}…`);
      const result = await studioApi.getArtifact(documentId, kind);
      setArtifacts((current) => ({ ...current, [kind]: result.artifact }));
      setArtifactNotice(`${kind} loaded.`);
    } catch {
      if (kind === "audio") {
        setArtifactNotice("No saved audio yet. Generate Audio after the document is ready; the script will be created automatically if needed.");
      } else {
        setArtifactNotice(`No saved ${kind} yet. Generate one when the document is ready.`);
      }
    } finally {
      setArtifactLoading(false);
    }
  }

  async function generateArtifact(kind: ArtifactKind, documentId = selectedDocumentId) {
    if (!documentId) {
      setArtifactNotice("Select a document first.");
      return;
    }

    try {
      setActiveArtifact(kind);
      setArtifactLoading(true);
      setArtifactNotice(kind === "audio" ? "Generating script if needed, then audio…" : `Generating ${kind}…`);
      const result = await studioApi.createArtifact(documentId, kind);
      setArtifacts((current) => ({ ...current, [kind]: result.artifact }));
      setArtifactNotice(`${kind} generated.`);
    } catch (error) {
      setArtifactNotice(error instanceof Error ? error.message : `Could not generate ${kind}.`);
    } finally {
      setArtifactLoading(false);
    }
  }

  async function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedDocumentId) {
      setQaResult(null);
      setNotice("Select a document before asking a question.");
      return;
    }

    try {
      setQaLoading(true);
      const result = await studioApi.askQuestion(question, [selectedDocumentId]);
      setQaResult(result);
    } catch (error) {
      setQaResult(null);
      setNotice(error instanceof Error ? error.message : "Question failed.");
    } finally {
      setQaLoading(false);
    }
  }

  const readyCount = documents.filter((document) => document.status === "ready").length;
  const progressPercent = Math.round((job?.progress ?? 0) * 100);
  const selectedDocumentLabel = selectedDocument?.filename ?? "No document selected";
  const canGenerateArtifacts = Boolean(selectedDocumentId && selectedDocument?.status === "ready");

  return (
    <main className="min-h-screen overflow-hidden px-4 py-6 font-sans text-ink sm:px-6 lg:px-8">
      <section className="mx-auto max-w-[92rem]">
        <header className="relative overflow-hidden rounded-[2rem] border border-white/70 bg-white/75 p-6 shadow-studio backdrop-blur md:p-8">
          <div className="pointer-events-none absolute -right-20 -top-20 h-56 w-56 rounded-full bg-marker/20 blur-3xl" />
          <div className="pointer-events-none absolute bottom-0 right-0 hidden h-full w-1/3 bg-[linear-gradient(135deg,rgba(41,76,105,0.08)_25%,transparent_25%,transparent_50%,rgba(41,76,105,0.08)_50%,rgba(41,76,105,0.08)_75%,transparent_75%,transparent)] bg-[length:18px_18px] md:block" />
          <div className="relative flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
            <div className="max-w-4xl">
              <SectionLabel>Document Intelligence Studio</SectionLabel>
              <h1 className="mt-4 max-w-4xl font-display text-4xl leading-[0.95] tracking-[-0.05em] text-ink sm:text-6xl lg:text-7xl">
                Turn dense PDFs into usable learning material.
              </h1>
              <p className="mt-5 max-w-2xl text-base leading-7 text-graphite">
                Upload a document, let the backend extract evidence, then generate summaries, quizzes, podcast scripts, audio, and cited answers from one focused workspace.
              </p>
            </div>
            <div className="grid grid-cols-3 gap-2 rounded-3xl border border-ink/10 bg-vellum/80 p-2 text-center shadow-sm sm:min-w-80">
              <div className="rounded-2xl bg-white px-3 py-4">
                <p className="font-display text-3xl leading-none">{documents.length}</p>
                <p className="mt-1 font-mono text-[10px] uppercase tracking-[0.18em] text-graphite">Docs</p>
              </div>
              <div className="rounded-2xl bg-white px-3 py-4">
                <p className="font-display text-3xl leading-none">{readyCount}</p>
                <p className="mt-1 font-mono text-[10px] uppercase tracking-[0.18em] text-graphite">Ready</p>
              </div>
              <div className="rounded-2xl bg-ink px-3 py-4 text-vellum">
                <p className="font-display text-3xl leading-none">{progressPercent}%</p>
                <p className="mt-1 font-mono text-[10px] uppercase tracking-[0.18em] text-vellum/65">Job</p>
              </div>
            </div>
          </div>
        </header>

        <div className="mt-5 grid gap-5 xl:grid-cols-[21rem_minmax(0,1fr)_24rem]">
          <aside className="space-y-5">
            <section className="rounded-[1.75rem] border border-ink/10 bg-ink p-5 text-vellum shadow-studio">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <SectionLabel inverse>Intake</SectionLabel>
                  <h2 className="mt-2 font-display text-3xl tracking-[-0.04em]">Add PDFs</h2>
                </div>
                <span className="rounded-full bg-white/10 px-3 py-1 font-mono text-[10px] uppercase tracking-[0.18em] text-vellum/70">OCR ready</span>
              </div>
              <label className="group mt-5 block cursor-pointer rounded-[1.35rem] border border-dashed border-white/25 bg-white/8 p-5 transition hover:border-marker hover:bg-white/12 focus-within:ring-4 focus-within:ring-marker/25">
                <input className="sr-only" type="file" accept="application/pdf" multiple onChange={(event) => upload(event.currentTarget.files)} />
                <span className="block text-sm leading-6 text-vellum/75">Choose one or more PDFs. Upload automatically starts processing and creates a summary for the first document.</span>
                <span className="mt-5 inline-flex w-full items-center justify-center rounded-full bg-marker px-4 py-3 text-sm font-bold text-white shadow-lg shadow-marker/25 transition group-hover:bg-white group-hover:text-ink">
                  Choose PDFs
                </span>
              </label>
              <p className="mt-4 rounded-2xl bg-white/8 p-3 text-xs leading-5 text-vellum/60">{notice}</p>
            </section>

            <section className="rounded-[1.75rem] border border-ink/10 bg-white/75 p-4 shadow-studio backdrop-blur">
              <div className="mb-3 flex items-center justify-between">
                <div>
                  <SectionLabel>Corpus</SectionLabel>
                  <h2 className="mt-1 font-display text-2xl tracking-[-0.04em]">Documents</h2>
                </div>
                <span className="font-mono text-xs text-graphite">{documents.length} total</span>
              </div>
              <div className="max-h-[32rem] space-y-2 overflow-auto pr-1">
                {documents.length ? documents.map((document) => (
                  <article key={document.id} className={`rounded-2xl border p-3 transition ${selectedDocumentId === document.id ? "border-marker bg-marker/10 shadow-sm" : "border-ink/10 bg-white/70 hover:border-blueprint/30"}`}>
                    <button className="block w-full text-left focus:outline-none focus:ring-2 focus:ring-marker" onClick={() => selectDocument(document.id)} type="button">
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <h3 className="truncate text-sm font-bold text-ink">{document.filename}</h3>
                          <p className="mt-1 truncate font-mono text-[11px] text-graphite">{document.id}</p>
                        </div>
                        <StatusPill status={document.status} />
                      </div>
                    </button>
                    <button className="mt-3 rounded-full border border-ink/10 px-3 py-1.5 font-mono text-[10px] font-bold uppercase tracking-[0.16em] text-blueprint hover:border-marker hover:text-marker focus:outline-none focus:ring-2 focus:ring-marker" onClick={() => process(document.id)} type="button">
                      Process
                    </button>
                  </article>
                )) : (
                  <div className="rounded-2xl border border-ink/10 bg-white/70 p-4 text-sm leading-6 text-graphite">
                    No documents yet. Start by uploading a PDF.
                  </div>
                )}
              </div>
            </section>
          </aside>

          <section className="min-w-0 rounded-[2rem] border border-ink/10 bg-white/80 p-4 shadow-studio backdrop-blur md:p-6">
            <div className="flex flex-col gap-4 border-b border-ink/10 pb-5 lg:flex-row lg:items-start lg:justify-between">
              <div className="min-w-0">
                <SectionLabel>Learning Artifacts</SectionLabel>
                <h2 className="mt-2 truncate font-display text-4xl tracking-[-0.05em] md:text-5xl">{selectedDocumentLabel}</h2>
                <p className="mt-2 text-sm leading-6 text-graphite">{artifactNotice}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                {selectedDocumentId && currentArtifact ? (
                  <a className="rounded-full bg-ink px-4 py-2.5 text-sm font-bold text-vellum shadow-sm hover:bg-marker focus:outline-none focus:ring-4 focus:ring-marker/20" href={studioApi.downloadArtifact(selectedDocumentId, activeArtifact)}>
                    Download
                  </a>
                ) : null}
              </div>
            </div>

            <div className="mt-5 rounded-[1.5rem] bg-vellum/70 p-2">
              <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
                {artifactTabs.map((tab) => (
                  <button
                    key={tab.label}
                    className={`rounded-2xl px-4 py-3 text-sm font-bold transition focus:outline-none focus:ring-4 focus:ring-marker/20 ${tab.kind === activeArtifact ? "bg-ink text-vellum shadow-sm" : "bg-white text-graphite hover:text-ink"}`}
                    onClick={() => loadArtifact(tab.kind)}
                    type="button"
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="mt-4 grid gap-2 md:grid-cols-4">
              {artifactTabs.map((tab) => (
                <button
                  key={`generate-${tab.label}`}
                  className="rounded-2xl border border-marker/20 bg-marker/10 px-3 py-3 text-xs font-bold uppercase tracking-[0.12em] text-marker transition hover:bg-marker hover:text-white disabled:cursor-not-allowed disabled:border-ink/10 disabled:bg-ink/5 disabled:text-graphite/45"
                  disabled={artifactLoading || !canGenerateArtifacts}
                  onClick={() => generateArtifact(tab.kind)}
                  type="button"
                >
                  Generate {tab.label}
                </button>
              ))}
            </div>

            <div className="mt-5 min-h-[32rem] max-h-[46rem] overflow-auto rounded-[1.5rem] border border-ink/10 bg-white p-5 md:p-6">
              {renderArtifact(currentArtifact)}
            </div>
          </section>

          <aside className="space-y-5">
            <section className="rounded-[1.75rem] border border-ink/10 bg-white/75 p-5 shadow-studio backdrop-blur">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <SectionLabel>Pipeline</SectionLabel>
                  <h2 className="mt-1 font-display text-3xl tracking-[-0.04em]">Processing</h2>
                </div>
                {job ? <StatusPill status={job.status} /> : null}
              </div>
              <p className="mt-4 text-sm leading-6 text-graphite">{job?.message ?? "Upload or process a document to watch extraction progress."}</p>
              <div className="mt-5 overflow-hidden rounded-full bg-glass">
                <div className="h-3 rounded-full bg-marker transition-all duration-500" style={{ width: `${progressPercent}%` }} />
              </div>
              <p className="mt-3 font-mono text-[11px] text-graphite">
                {job ? `${progressPercent}% · ${job.id}` : "0% · awaiting job"}
              </p>
            </section>

            <section className="rounded-[1.75rem] border border-blueprint/20 bg-blueprint p-5 text-vellum shadow-studio">
              <div>
                <SectionLabel inverse>Grounded Q&A</SectionLabel>
                <h2 className="mt-1 font-display text-3xl tracking-[-0.04em] text-white">Ask with citations</h2>
                <p className="mt-2 text-sm leading-6 text-vellum/70">Answers are constrained to the selected document and include source snippets.</p>
              </div>
              <form className="mt-5 space-y-3" onSubmit={ask}>
                <label className="sr-only" htmlFor="question">Question</label>
                <textarea
                  className="min-h-32 w-full resize-none rounded-2xl border border-white/10 bg-white p-4 text-sm leading-6 text-ink outline-none focus:ring-4 focus:ring-marker/25"
                  id="question"
                  onChange={(event) => setQuestion(event.currentTarget.value)}
                  placeholder="Ask a source-grounded question…"
                  value={question}
                />
                <button className="w-full rounded-full bg-marker px-4 py-3 text-sm font-bold text-white shadow-lg shadow-marker/20 hover:bg-white hover:text-ink disabled:cursor-not-allowed disabled:opacity-50" disabled={qaLoading || !question.trim() || !selectedDocumentId} type="submit">
                  {qaLoading ? "Asking…" : "Ask question"}
                </button>
              </form>
              {qaResult ? (
                <div className="mt-5 space-y-3 text-sm">
                  <p className="rounded-2xl bg-white/10 p-4 leading-6 text-white">{qaResult.answer}</p>
                  <div className="space-y-2">
                    {qaResult.citations.map((citation) => (
                      <div key={`${citation.doc_id}-${citation.n}`} className="rounded-2xl border border-white/10 bg-white/8 p-3 text-vellum/75">
                        <p className="font-mono text-xs text-marker">[{citation.n}] {citation.doc_name} {citation.page_label ?? ""}</p>
                        <p className="mt-1 text-xs leading-5">{citation.text}</p>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <p className="mt-4 rounded-2xl bg-white/8 p-4 text-sm leading-6 text-vellum/70">Select a ready document, ask a question, and citations will appear here.</p>
              )}
            </section>
          </aside>
        </div>
      </section>
    </main>
  );
}
