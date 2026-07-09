# Assignment — Document Intelligence Studio

> Verbatim reference of the brief, kept in-repo so decisions trace back to
> requirements. Source: interview workspace assignment page.

## Objective
Build a document intelligence application that turns uploaded PDFs into
reviewable learning artifacts: summaries, conversational scripts, audio,
quizzes, and source-grounded follow-up answers. Expose **both a web UI and
REST APIs**. Evaluators may use an **image-based / scanned PDF**, so OCR and
layout-aware extraction are part of the evaluation.

## Core product loop
Upload PDF(s) → process/extract → generate artifacts → review → ask grounded
follow-ups → download.

## Functional requirements
1. **Upload PDF** — one or more; long docs (tens of pages); scanned PDFs.
   Handling documents beyond a model's context window is evaluated.
2. **Executive Summary** — Executive Summary + Key Concepts + Important Takeaways.
3. **Conversational Script** — natural two-person discussion (NotebookLM-style),
   explains/simplifies, sounds conversational, does not read the document.
4. **Audio Generation** — TTS of the conversation → MP3/WAV/playable format.
5. **Quiz Generator** — 10 MCQs + correct answers + short explanations; test
   understanding, not memorization.
6. **Downloadable Outputs** — summary, script, quiz, audio.
7. **Grounded Follow-up Q&A** — answer using **only** the document; **cite**
   sources (doc name + page/section); **decline/flag** when the answer isn't in
   the document. (Core evaluation criterion.)
8. **Multi-Document Q&A** — retrieve/answer across a corpus; cite the specific
   document per part; **surface conflicts** when documents disagree.

## Stretch goals
1. Mind map (Mermaid/Markdown/JSON/interactive).
2. Presentation outline (exportable = bonus).
3. Explain Like I'm… (Beginner / Intermediate / Expert).
4. Background processing (job → poll status → completed).
5. Prompt library (reusable, not inline).
6. Caching (avoid regeneration).

## Evaluation
System design (architecture, modularity, separation, extensibility) · Code
quality · AI-workflow design (prompt engineering, orchestration, structured
outputs, long-doc handling, retrieval/grounding/citation accuracy, honest
unanswerable handling) · UX (ease, responsiveness, error handling) · Engineering
decisions & rationale · Documentation.

## Bonus
OCR · streaming · citations · Docker · auth · logging · monitoring · automated
tests · CI/CD · thoughtful UI/UX · performance.

## Deliverables
Source code · README (setup, run, deps, config, known limitations) ·
Architecture doc (1–2 pages) · 5–10 min demo video.

Time: recommended 6–8 hours; not all stretch goals expected; thoughtful
engineering valued over feature count.

## Provided sample
`RefrigeratorTSGuide.pdf` — 29 pages, **fully scanned images, zero embedded
text** (verified). Exercises the OCR path by design.
