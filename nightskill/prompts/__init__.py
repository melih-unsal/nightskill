"""Versioned prompt files.

Prompts live in `nightskill/prompts/<name>.<version>.md` so the community can
improve them in pull requests without touching code. Each file is a Jinja2
template. `NIGHTSKILL_PROMPT_<NAME>=v2` selects another version.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from jinja2 import Environment, StrictUndefined

PROMPTS_DIR = Path(__file__).parent
_env = Environment(undefined=StrictUndefined, keep_trailing_newline=True, trim_blocks=True, lstrip_blocks=True)


def prompt_version(name: str) -> str:
    return os.environ.get(f"NIGHTSKILL_PROMPT_{name.upper()}", "v1")


@lru_cache
def _template(name: str, version: str):  # noqa: ANN202
    path = PROMPTS_DIR / f"{name}.{version}.md"
    text = path.read_text()
    # Lines starting with "%%" are comments for prompt authors, not sent to the model.
    text = "\n".join(line for line in text.splitlines() if not line.startswith("%%"))
    return _env.from_string(text)


def render(name: str, **variables: object) -> str:
    return _template(name, prompt_version(name)).render(**variables).strip()
