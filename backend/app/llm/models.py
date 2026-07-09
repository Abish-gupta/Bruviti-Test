"""Model tiers and per-task model selection.

Keeping this in one place means cost/quality tuning is a single-file change.
The mapping expresses intent ("this task wants the cheap bulk model") rather
than hard-coding model ids across the codebase.
"""

from __future__ import annotations

from enum import Enum


class ModelTier(str, Enum):
    """Cost/quality tiers, mapped to concrete model ids below."""

    FAST = "fast"        # cheap, high-volume: per-page OCR, map-step summaries
    BALANCED = "balanced"  # quality default: summaries, script, quiz, Q&A
    DEEP = "deep"        # opt-in highest quality


# Concrete model ids. Update here if model names change.
_TIER_TO_MODEL: dict[ModelTier, str] = {
    ModelTier.FAST: "claude-haiku-4-5-20251001",
    ModelTier.BALANCED: "claude-sonnet-4-5",
    ModelTier.DEEP: "claude-opus-4-1",
}

# Task → tier. New generation tasks register their preferred tier here.
_TASK_TO_TIER: dict[str, ModelTier] = {
    "ocr": ModelTier.FAST,
    "summary_map": ModelTier.FAST,
    "summary_reduce": ModelTier.BALANCED,
    "quiz": ModelTier.BALANCED,
    "script": ModelTier.BALANCED,
    "qa": ModelTier.BALANCED,
    "conflict": ModelTier.BALANCED,
    "mindmap": ModelTier.BALANCED,
    "slides": ModelTier.BALANCED,
    "eli": ModelTier.BALANCED,
}


def model_for(task: str, *, tier: ModelTier | None = None) -> str:
    """Resolve a concrete model id for a task, or an explicit tier override."""
    if tier is not None:
        return _TIER_TO_MODEL[tier]
    resolved = _TASK_TO_TIER.get(task, ModelTier.BALANCED)
    return _TIER_TO_MODEL[resolved]


def model_for_tier(tier: ModelTier) -> str:
    return _TIER_TO_MODEL[tier]
