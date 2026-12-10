"""Vision fallback: locate UI elements from a screenshot with a vision model.

Used only when the accessibility tree is missing or useless (canvas apps,
custom widgets), or when an agent explicitly decides to look at the screen.
Every use is logged, emitted as a `vision` event and counted in the cost panel,
because it is the expensive path.
"""

from __future__ import annotations

import base64
import io
import math
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from nightskill.drivers.base import Element
from nightskill.events import emit
from nightskill.log import get_logger
from nightskill.prompts import render
from nightskill.models.llm import CallContext, invoke

log = get_logger(__name__)

# Standard vision tier limits; the safe choice for every provider.
MAX_EDGE, MAX_TOKENS = 1568, 1568


def resized_size(width: int, height: int, max_edge: int = MAX_EDGE, max_tokens: int = MAX_TOKENS) -> tuple[int, int]:
    def fits(w: int, h: int) -> bool:
        return (
            math.ceil(w / 28) * 28 <= max_edge
            and math.ceil(h / 28) * 28 <= max_edge
            and math.ceil(w / 28) * math.ceil(h / 28) <= max_tokens
        )

    if fits(width, height):
        return width, height
    if height > width:
        h, w = resized_size(height, width, max_edge, max_tokens)
        return w, h
    aspect = width / height
    lo, hi = 1, width
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if fits(mid, max(round(mid / aspect), 1)):
            lo = mid
        else:
            hi = mid
    return lo, max(round(lo / aspect), 1)


def prepare_image(png: bytes) -> tuple[str, float, float, tuple[int, int]]:
    """Resize to the size the model will use. Returns (b64, scale_x, scale_y, size)."""
    from PIL import Image

    img = Image.open(io.BytesIO(png)).convert("RGB")
    w, h = img.size
    nw, nh = resized_size(w, h)
    if (nw, nh) != (w, h):
        img = img.resize((nw, nh))
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode(), w / nw, h / nh, (nw, nh)


class VisionElement(BaseModel):
    label: str = Field(description="Visible text or a short description of the control")
    role: str = Field(description="button, menu item, text field, checkbox, link, tab, icon or other")
    x: int = Field(description="left edge in pixels")
    y: int = Field(description="top edge in pixels")
    width: int
    height: int


class VisionScreen(BaseModel):
    summary: str = Field(description="One sentence: what screen or dialog this is")
    elements: list[VisionElement] = Field(description="Interactive controls you can see, at most 40")


class VisionLocation(BaseModel):
    found: bool
    x: int = Field(0, description="center x in pixels")
    y: int = Field(0, description="center y in pixels")
    confidence: float = Field(0.0, description="0 to 1")
    note: str = ""


def _image_message(b64: str, text: str) -> HumanMessage:
    return HumanMessage(
        content=[
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
            {"type": "text", "text": text},
        ]
    )


def _system() -> str:
    return render("vision", mode="system")


async def describe_screen(png: bytes, ctx: CallContext, question: str = "") -> tuple[str, list[Element]]:
    b64, sx, sy, (w, h) = prepare_image(png)
    prompt = render("vision", mode="describe", width=w, height=h, question=question)
    vctx = CallContext(**{**ctx.__dict__, "role": "vision_fallback", "vision": True})
    _, parsed = await invoke(vctx, [SystemMessage(content=_system()), _image_message(b64, prompt)], schema=VisionScreen)
    if parsed is None:
        return "vision model returned no parsable answer", []
    elements = []
    for i, ve in enumerate(parsed.elements[:40], start=1):
        elements.append(
            Element(
                id=f"v{i}",
                role=ve.role,
                name=ve.label,
                bbox=(int(ve.x * sx), int(ve.y * sy), max(int(ve.width * sx), 4), max(int(ve.height * sy), 4)),
                actions=["click"],
                path=f"vision:{ve.role}:{ve.label}",
                source="vision",
            )
        )
    await emit(
        ctx.run_id,
        "vision",
        {"mode": "describe", "question": question, "summary": parsed.summary, "elements": len(elements)},
        agent_id=ctx.agent_id,
        group_id=ctx.group_id,
    )
    log.info("vision_fallback_used", mode="describe", elements=len(elements), run_id=ctx.run_id, agent_id=ctx.agent_id)
    return parsed.summary, elements


async def locate(png: bytes, description: str, ctx: CallContext) -> dict[str, Any]:
    b64, sx, sy, (w, h) = prepare_image(png)
    prompt = render("vision", mode="locate", width=w, height=h, description=description)
    vctx = CallContext(**{**ctx.__dict__, "role": "vision_fallback", "vision": True})
    _, parsed = await invoke(vctx, [SystemMessage(content=_system()), _image_message(b64, prompt)], schema=VisionLocation)
    result = {"found": False, "x": 0, "y": 0, "confidence": 0.0}
    if parsed is not None and parsed.found:
        result = {"found": True, "x": int(parsed.x * sx), "y": int(parsed.y * sy), "confidence": parsed.confidence}
    await emit(ctx.run_id, "vision", {"mode": "locate", "description": description, **result}, agent_id=ctx.agent_id)
    log.info("vision_fallback_used", mode="locate", description=description, found=result["found"])
    return result
