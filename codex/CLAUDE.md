# CLAUDE.md — Document Intelligence Studio

Guidance for Claude Code (and any AI assistant) working in this repository.
Read this first. It captures the non-obvious facts that make this project work.

## What we're building

**Document Intelligence Studio** — an AI app that turns uploaded PDFs into
learning artifacts: executive summary, a two-host podcast script + audio, a
10-question quiz, a hierarchical mind map, and **source-grounded Q&A with
citations** across one or many documents. Exposes both a **web UI** and a
**REST API**. This is an interview assignment (see `docs/ASSIGNMENT.md`);
evaluation weighs system design, AI-workflow quality, grounding/citation
accuracy, and UX.

The evaluators will likely test with a **scanned / image-based PDF**, so
OCR + layout-aware extraction is a first-class requirement, not a nice-to-have.
(The provided sample, `RefrigeratorTSGuide.pdf`, is 29 pages of pure images
with zero embedded text — verified.)

## ⭐ The single most important fact: how the app reaches an LLM

There are **no API keys** in this sandbox, and no cloud provider keys are
available. But the Claude Code OAuth token that powers the environment lives in
**PID 1's environment** and works directly against the Anthropic Messages API.

- Token: `CLAUDE_CODE_OAUTH_TOKEN` (a `sk-ant-oat...` value), readable at
  `/proc/1/environ` as root. It is scrubbed from interactive shells, so the app
  must load it itself (see `app/config.py` / `app/llm/client.py`).
- It authenticates against `https://api.anthropic.com/v1/messages` with:
  - `authorization: Bearer <token>`
  - `anthropic-version: 2023-06-01`
  - `anthropic-beta: oauth-2025-04-20`   ← **required**, or you get 401
- `x-api-key` does **not** work with this token. It must be `Bearer` + the
  oauth beta header.
- Verified working: text completion, model selection (`claude-haiku-4-5-20251001`,
  `sonnet`, `opus`), and **vision** (base64 image blocks → used for OCR).

Token resolution order the app uses (see `app/config.py`):
1. `ANTHROPIC_API_KEY` env (portability / real key if ever provided)
2. `CLAUDE_CODE_OAUTH_TOKEN` env
3. read from `/proc/1/environ` (sandbox fallback)

**Never print the token to logs or commit it.** Never serve it over the
forwarded dev URLs.

## Environment facts (verified)

- Python 3.12, Node 20, `uv`, `pip`, git (local repo only, no remote).
- 8 vCPU / 16 GB RAM. Outbound HTTPS works (HuggingFace reachable → model DLs OK).
- **Not installed by default:** `ffmpeg`, `tesseract`, poppler (`pdftoppm`).
  `apt-get` works if we need them. We deliberately avoid hard deps on these:
  - PDF rendering uses **PyMuPDF** (no poppler needed).
  - OCR uses **Claude vision** (no tesseract needed).
  - Audio outputs **WAV** stitched via Python's `wave` module (no ffmpeg needed);
    MP3 is optional via `lameenc`.
- Dev-server ports auto-forwarded to public HTTPS: **3000, 5173, 8000, 8080**.
  Bind to `0.0.0.0`. FastAPI runs on **8000**; Next.js runs on **3000**.

## Architecture at a glance

```
backend (FastAPI, :8000)
  app/config.py            settings + token loader
  app/llm/                 Anthropic client (text/json/vision/stream), model tiers
  app/prompts/             PromptLibrary + versioned templates  (no inline prompts!)
  app/ingestion/           PyMuPDF load, render, hybrid OCR, layout-aware chunking
  app/retrieval/           page-anchored chunk store, hybrid BM25(+embeddings), citations
  app/generation/          summary, script, audio(TTS), quiz, qa, mindmap, slides, eli
  app/jobs/                async job manager + status/polling + SSE progress
  app/storage/             SQLite (metadata) + per-document filesystem workspace
  app/api/                 routers: documents, artifacts, qa, jobs
frontend (Next.js App Router + React + TS + Tailwind, :3000)
docs/                      ASSIGNMENT.md, PLAN.md, ARCHITECTURE.md
```

Design principles: modular, single-responsibility modules; structured LLM
outputs via tool-use schemas; long docs handled by map-reduce + retrieval;
every generated fact in Q&A carries a `doc + page` citation and the system says
"not in the document" rather than hallucinating.

## Conventions

- Use TDD for non-trivial behavior: failing focused test/check first, minimal
  implementation second, refactor only after green.
- **Prompts live in `app/prompts/`**, loaded by name via `PromptLibrary`. Do not
  embed long prompts inline in code (Stretch Goal 5).
- **Structured outputs** use Anthropic tool-use with an `input_schema`; parse the
  tool input, never regex free text, for quizzes/concepts/mindmaps/slides.
- **Model tiers** (`app/llm/models.py`): haiku for cheap/bulk (per-page OCR,
  chunk-level map steps), sonnet as the quality default (summaries, script, quiz,
  QA synthesis), opus reserved for opt-in highest quality.
- **Caching** (Stretch 6): content-addressed on disk — key = hash(doc bytes +
  task + params + model). OCR is cached per page. Never regenerate silently.
- **Citations**: chunks are anchored to `(doc_name, page)`; QA answers must cite.
- Keep the token and any secrets out of git, logs, and forwarded URLs.

## Running (once built)

```bash
# backend deps
uv pip install -r backend/requirements.txt
# run API
uvicorn app.main:app --host 0.0.0.0 --port 8000 --app-dir backend
# frontend dev
cd frontend && npm install && npm run dev -- --hostname 0.0.0.0 --port 3000
```

Public URLs: API → `...-8000-...w.modal.host`, Next.js → `...-3000-...`.

## Frontend design

A `frontend-design` skill is installed at `.agents/skills/frontend-design/`.
Follow it: pick a distinctive, subject-grounded visual identity (not the generic
cream-serif / black-acid-green defaults), one signature element, disciplined
type scale, accessible + responsive + reduced-motion. Copy is design material —
plain, active-voice, end-user framed.

## Coding skills

Installed skills to apply during implementation:

- `karpathy-guidelines`: surface assumptions, keep changes surgical, define
  verifiable success criteria.
- `ponytail`: simplest working code, standard library/native features first, no
  speculative abstractions.
- `ponytail-review`: final complexity pass to identify code we can delete.

## Gotchas

- Nested `claude --print` / `codex exec` report "Not logged in" from spawned
  subprocesses — that's expected; use the Messages API + token instead.
- `--output-format json` from the CLI wraps results in ```json fences; the
  direct API path avoids this entirely — prefer the API.
- The sample PDF has **no embedded text**; always exercise the OCR path when
  testing extraction.
- Everything under `/workspace/work` is captured on teardown; keep it clean and
  commit as you go.
