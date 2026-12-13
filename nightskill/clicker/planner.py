"""The model call: a screenshot and a task go in, one structured Step comes out."""

from __future__ import annotations

import os
from typing import Awaitable, Callable

from langchain_core.messages import HumanMessage, SystemMessage

from .actions import Step

DEFAULT_MODEL = "claude-haiku-5-5"

SYSTEM_PROMPT = """You operate a computer by looking at one screenshot at a time.
Each turn you return exactly one step toward the user's task.

Rules:
- Coordinates are pixels on the screenshot you are shown, with origin at the top left.
- If the screen shows a CAPTCHA, a bot check, human verification, or a Cloudflare or Turnstile
  challenge, return kind needs_human. Never click, solve or go around such a check.
- If the task is complete, return kind done and say what you see in reason.
- If the page is blank, unstyled or still loading after two waits, or the controls the task needs are not
  visible, return kind give_up and explain in reason. Do not keep waiting or scrolling.
- Use needs_human only when a person must act, for example a login or a decision only they can make.
- Set risky to true for any step that submits, pays, buys, deletes, sends, publishes or changes
  account or security settings. Do not take a risky step unless the task asks for exactly that.
- Never type passwords, card numbers or personal data unless the task text contains them.
- If your last step did not work, try a different target instead of repeating it.
"""

Planner = Callable[[str, str, list[str], int, int], Awaitable[Step]]

DEFAULT_MODEL_SPEC = f"anthropic:{DEFAULT_MODEL}"


def step_prompt(task: str, history: list[str], width: int, height: int) -> str:
    recent = "\n".join(history[-8:]) or "(none yet)"
    return (
        f"Task: {task}\n"
        f"Screenshot size: {width}x{height} pixels.\n"
        f"Recent steps:\n{recent}\n"
        "Return the next step."
    )


def image_message(image_b64: str, text: str) -> HumanMessage:
    return HumanMessage(
        content=[
            # LangChain's standard image block, translated by each provider's integration.
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_b64}"}},
            {"type": "text", "text": text},
        ]
    )


def make_planner(chat_model) -> Planner:
    """Build a planner from any LangChain chat model that accepts images.

    The graph only sees the Planner callable, so the model can be swapped
    without touching the loop, the safety rules or the driver.
    """
    llm = chat_model.with_structured_output(Step)

    async def plan(task: str, image_b64: str, history: list[str], width: int, height: int) -> Step:
        message = image_message(image_b64, step_prompt(task, history, width, height))
        result = await llm.ainvoke([SystemMessage(content=SYSTEM_PROMPT), message])
        if not isinstance(result, Step):
            raise TypeError(f"model returned {type(result).__name__}, expected Step")
        return result

    return plan


def make_model_planner(model_spec: str | None = None) -> tuple[str, Planner]:
    """Build a planner from 'provider:model', for example anthropic:claude-haiku-5-5.

    Uses AUTOCLICKER_MODEL when no spec is given, and the Anthropic key from the
    environment for the anthropic provider. Returns the spec too, so the caller can show it.
    """
    from langchain.chat_models import init_chat_model

    spec = model_spec or os.getenv("AUTOCLICKER_MODEL") or DEFAULT_MODEL_SPEC
    if ":" not in spec:
        spec = f"anthropic:{spec}"
    provider = spec.split(":", 1)[0]
    kwargs: dict = {"max_tokens": 600}
    if provider == "anthropic":
        api_key = os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_APP_API_KEY")
        if not api_key:
            raise RuntimeError("set ANTHROPIC_API_KEY (or ANTHROPIC_APP_API_KEY) to use the ai mode")
        kwargs["api_key"] = api_key
    chat_model = init_chat_model(spec, **kwargs)
    return spec, make_planner(chat_model)


def make_anthropic_planner(model: str | None = None) -> Planner:
    """Kept for callers that only use Anthropic. Defaults to Claude Haiku."""
    return make_model_planner(f"anthropic:{model}" if model else None)[1]


def make_nightskill_planner(ctx) -> Planner:
    """The planner used by the pipeline: nightskill's model layer, so the role's model, budget and cost tracking apply.

    ctx is a nightskill CallContext whose role names the model in config/models.yaml (screen_agent, Claude Haiku).
    """
    from nightskill.models.llm import invoke

    async def plan(task: str, image_b64: str, history: list[str], width: int, height: int) -> Step:
        messages = [SystemMessage(content=SYSTEM_PROMPT), image_message(image_b64, step_prompt(task, history, width, height))]
        _, parsed = await invoke(ctx, messages, schema=Step)
        if parsed is None:
            raise RuntimeError("the model returned no step")
        return parsed

    return plan
