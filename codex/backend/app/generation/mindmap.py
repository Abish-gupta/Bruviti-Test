"""Mind map generation: a flat node list → tree + Mermaid + Markdown outline.

The model returns nodes as ``{id, parent_id, label}`` (robust — no fragile
nested JSON). We assemble the hierarchy deterministically and render it three
ways so the frontend can pick: an interactive tree (JSON), a Mermaid ``mindmap``
diagram, and a Markdown outline.
"""

from __future__ import annotations

import re

from app.generation._cache import cached
from app.generation.schemas import MINDMAP_SCHEMA
from app.llm import LLMClient
from app.prompts import get_prompts

_MERMAID_UNSAFE = re.compile(r"[()\[\]{}\"#;]")


def _clean(label: str) -> str:
    return _MERMAID_UNSAFE.sub(" ", " ".join(str(label).split())).strip() or "…"


def _build_tree(title: str, nodes: list[dict]) -> dict:
    """Assemble a nested {label, children} tree from flat nodes (cycle-safe)."""
    ids = {str(n.get("id")) for n in nodes if n.get("id")}
    children: dict[str, list[dict]] = {}
    roots: list[dict] = []
    for n in nodes:
        if not n.get("id") or not str(n.get("label", "")).strip():
            continue
        parent = str(n.get("parent_id", "")).strip()
        if parent and parent in ids and parent != str(n["id"]):
            children.setdefault(parent, []).append(n)
        else:
            roots.append(n)

    def subtree(node: dict, seen: set[str]) -> dict:
        nid = str(node["id"])
        seen = seen | {nid}
        kids = [subtree(c, seen) for c in children.get(nid, []) if str(c["id"]) not in seen]
        return {"label": _clean(node["label"]), "children": kids}

    root_children = [subtree(r, set()) for r in roots]
    # If the model already produced a single root, use it; else wrap in the title.
    if len(root_children) == 1:
        return root_children[0]
    return {"label": _clean(title), "children": root_children}


def _to_mermaid(tree: dict) -> str:
    lines = ["mindmap"]

    def walk(node: dict, depth: int) -> None:
        indent = "  " * (depth + 1)
        shape = f"root(({node['label']}))" if depth == 0 else node["label"]
        lines.append(f"{indent}{shape}")
        for child in node["children"]:
            walk(child, depth + 1)

    walk(tree, 0)
    return "\n".join(lines)


def _to_markdown(tree: dict) -> str:
    lines: list[str] = []

    def walk(node: dict, depth: int) -> None:
        if depth == 0:
            lines.append(f"# {node['label']}")
        else:
            lines.append(f"{'  ' * (depth - 1)}- {node['label']}")
        for child in node["children"]:
            walk(child, depth + 1)

    walk(tree, 0)
    return "\n".join(lines)


def build_mindmap(title: str, nodes: list[dict]) -> dict:
    tree = _build_tree(title, nodes)
    return {"title": title, "tree": tree, "mermaid": _to_mermaid(tree), "markdown": _to_markdown(tree)}


async def generate_mindmap(llm: LLMClient, doc_name: str, content: str) -> dict:
    prompt = get_prompts().render("mindmap", doc_name=doc_name, content=content)

    async def call() -> dict:
        return await llm.complete_json(
            prompt.user,
            schema=MINDMAP_SCHEMA,
            tool_name="emit_mindmap",
            task="mindmap",
            system=prompt.system,
            max_tokens=3000,
        )

    async def produce() -> dict:
        data = await call()
        if not data.get("nodes"):  # rare empty completion → one retry
            data = await call()
        return build_mindmap(str(data.get("title", doc_name)).strip(), data.get("nodes", []))

    return await cached("mindmap", (doc_name, content), produce)
