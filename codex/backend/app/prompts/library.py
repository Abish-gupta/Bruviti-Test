"""Prompt library: load named Jinja2 templates from ``prompts/templates``.

Prompts are treated as versioned assets, not string literals scattered through
the code. A template file may contain two named blocks so a single file holds
both the system prompt and the user prompt for a task:

    {% block system %} ... {% endblock %}
    {% block user %} ... {% endblock %}

``render(name, **vars)`` returns ``(system, user)``. Files without a ``system``
block yield ``system=None``.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from app.config import PROMPTS_DIR


@dataclass(frozen=True)
class Prompt:
    system: str | None
    user: str


class PromptLibrary:
    def __init__(self, templates_dir=PROMPTS_DIR) -> None:
        self._env = Environment(
            loader=FileSystemLoader(str(templates_dir)),
            autoescape=select_autoescape(enabled_extensions=(), default=False),
            undefined=StrictUndefined,
            trim_blocks=True,
            lstrip_blocks=True,
            keep_trailing_newline=False,
        )

    def render(self, name: str, **variables) -> Prompt:
        template = self._env.get_template(f"{name}.jinja")
        context = template.new_context(vars=variables)

        def _block(block_name: str) -> str | None:
            block = template.blocks.get(block_name)
            if block is None:
                return None
            return "".join(block(context)).strip()

        system = _block("system")
        user = _block("user")
        if user is None:
            # No explicit blocks: the whole template is the user prompt.
            user = template.render(**variables).strip()
        return Prompt(system=system, user=user)

    def list_prompts(self) -> list[str]:
        return sorted(
            n[: -len(".jinja")]
            for n in self._env.list_templates()
            if n.endswith(".jinja")
        )


@lru_cache(maxsize=1)
def get_prompts() -> PromptLibrary:
    return PromptLibrary()
