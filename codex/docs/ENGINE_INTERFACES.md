# Engine Interfaces (backend engine → API layer)

The API/jobs layer consumes these engine functions. Signatures here are stable;
if one must change, it's called out in a commit. All are in
`backend/app/...` and safe to import from routes.

## Ingestion
- `ingestion.pipeline.ingest_document(doc_id, *, progress=cb) -> dict`
  Renders → hybrid OCR (embedded text or Claude vision) → page-anchored chunks →
  persists `extract.json` / `chunks.json`, marks the document `ready`.
  `progress(fraction: float, message: str)` is called throughout. Returns
  `{num_pages, ocr_pages, embedded_pages, num_chunks, text_chars}`.

## Generation (all async, take an `LLMClient` from `app.llm.get_llm()`)
- `generation.summary.generate_summary(llm, doc_id, doc_name) -> {executive_summary, key_concepts:[{term,explanation}], takeaways:[str]}`  (map-reduce; scales to long docs)
- `generation.quiz.generate_quiz(llm, doc_name, content, *, n=10) -> {questions:[{question, options[4], answer_index, explanation}]}`
- `generation.script.generate_script(llm, doc_name, content, *, target_turns=20) -> {title, turns:[{speaker,text}], hosts:[HOST_A,HOST_B]}`
- `generation.audio.generate_audio(script: dict, output_path: Path) -> {kind, filename, content_type:"audio/wav", bytes, duration_seconds, tts, voices}`  (two-voice Piper TTS; degrades to a valid silent WAV)
- `generation.context.full_text(doc_id) -> str`  (page-marked text; use as `content` for quiz/script on small docs)

### Stretch generators (same pattern)
- `generation.mindmap.generate_mindmap(llm, doc_name, content) -> {title, root, mermaid, nodes}`
- `generation.slides.generate_slides(llm, doc_name, content) -> {title, slides:[{title, bullets[]}]}`
- `generation.eli.generate_eli(llm, doc_name, content) -> {beginner, intermediate, expert}`

## Q&A (grounded, cited, multi-document, conflict-aware)
- `generation.qa.answer(llm, question, doc_ids:list[str], *, top_k=None) -> QAResult`
  `QAResult`: `question, answer, grounded(bool), cited:[Source], retrieved:[Source], conflicts:[dict]`.
  - `Source`: `n, doc_id, doc_name, page, pages, text, score`; `.page_label`, `.brief()`.
  - `conflicts`: `[{summary, positions:[{n, doc_name, page_label, claim}]}]` — only
    cross-document, multi-sided disagreements. **New — expose in the QA response.**
  - Works for one or many `doc_ids` (multi-doc needs no special call).
- `generation.qa.stream_answer(llm, question, doc_ids, *, top_k=None) -> async iterator of events`
  Events: `{"type":"sources","sources":[brief]}`, `{"type":"token","text":str}`,
  `{"type":"done","grounded":bool,"citations":[brief]}`. Wrap as SSE for a
  streaming answer endpoint.

## Notes
- Honest not-found: when the corpus can't answer, `answer` is the sentinel
  `qa.NOT_FOUND` and `grounded=False`.
- Models auto-fall-back to haiku on 429 (subscription plan throttles sonnet).
