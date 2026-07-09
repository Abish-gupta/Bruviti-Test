# Architecture — Document Intelligence Studio

Document Intelligence Studio turns uploaded PDFs into reviewable learning
artifacts: executive summaries, two-host scripts, audio, quizzes, mind maps, and
source-grounded Q&A with citations across one or many documents. The architecture
optimizes for the assignment's highest-risk requirements first: scanned PDF OCR,
long-document handling, citation accuracy, and a usable review workflow.

## System Shape

```
Next.js frontend (:3000)
  upload queue, job progress, artifact review, cited Q&A
        |
        | typed HTTP/SSE client
        v
Python FastAPI backend (:8000)
  REST API, jobs, ingestion, retrieval, generation, downloads
        |
        +--> SQLite metadata: documents, pages, chunks, jobs, artifacts, citations
        +--> filesystem workspace: PDFs, page images, OCR text, cache, WAV files
        +--> Anthropic Messages API: OCR vision, structured generation, Q&A
```

FastAPI is the source of truth. Next.js owns the user experience and only uses
API routes as thin proxy endpoints when needed for CORS, streaming, or deployment
simplicity. Slow work returns a `job_id`; the frontend reconnects through polling
and optional server-sent events.

## Component Interactions

The primary flow is:

1. User uploads one or more PDFs from Next.js.
2. FastAPI stores the original files, creates document records, and starts a
   processing job.
3. The ingestion pipeline extracts embedded text or runs OCR per page, then
   stores page-anchored chunks.
4. Artifact jobs generate summary, script, quiz, audio, mind map, slides, or
   ELI outputs from cached chunks and prompt templates.
5. Q&A retrieves chunk evidence across selected documents, generates an answer
   only from that evidence, and returns citations plus conflict/not-found states.
6. The frontend renders generated artifacts with an evidence rail and exposes
   downloads for text artifacts and audio.

## Repository Layout

```
backend/
  app/
    main.py                 FastAPI app wiring, CORS, router registration
    config.py               settings, path layout, safe token resolution
    api/                    documents, jobs, artifacts, qa routers
    schemas/                Pydantic request/response contracts
    llm/                    Anthropic client, model tiers, tool-use helpers
    prompts/                versioned Jinja prompts, no inline long prompts
    ingestion/              PDF metadata, rendering, OCR, layout normalization
    retrieval/              chunk store, BM25/optional embeddings, citations
    generation/             summary, script, quiz, audio, mindmap, ELI, QA
    jobs/                   durable job state, progress events, async queue
    storage/                SQLite access and per-document file layout
frontend/
  app/                      Next.js App Router screens
  components/               upload, progress, artifact, citation, Q&A UI
  lib/api/                  typed FastAPI client and SSE helpers
  lib/design/               tokens from the frontend-design skill
docs/
  ASSIGNMENT.md             source requirements
  PLAN.md                   phased build plan
  ARCHITECTURE.md           this architecture baseline
```

## Backend Architecture

The backend stays modular and thin at the HTTP edge:

- `api`: validates requests, starts jobs, returns status, and renders structured
  domain records into API responses.
- `ingestion`: opens PDFs with PyMuPDF, checks for embedded text per page,
  renders scanned pages, runs Claude vision OCR, normalizes page text/layout, and
  emits page-anchored chunks.
- `retrieval`: indexes chunks by document/page/section, runs deterministic BM25
  first, optionally fuses embeddings when available, and returns evidence records
  with stable chunk IDs.
- `generation`: builds artifacts from retrieved or mapped evidence. Quizzes,
  concepts, mind maps, citations, and conflict reports use structured tool-use
  schemas rather than regex-parsed free text.
- `jobs`: persists job state in SQLite, executes work in-process for this
  assignment, exposes polling and SSE progress, and records partial failures.
- `storage`: stores metadata in SQLite and all large files under stable IDs, not
  user-provided filenames.

The first data model should include `documents`, `pages`, `chunks`, `artifacts`,
`citations`, and `jobs`. Citations are first-class records that point to chunks
or pages; the API formats them as document name, page number, and snippet.

## AI Workflow

PDF processing is OCR-first because the provided sample is image-based. Each
page follows the same pipeline:

1. Use embedded text when it is substantial enough.
2. Otherwise render the page with PyMuPDF to a **target long-edge pixel size
   (~1600px)**, deriving DPI per page. This is essential: the sample's pages are
   1-inch boxes that window one 1226×66,447px screenshot — a fixed DPI produces
   illegible thumbnails and hallucinated OCR, while target-pixel rendering keeps
   both tiny boxes and normal pages near Claude vision's optimal resolution.
3. OCR the rendered page through Claude vision (cached by image hash).
4. Persist normalized text, page image reference, and method (embedded|ocr).
5. Chunk into page-anchored evidence units so every citation resolves to one page.

Retrieval fuses deterministic **BM25** with optional dense embeddings
(fastembed, ONNX) via **Reciprocal Rank Fusion**, degrading to BM25 alone when
embeddings are unavailable.

Global artifacts use map-reduce so long documents do not exceed context limits:
chunk or page map steps run with a cheaper model, then a higher-quality reduce
step creates the final summary, script, quiz, or mind map. Q&A uses a stricter
two-stage workflow: retrieve evidence first, then answer only from that evidence.
If support is weak, the answer must state that the information was not found in
the documents. Multi-document Q&A adds a conflict pass that groups evidence by
claim and reports agreement, disagreement, or insufficient evidence.

Prompts live in `backend/app/prompts/` with explicit versions. Cache keys include
document hash, task, params, prompt version, and model so stale generations are
not silently reused.

## Frontend Architecture

