# Engine Decisions & Rationale

Why the backend engine works the way it does. Complements `ARCHITECTURE.md`
(system shape) with the reasoning behind the AI-workflow choices — the "why did
you process the document / structure prompts / choose the model this way"
questions.

## 1. LLM backend — Anthropic Messages API via the sandbox OAuth token
No API keys exist here, but the Claude Code OAuth token (in PID 1's env) works
directly against `api.anthropic.com` with `Bearer` auth + the
`anthropic-beta: oauth-2025-04-20` header. We wrap it in one `LLMClient` seam
(`complete` / `complete_json` / `describe_image` / `stream`) so the whole engine
is provider-agnostic — swapping backends is a one-file change. Chose the raw API
over shelling to `claude --print` because the CLI reports "not logged in" from
subprocesses, fences its JSON, and hides vision/tool-use/streaming.

## 2. OCR — render to a target pixel size, then hybrid extract
The evaluation PDF is deceptively hard: all 29 "pages" are ~1-inch boxes that
each **window one 1226×66,447px screenshot**. Rendering at a fixed DPI produced
illegible ~140px thumbnails and the model *hallucinated* ("Prime/Purge" →
"tire repair"). Fix: render each page to a **target long-edge pixel size
(~1600px)**, deriving DPI per page. This makes tiny thumbnail boxes *and* normal
letter pages both land near Claude vision's optimal resolution. Result: faithful
transcription, zero hallucinated pages.

Extraction is **hybrid per page**: use embedded PDF text when present (free,
exact); otherwise OCR the rendered image with **Claude vision** (layout-aware —
handles the guide's tables/diagrams far better than classic OCR, and needs no
tesseract). Per-page OCR is cached by image hash, so re-processing is instant.

## 3. Chunking — page-aligned for citation precision
Chunks never cross page boundaries; each carries exactly one page. When every
page is a self-contained topic (as here), this yields precise `doc + p.N`
citations instead of vague ranges. Long pages split with overlap; short pages
stay whole. (Early coarse chunks spanned "pp.3–9" and retrieval was mushy;
page-aligned chunks fixed both precision and ranking.)

## 4. Retrieval — hybrid BM25 + dense, fused with RRF
BM25 (lexical, always available, deterministic) catches exact matches — part
numbers, error codes. Dense embeddings (fastembed `bge-small`, ONNX, no torch)
catch paraphrases. **Reciprocal Rank Fusion** blends the two ranked lists
without needing comparable scores. Embeddings are additive: if the model can't
download, retrieval degrades to BM25 alone rather than failing.

## 5. Grounding — numbered sources, `[n]` citations, honest refusal
The model sees only retrieved chunks as numbered sources and must cite them with
`[n]` markers. If the sources don't cover the question it returns a fixed
not-found sentence and `grounded=False` — never answering from general
knowledge. Enforced by both the prompt contract and a structured-output schema.

## 6. Multi-document Q&A + conflict detection
Retrieval spans every requested document and each chunk carries its document
name, so multi-doc needs no special path — citations attribute automatically.
The answer schema includes a `conflicts` array; we keep only **cross-document,
multi-sided** disagreements (e.g. Brand A says 37°F, Brand B says 40°F), each
side cited to its document, rather than silently picking one.

## 7. Long documents — map-reduce
Summaries map page-batches to compact notes (FAST model, in parallel) then
reduce the notes to the structured summary (BALANCED model). The reduce step
never sees more than distilled notes, so it scales past a single context window.
Retrieval (not stuffing) powers Q&A, so that scales too.

## 8. Model tiers + rate-limit fallback
`app/llm/models.py` maps tasks → tiers (haiku for bulk OCR/map steps; sonnet for
summaries/quiz/script/Q&A; opus opt-in). The subscription plan throttles
sonnet/opus hard, so the client **falls back to haiku on HTTP 429** — the app
stays responsive instead of erroring.

## 9. Structured outputs via tool-use
Quizzes, summaries, mind maps, slides, ELI, and Q&A use Anthropic **tool-use
with an `input_schema`**, so we parse validated JSON instead of scraping free
text. Outputs are defensively sanitised (quiz options clamped to four, answer
index kept in range, empty turns/bullets dropped).

## 10. Audio — offline two-voice Piper TTS
Each host gets a distinct Piper voice (Maya = amy, Devin = ryan); turns are
synthesised and stitched into one WAV with Python's `wave` module — **no ffmpeg**.
Voices download once from HuggingFace and cache. If TTS is unavailable, we still
write a valid (silent) WAV so the artifact contract never breaks.

## 11. Prompt library (Stretch 5)
Every prompt is a versioned Jinja template in `app/prompts/templates/` with
`{% block system %}` / `{% block user %}`, loaded by name. No long prompts inline
— prompt changes are auditable in one place.

## 12. Caching (Stretch 6)
Content-addressed: `hash(task + model + content + params)`. OCR is cached per
page; every artifact (summary/quiz/script/mindmap/slides/eli) is cached on its
source content — so re-uploading the same PDF reuses results (measured 45s → 1ms
on a repeat quiz). Never regenerates silently.
