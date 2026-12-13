"""The model call: a screenshot and a task go in, one structured Step comes out."""

from __future__ import annotations

import os
from typing import Callable

from .actions import Step

DEFAULT_MODEL = "claude-haiku-5-5"

SYSTEM_PROMPT = """You operate a computer by looking at one screenshot at a time.
Each turn you return exactly one step toward the user's task.

Rules:
- Coordinates are pixels on the screenshot you are shown, with origin at the top left.
- If the screen shows a CAPTCHA, a bot check, human verification, or a Cloudflare or Turnstile
  challenge, return kind needs_human. Never click, solve or go around such a check.
- If the task is complete, return kind done and say what you see in reason.
- Set risky to true for any step that submits, pays, buys, deletes, sends, publishes or changes
  account or security settings. Do not take a risky step unless the task asks for exactly that.
- Never type passwords, card numbers or personal data unless the task text contains them.
- If your last step did not work, try a different target instead of repeating it.
"""

Planner = Callable[[str, str, list[str], int, int], Step]


def make_anthropic_planner(model: str | None = None) -> Planner:
    """Build a planner backed by Claude Haiku (or AUTOCLICKER_MODEL)."""
    from langchain_anthropic import ChatAnthropic
    from langchain_core.messages import HumanMessage, SystemMessage

    api_key = os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_APP_API_KEY")
    if not api_key:
        raise RuntimeError("set ANTHROPIC_API_KEY (or ANTHROPIC_APP_API_KEY) to use the ai mode")

    llm = ChatAnthropic(
        model=model or os.getenv("AUTOCLICKER_MODEL", DEFAULT_MODEL),
        api_key=api_key,
        max_tokens=600,
    ).with_structured_output(Step)

    def plan(task: str, image_b64: str, history: list[str], width: int, height: int) -> Step:
        recent = "\n".join(history[-8:]) or "(none yet)"
        message = HumanMessage(
            content=[
                {
                    "type": "text",
                    "text": (
                        f"Task: {task}\n"
                        f"Screenshot size: {width}x{height} pixels.\n"
                        f"Recent steps:\n{recent}\n"
                        "Return the next step."
                    ),
                },
                {
                    "type": "image",
                    "source": {"type": "base64", "media_type": "image/png", "data": image_b64},
                },
            ]
        )
        result = llm.invoke([SystemMessage(content=SYSTEM_PROMPT), message])
        if not isinstance(result, Step):
            raise TypeError(f"model returned {type(result).__name__}, expected Step")
        return result

    return plan