The frontend uses Next.js App Router, React, TypeScript, and Tailwind. Core
routes:

- `/`: document workspace with multi-file upload, validation, document list, and
  active job queue.
- `/documents/[id]`: processing state, extracted page health, and artifact tabs.
- `/documents/[id]/artifacts/[kind]`: focused review and download surface.
- `/ask`: corpus Q&A with answer, grouped citations, conflicts, and not-found
  states.

The UI uses TanStack Query or SWR for server state, with a small typed API client
generated or aligned from FastAPI OpenAPI schemas. Progress uses SSE when
available and polling as a fallback so refreshes and proxy issues do not strand
long OCR jobs.

Design follows `.agents/skills/frontend-design/SKILL.md`: a document-forensics
identity rather than a generic AI dashboard. The signature element is an
evidence rail: citation pins, page thumbnails, OCR confidence/status marks, and
source snippets stay visible beside generated content. Accessibility requirements
include keyboard upload, visible focus, semantic tabs, ARIA live progress,
reduced motion support, and citation links that expose page/snippet context.

## API Surface

As built:

```
POST   /api/documents                        upload one or more PDFs -> document records
GET    /api/documents                        list documents and processing status
GET    /api/documents/{id}                   document detail
POST   /api/documents/{id}/process           start ingestion -> job_id
GET    /api/jobs/{id}                         poll job status
POST   /api/artifacts/{doc}/{kind}           generate artifact (summary|quiz|script|audio)
GET    /api/artifacts/{doc}/{kind}           artifact content and citations
GET    /api/artifacts/{doc}/{kind}/download  download the artifact
POST   /api/qa                               grounded single or multi-doc answer + citations
GET    /health                               liveness + credential readiness
GET    /docs                                 FastAPI OpenAPI docs
```

Slow endpoints return a `job_id`; the frontend polls `/api/jobs/{id}`. The engine
also exposes a streaming grounded-answer generator (SSE) and mind map / slides /
ELI generators, wired incrementally into the routes above.

## Assumptions

- The interview sandbox provides the Claude Code OAuth token; production can use
  `ANTHROPIC_API_KEY` through the same client seam.
- The first production-like deployment is single-node. SQLite, filesystem
  storage, and in-process jobs are acceptable for the assignment scale.
- PDFs can be long and scanned, so OCR, page-level caching, and retrieval are
  core behavior rather than stretch behavior.
- Audio can be WAV first. MP3 export is useful, but not required for the first
  working version.

## Trade-Offs

- **FastAPI + Next.js:** two dev servers add setup overhead, but the split keeps
  Python AI/PDF work in the backend and gives the UI a strong React foundation.
- **SQLite + filesystem:** simple and inspectable for review, but not suitable
  for multi-instance writes without a storage upgrade.
- **In-process jobs:** minimal operational complexity, but jobs are tied to the
  API process and need a queue worker such as Redis/RQ or Celery for scale.
- **BM25 first, embeddings optional:** deterministic and dependency-light, but
  semantic recall improves when local embeddings are available.
- **Claude vision OCR:** strong scanned-PDF behavior without tesseract/poppler,
  but needs concurrency limits, caching, and retry/backoff for latency.

## Quality Gates

- Non-trivial backend and frontend behavior starts with a failing test or
  focused executable check, then implementation, then refactor.
- OCR path is tested against the scanned refrigerator guide.
- Retrieval tests verify every answer citation maps to an existing chunk/page.
- Q&A tests cover answerable, unanswerable, and conflicting multi-document cases.
- LLM, OCR, TTS, retriever, and filesystem seams are mockable.
- Logs include job ID, document hash, page count, model, latency, cache hits,
  token usage, retrieval scores, and citation coverage, but never secrets.

## Future Improvements

- Move jobs to a durable worker queue and object storage.
- Add authentication, per-user document workspaces, and retention controls.
- Add generated OpenAPI TypeScript clients and contract tests in CI.
- Add richer PDF page viewers with citation highlight overlays.
- Add monitoring dashboards for OCR latency, cache hit rate, citation coverage,
  and model cost.

## TDD Workflow

Implementation uses red-green-refactor at feature scale:

1. Write the smallest failing test that describes the next behavior.
2. Implement the minimum code to pass it.
3. Refactor only after the test is green.
4. Run the narrow changed test first, then the relevant suite.

Backend tests live beside the Python implementation under `backend/tests/` and
mock LLM, OCR, TTS, and filesystem boundaries. Frontend tests cover user-visible
workflows: upload validation, job progress recovery, artifact tabs, citation
rendering, and not-found/conflict states. For spike-level code, a small
`assert`-based executable check is acceptable when a full test harness would be
heavier than the behavior being proven.

## Multi-Agent Build Workflow

The implementation should continue with parallel agents using disjoint ownership:

- Backend agent: FastAPI skeleton, config, storage, jobs, and API contracts.
- Ingestion/retrieval agent: PyMuPDF OCR pipeline, chunking, BM25 store, citation
  records, and golden tests.
- AI generation agent: prompt library, tool schemas, artifact generation, Q&A,
  conflict detection, and cache keys.
- Frontend agent: Next.js routes, typed API client, upload/progress UX, artifact
  review, citation rail, and accessible design system.

The main agent integrates contracts, resolves schema boundaries, runs tests, and
keeps the architecture docs synchronized with implementation decisions.

Installed skills shape the workflow:

- `frontend-design`: distinctive, accessible document-forensics UI direction.
- `karpathy-guidelines`: explicit assumptions, simple implementation, verifiable
  success criteria.
- `ponytail`: smallest working code, standard library/native features first, no
  speculative abstractions.
- `ponytail-review`: complexity review before final handoff.
