"""JSON Schemas for structured LLM outputs (Anthropic tool-use ``input_schema``).

Centralised so the shape of every structured artifact is visible in one place
and reused by generators and API response models.
"""

from __future__ import annotations

QA_ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {
            "type": "string",
            "description": (
                "The answer in prose, with inline [n] citations to the numbered "
                "sources. If the sources don't contain the answer, this must be "
                "exactly the not-found sentence."
            ),
        },
        "grounded": {
            "type": "boolean",
            "description": "True if the answer is supported by the sources; false if not found.",
        },
        "conflicts": {
            "type": "array",
            "description": "Points where sources disagree. Empty if none.",
            "items": {
                "type": "object",
                "properties": {
                    "summary": {"type": "string", "description": "What the disagreement is about."},
                    "positions": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "source": {"type": "integer", "description": "Source number [n]."},
                                "claim": {"type": "string", "description": "What that source says."},
                            },
                            "required": ["source", "claim"],
                        },
                    },
                },
                "required": ["summary", "positions"],
            },
        },
    },
    "required": ["answer", "grounded", "conflicts"],
}

SUMMARY_SCHEMA = {
    "type": "object",
    "properties": {
        "executive_summary": {
            "type": "string",
            "description": "3–5 sentence overview of what the document is and covers.",
        },
        "key_concepts": {
            "type": "array",
            "description": "The core ideas a reader must understand.",
            "items": {
                "type": "object",
                "properties": {
                    "term": {"type": "string"},
                    "explanation": {"type": "string"},
                },
                "required": ["term", "explanation"],
            },
        },
        "takeaways": {
            "type": "array",
            "description": "Actionable or memorable points.",
            "items": {"type": "string"},
        },
    },
    "required": ["executive_summary", "key_concepts", "takeaways"],
}

QUIZ_SCHEMA = {
    "type": "object",
    "properties": {
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question": {"type": "string"},
                    "options": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Exactly four options.",
                    },
                    "answer_index": {
                        "type": "integer",
                        "description": "0-based index of the correct option.",
                    },
                    "explanation": {"type": "string"},
                },
                "required": ["question", "options", "answer_index", "explanation"],
            },
        }
    },
    "required": ["questions"],
}

MINDMAP_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "nodes": {
            "type": "array",
            "description": "Flat node list forming a tree via parent_id.",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string", "description": "Short unique id, e.g. n1."},
                    "parent_id": {"type": "string", "description": "Parent's id; empty for the root."},
                    "label": {"type": "string", "description": "Concise node text."},
                },
                "required": ["id", "label"],
            },
        },
    },
    "required": ["title", "nodes"],
}

SLIDES_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "slides": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "bullets": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["title", "bullets"],
            },
        },
    },
    "required": ["title", "slides"],
}

ELI_SCHEMA = {
    "type": "object",
    "properties": {
        "beginner": {"type": "string", "description": "Plain-language, for a curious newcomer."},
        "intermediate": {"type": "string", "description": "For someone with some domain familiarity."},
        "expert": {"type": "string", "description": "Precise and technical, assumes expertise."},
    },
    "required": ["beginner", "intermediate", "expert"],
}

SCRIPT_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "turns": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "speaker": {"type": "string", "description": "Host name (one of the two)."},
                    "text": {"type": "string"},
                },
                "required": ["speaker", "text"],
            },
        },
    },
    "required": ["title", "turns"],
}
