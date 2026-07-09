# Document Intelligence Studio

Turn PDFs — including **scanned, image-only** ones — into reviewable learning
artifacts: an executive summary, a two-host podcast (script **and** audio), a
10-question quiz, a mind map, slides, and "Explain Like I'm…" explainers, plus
**source-grounded Q&A with citations** across one or many documents (with
cross-document **conflict detection** and honest "not in the document" answers).

- **Web UI:** Next.js (App Router) — upload → process → review artifacts → ask → download.
- **REST API:** FastAPI with OpenAPI docs at `/docs`.

> Built for an open-ended engineering assignment. The design decisions and their
> rationale are in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and
> [`docs/ENGINE_DECISIONS.md`](docs/ENGINE_DECISIONS.md).

---

## Features

| Area | What it does |
|---|---|
| **Ingestion / OCR** | PyMuPDF renders each page to a target pixel size; hybrid per-page extraction uses embedded text when present, else **Claude vision OCR** (layout-aware, no tesseract). Per-page OCR is cached. |
| **Long documents** | Map-reduce summaries + retrieval — never stuffs the whole doc into context. |
| **Executive summary** | Summary + key concepts + takeaways (structured). |
| **Podcast** | Two-host conversational script + **two-voice offline audio** (Piper TTS → WAV). |
| **Quiz** | 10 understanding-focused MCQs with answers + explanations (structured, sanitized). |
| **Grounded Q&A** | Hybrid **BM25 + embeddings** retrieval, `doc + page` citations, honest not-found. |
| **Multi-doc Q&A** | Retrieves across a corpus, cites per document, and **surfaces conflicts**. |
| **Streaming** | Token-by-token grounded answers over SSE. |
| **Stretch** | Mind map (Mermaid/JSON/Markdown), presentation outline, Explain-Like-I'm (3 levels). |
| **Prompt library** | All prompts are versioned Jinja templates — no inline prompts. |
| **Caching** | Content-addressed for OCR **and** artifacts — re-uploading the same PDF reuses results. |

---

## Architecture at a glance

```
Next.js frontend (:3000)  ──HTTP/SSE──▶  FastAPI backend (:8000)
  upload · progress · review · Q&A          REST API · jobs · downloads
                                              │
                                              ├─ ingestion  (PyMuPDF render, hybrid OCR, chunking)
                                              ├─ retrieval  (BM25 + fastembed, RRF fusion, citations)
                                              ├─ generation (summary, script, audio, quiz, qa, mindmap, slides, eli)
                                              ├─ prompts     (versioned Jinja templates)
                                              ├─ storage     (SQLite metadata + per-doc filesystem)
                                              └─ Anthropic Messages API (vision OCR, structured gen, Q&A)
```

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full write-up.

---

## Prerequisites

- **Python 3.12**, **Node 20**
- An Anthropic credential (see [Configuration](#configuration)). In the interview
  sandbox this is auto-detected from the environment — no key needed.
- No `ffmpeg`, `tesseract`, or `poppler` required (deliberately avoided).

---

## Setup & running

### 1. Backend (FastAPI, port 8000)

```bash
cd backend
pip install -r requirements.txt          # or: uv pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Health check: `GET http://localhost:8000/health` · API docs: `http://localhost:8000/docs`

### 2. Frontend (Next.js, port 3000)

```bash
cd frontend
npm install
# Point the browser at the backend (use the public URL when running in a sandbox):
echo "NEXT_PUBLIC_API_BASE_URL=http://localhost:8000" > .env.local
npm run dev -- --hostname 0.0.0.0 --port 3000
```

Open **http://localhost:3000**.

> **Sandbox note:** ports 3000 and 8000 are forwarded to public HTTPS URLs. Set
> `NEXT_PUBLIC_API_BASE_URL` to the **forwarded 8000 URL** (not `localhost`) so the
> browser can reach the backend. CORS is open on the backend.

### 3. Tests

```bash
cd backend && pytest            # 66 tests (ingestion, retrieval, QA, generators, API)
```

---

## Configuration

All optional; sensible defaults apply.

| Variable | Where | Default | Purpose |
|---|---|---|---|
| `ANTHROPIC_API_KEY` | backend | — | Use a real API key instead of the sandbox OAuth token. |
| `CLAUDE_CODE_OAUTH_TOKEN` | backend | auto | OAuth token; auto-read from `/proc/1/environ` in the sandbox. |
| `DIS_DATA_DIR` | backend | `./data` | Uploads, page images, cache, SQLite, audio. |
| `DIS_OCR_TARGET_PX` | backend | `1600` | Target long-edge pixels per rendered page. |
| `DIS_OCR_CONCURRENCY` | backend | `6` | Concurrent vision-OCR calls. |
| `DIS_LLM_RETRIES` | backend | `6` | Retries before the 429→haiku fallback. |
| `NEXT_PUBLIC_API_BASE_URL` | frontend | `http://localhost:8000` | Backend base URL used by the browser. |

**Credential resolution order:** `ANTHROPIC_API_KEY` → `CLAUDE_CODE_OAUTH_TOKEN`
→ `/proc/1/environ`. The token is never logged or committed.

---

## REST API (core)

```
POST /api/documents                     upload one or more PDFs
GET  /api/documents                     list documents + status
POST /api/documents/{id}/process        start ingestion (returns job_id)
GET  /api/jobs/{id}                     poll job status
POST /api/artifacts/{doc}/{kind}        generate summary|quiz|script|audio…
GET  /api/artifacts/{doc}/{kind}        fetch a generated artifact
GET  /api/artifacts/{doc}/{kind}/download   download it
POST /api/qa                            grounded single/multi-doc answer + citations
GET  /docs                              OpenAPI / Swagger UI
```

---

## How long documents & scanned PDFs are handled

The provided sample is 29 image-only pages where each "page" is a 1-inch box
windowing one very tall (1226×66,447px) screenshot. Rendering at a fixed DPI
yields illegible thumbnails and hallucinated OCR. We render each page to a
**target pixel size** so both tiny thumbnail boxes and normal letter pages land
near Claude vision's optimal resolution — producing faithful, layout-aware text.
Summaries use **map-reduce**; Q&A uses **retrieval**, so nothing depends on the
whole document fitting in one context window.

---

## Known limitations

- **Rate limits:** the sandbox subscription plan throttles Sonnet/Opus; the LLM
  client **falls back to Haiku on HTTP 429**, so first-time generation can be
  slower under load (subsequent runs are cached).
- **Audio format:** output is **WAV** (no ffmpeg dependency); MP3 export is not
  enabled by default.
- **Single-node:** in-process jobs + SQLite + local filesystem — great for review,
  not for horizontal scale (would need a worker queue + object storage).
- **Embeddings optional:** if the embedding model can't download, retrieval
  degrades to BM25 alone.
- **No auth:** the API is open; intended for a trusted single-user context.

---

## Project layout

```
backend/    FastAPI app (engine: ingestion, retrieval, generation, prompts, storage, jobs, api)
frontend/   Next.js App Router UI
docs/       ARCHITECTURE.md · ENGINE_DECISIONS.md · ENGINE_INTERFACES.md · PLAN.md · ASSIGNMENT.md
data/       runtime artifacts (gitignored)
```
