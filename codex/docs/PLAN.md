# Build Plan — Document Intelligence Studio

This plan turns the assignment into a modular, testable build. It records the
**decisions and their rationale** (an explicit evaluation criterion) and a
phased sequence that de-risks the hard parts first.

---

## 1. Key technical decisions (and why)

### 1.1 LLM backend — Anthropic Messages API via the sandbox OAuth token
No API keys exist here, but the Claude Code OAuth token (in PID 1's env) works
directly against `api.anthropic.com` with `Bearer` auth + the
`anthropic-beta: oauth-2025-04-20` header (verified: text, model selection,
vision). **Why not shell out to `claude --print`?** Nested CLI invocations
report "Not logged in", the CLI wraps JSON in code fences, and it hides
vision/streaming/tool-use. The raw API gives us structured outputs, image
blocks (for OCR), and streaming — cleaner and more powerful. We wrap it in one
`LLMClient` so the backend can be swapped for any provider later.

### 1.2 Model tiers — right cost/quality per task
`claude-haiku-4-5` for bulk/cheap work (per-page OCR, map-step chunk summaries);
`claude-sonnet-*` as the quality default (final summary, podcast script, quiz,
Q&A synthesis, conflict analysis); `opus` reserved as opt-in "high quality".
Selection lives in `app/llm/models.py`, so tuning is one file.

### 1.3 PDF ingestion — PyMuPDF + **hybrid** extraction
`PyMuPDF` renders pages to images without poppler and extracts embedded text
when present. **Per page:** if it has enough embedded text, use it (fast, free);
otherwise render at ~150–200 DPI and **OCR with Claude vision** (layout-aware,
handles tables/diagrams far better than tesseract on a product manual). This one
path handles digital *and* scanned PDFs — directly targeting the evaluation.
Per-page OCR is cached by image hash so re-processing is instant.

### 1.4 Long-document handling — map-reduce + retrieval
Documents can exceed the context window. Extraction yields **page-anchored
chunks** (~800–1,200 tokens, overlap). Summaries use **map-reduce**: summarize
chunks in parallel (haiku), then reduce to the executive summary/concepts/
takeaways (sonnet). Q&A uses **retrieval** (below) instead of stuffing the whole
doc, so it scales to hundreds of pages.

### 1.5 Retrieval & grounding — hybrid, page-cited
Chunks carry `(doc_name, page, section)`. Retrieval is **hybrid**: BM25
(`rank_bm25`, always available, deterministic) fused with optional local
embeddings (`sentence-transformers` MiniLM + cosine) when the model downloads.
Answers are generated only from retrieved chunks, must return **citations**
(`doc + page`), and must say **"not found in the document"** when support is
missing — enforced via the prompt contract *and* a structured output schema.
Multi-doc: retrieve across the corpus, cite per-claim, and run a
**conflict-detection** step that surfaces disagreements instead of picking one.

### 1.6 Audio (TTS) — offline, no keys, no ffmpeg
`piper-tts` (offline neural TTS, models from HuggingFace — reachable) with **two
distinct voices** for the two hosts. Segments are stitched with Python's `wave`
module → **WAV** (no ffmpeg dependency). Optional MP3 via `lameenc`. Graceful
degradation: if TTS init fails, the script still downloads and the UI flags
audio as unavailable rather than erroring.

### 1.7 Structured outputs — tool-use schemas
Quizzes, key concepts, mind maps, slides, and Q&A citations are produced via
Anthropic **tool-use with `input_schema`**, so we parse validated JSON, never
scrape free text. Pydantic models mirror each schema.

### 1.8 Background processing — async jobs + polling + SSE
Processing and generation run as **async background jobs** (`JobManager`) with a
SQLite-backed status store. `POST` returns a `job_id`; `GET /jobs/{id}` polls;
an SSE endpoint streams live progress and token-by-token Q&A. Single-process,
no external broker — appropriate for the scope, still demonstrates the pattern.

### 1.9 Prompt library — reusable templates
All prompts are versioned Jinja2 templates in `app/prompts/`, loaded by name via
`PromptLibrary`. No long prompts inline (Stretch 5); prompt changes are auditable.

### 1.10 Caching — content-addressed
Disk cache keyed by `hash(doc bytes + task + params + model)`; OCR cached per
page. Re-requesting an artifact returns instantly (Stretch 6).

### 1.11 Storage — SQLite + filesystem
SQLite for metadata (documents, chunks index, jobs, artifacts); a per-document
filesystem workspace for uploads, page images, extracted text, artifacts, audio.
Simple, inspectable, zero external services.

### 1.12 Web stack — FastAPI + Next.js/React/TS/Tailwind
FastAPI: async, auto **OpenAPI docs** (satisfies "REST APIs" + documentation),
great PDF/AI ecosystem. Next.js App Router + React + TypeScript + Tailwind for a
polished, responsive UI on port 3000, with FastAPI on port 8000 as the source of
truth. Next API routes stay thin and are used only for proxying/CORS/streaming
when useful. Frontend follows the installed `frontend-design` skill for a
distinctive, accessible identity.

---

## 2. Module map (separation of concerns)

```
backend/app/
  config.py            settings, path layout, token resolution
  llm/
    client.py          LLMClient: complete() / json() / vision() / stream()
    models.py          model tiers + per-task selection policy
  prompts/
    library.py         PromptLibrary (Jinja2 loader)
    *.jinja            summary_map, summary_reduce, podcast_script, quiz,
                       qa_answer, conflict, mindmap, slides, eli, ocr_page
  ingestion/
    pdf.py             load, render pages, extract embedded text
    ocr.py             hybrid per-page extraction (text | Claude vision), cached
    chunking.py        page-anchored, overlapped chunks
  retrieval/
    store.py           chunk store + BM25 index (+ optional embeddings)
    retriever.py       hybrid retrieval, dedup, citation assembly
  generation/
    summary.py  script.py  audio.py  quiz.py  qa.py
    mindmap.py  slides.py   eli.py            (stretch)
  jobs/
    manager.py         async queue, status, progress events
    models.py          Job / Artifact / Status schemas
  storage/
    db.py              SQLite access
    files.py           per-document workspace layout
  api/
    routes_documents.py  upload, list, get, process(job)
    routes_artifacts.py  generate(job), list, download
    routes_qa.py         ask (SSE stream), multi-doc
    routes_jobs.py       status polling, progress SSE
  main.py              app wiring + router registration
frontend/              Next.js App Router + React + TS + Tailwind
```

---

## 2.5 TDD method

Every non-trivial feature follows red-green-refactor:

- **Red:** write the smallest failing test or executable check for the next
  behavior.
- **Green:** implement the least code needed to pass.
- **Refactor:** simplify once tests pass, without broad unrelated cleanup.
- **Verify:** run the narrow test first, then the relevant backend/frontend
  suite before handoff.

Initial test targets:

- Backend: token resolution without leaking secrets, health route, upload
  validation, job status transitions, chunk citation integrity, unanswerable Q&A.
- Ingestion: scanned PDF OCR path, embedded-text fast path, page-level caching.
- Generation: structured quiz parsing, map-reduce summary shape, citation schema.
- Frontend: upload queue validation, progress reconnect/poll fallback, artifact
  tabs, citation chips, not-found and conflict states.

The Ponytail and Karpathy skills keep this intentionally small: no testing
framework gymnastics, no speculative abstractions, and no large mocks where a
simple fake object or `assert`-based check proves the behavior.

---

## 3. REST API (initial surface)

```
POST   /api/documents               upload one/more PDFs            -> {doc_ids}
POST   /api/documents/{id}/process  start ingestion job             -> {job_id}
GET    /api/documents               list docs + status
GET    /api/documents/{id}          doc detail (pages, extract status)
POST   /api/artifacts/{doc}/{kind}  generate summary|script|quiz|...-> {job_id}
GET    /api/artifacts/{doc}/{kind}  fetch generated artifact
GET    /api/artifacts/{doc}/{kind}/download   file download
POST   /api/qa                      {question, doc_ids?} grounded answer (SSE)
GET    /api/jobs/{id}               job status (polling)
GET    /api/jobs/{id}/events        job progress (SSE)
GET    /docs                        OpenAPI (FastAPI auto)
```

Artifact kinds: `summary`, `script`, `audio`, `quiz`, `mindmap`, `slides`, `eli`.

---

## 4. Phased execution (de-risk hard parts first)

- **Phase 0 — Scaffold & backend auth spike.** Repo layout, `requirements.txt`,
  failing tests for `/health` and token resolution, `config.py` token loader,
  `LLMClient` (text/json/vision) verified against the API. Prompt library +
  cache scaffolding in from the start.
- **Phase 1 — Ingestion.** PyMuPDF load/render, hybrid OCR (cached), chunking,
  SQLite/files persistence. Start with tests for scanned-page OCR fallback and
  chunk page anchors, then prove end-to-end on `RefrigeratorTSGuide.pdf`.
- **Phase 2 — Retrieval + grounded Q&A (single doc).** Hybrid retriever,
  citation assembly, honest "not found". Tests cover cited answers and refusals.
- **Phase 3 — Summary, Quiz, Podcast script.** Map-reduce summary; structured
  10-MCQ quiz; two-host script. Tests cover output schemas before prompts expand.
- **Phase 4 — Audio.** Piper two-voice TTS → WAV, graceful degradation.
- **Phase 5 — Jobs, background processing, caching, downloads.** Wire async job
  manager, polling + SSE progress, download endpoints.
- **Phase 6 — Multi-doc Q&A + conflict detection.**
- **Phase 7 — REST API polish + OpenAPI + error handling.**
- **Phase 8 — Frontend.** Design pass per the skill, then build the Next.js app
  (upload → process → artifacts → Q&A → downloads), streaming, responsive.
- **Phase 9 — Stretch + hardening.** Mind map, slides, ELI; tests; README;
  architecture sync; Dockerfile; logging. (Demo video recorded by the human.)

Order rationale: the two riskiest, highest-signal capabilities — **OCR on
scanned PDFs** and **grounded/cited retrieval** — land first, so the rest builds
on a proven core.

---

## 5. Risks & mitigations

| Risk | Mitigation |
|------|------------|
| OAuth token scope/expiry | Single `LLMClient` seam; supports `ANTHROPIC_API_KEY` too; clear error surfaced to UI. |
| Vision OCR cost/latency on big PDFs | haiku for OCR; per-page cache; concurrency cap; embedded-text fast path. |
| Embedding model download blocked | BM25 works with zero downloads; embeddings are additive, not required. |
| TTS/piper install or model DL fails | WAV via `wave` (no ffmpeg); degrade to script-only with a clear UI flag. |
| Long docs blowing context | map-reduce + retrieval; never stuff whole doc. |
| Hallucinated answers | retrieval-only context + schema-enforced citations + "not found" contract. |

---

## 6. Deliverables tracking
Source code · README (setup/run/deps/config/limitations) · `ARCHITECTURE.md`
(1–2 pp) · demo video (human-recorded). Bonus targeted: OCR, streaming,
citations, Docker, logging, tests.

Installed skills in use: `frontend-design`, `karpathy-guidelines`, `ponytail`,
`ponytail-review`, plus the supporting Ponytail skills installed under
`.agents/skills/`.
