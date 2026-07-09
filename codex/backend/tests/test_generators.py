"""Unit tests for generator output shaping, sanitisation, and caching.

These use a FakeLLM so they are fast and deterministic — they verify how each
generator shapes/validates model output and that identical inputs are cached.
Each test uses unique content so the shared on-disk cache never cross-talks.
"""

import pytest

from tests._fakes import FakeLLM

from app.generation.eli import generate_eli
from app.generation.quiz import generate_quiz
from app.generation.script import generate_script
from app.generation.slides import generate_slides


@pytest.mark.asyncio
async def test_slides_filters_empty_titles_and_bullets():
    llm = FakeLLM(json_response={
        "title": "Deck",
        "slides": [
            {"title": "Intro", "bullets": ["a", "  ", "b"]},
            {"title": "  ", "bullets": ["dropped"]},  # no title → dropped
        ],
    })
    out = await generate_slides(llm, "doc-slides-1.pdf", "content slides one")
    assert out["title"] == "Deck"
    assert len(out["slides"]) == 1
    assert out["slides"][0]["bullets"] == ["a", "b"]


@pytest.mark.asyncio
async def test_eli_returns_three_levels():
    llm = FakeLLM(json_response={"beginner": "b", "intermediate": "i", "expert": "e"})
    out = await generate_eli(llm, "doc-eli-1.pdf", "content eli one")
    assert out == {"beginner": "b", "intermediate": "i", "expert": "e"}


@pytest.mark.asyncio
async def test_quiz_sanitizes_options_and_answer_index():
    llm = FakeLLM(json_response={"questions": [
        {"question": "Q1", "options": ["a", "b", "c", "d", "e"], "answer_index": 9, "explanation": "x"},
        {"question": "Q2", "options": ["only-one"], "answer_index": 0, "explanation": "y"},  # too few → dropped
    ]})
    out = await generate_quiz(llm, "doc-quiz-1.pdf", "content quiz one", n=10)
    assert len(out["questions"]) == 1
    q = out["questions"][0]
    assert len(q["options"]) == 4          # clamped to four
    assert q["answer_index"] == 0          # out-of-range → 0


@pytest.mark.asyncio
async def test_script_drops_empty_turns_and_sets_hosts():
    llm = FakeLLM(json_response={"title": "Show", "turns": [
        {"speaker": "Maya", "text": "Hi"},
        {"speaker": "Devin", "text": "   "},  # empty → dropped
    ]})
    out = await generate_script(llm, "doc-script-1.pdf", "content script one")
    assert len(out["turns"]) == 1
    assert out["hosts"] == ["Maya", "Devin"]


@pytest.mark.asyncio
async def test_generation_is_cached():
    llm = FakeLLM(json_response={"beginner": "b", "intermediate": "i", "expert": "e"})
    content = "unique-content-for-cache-test"
    await generate_eli(llm, "doc-cache.pdf", content)
    await generate_eli(llm, "doc-cache.pdf", content)
    assert llm.json_calls == 1  # second call served from cache
