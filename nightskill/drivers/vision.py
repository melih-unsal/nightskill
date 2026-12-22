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
from nightskill.models.llm import BudgetExceeded, CallContext, invoke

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
    elements: list[VisionElement] = Field(description="Interactive controls you can see, at most 40, page content first, then browser controls")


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
    try:
        _, parsed = await invoke(vctx, [SystemMessage(content=_system()), _image_message(b64, prompt)], schema=VisionScreen)
    except BudgetExceeded:
        raise
    except Exception as exc:  # noqa: BLE001  no vision model (a text only local setup) or a provider error
        log.warning("vision_unavailable", mode="describe", error=str(exc)[:200], run_id=ctx.run_id)
        return f"vision is not available ({str(exc)[:120]}): go on with the accessibility tree", []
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


CHANGE_LEVEL = 24        # how much a pixel's brightness must differ to count as changed
CHANGE_MIN_PIXELS = 300  # fewer is a text cursor, a focus line or the pointer
CHANGE_PAD = 60
CHANGE_EDGE = 640        # the longer side of each picture sent: a part of the screen, not all of it


class ScreenChange(BaseModel):
    change: str = Field("", description="what changed, in one sentence with the names and values shown; '' when only "
                        "a cursor, a focus frame or a highlight moved")


def changed_region(before: bytes, after: bytes) -> tuple[int, int, int, int] | None:
    """The box around the pixels two screenshots differ in; None when they show the same (free: no model)."""
    from io import BytesIO

    from PIL import Image, ImageChops

    try:
        a, b = (Image.open(BytesIO(p)).convert("L") for p in (before, after))
    except Exception:  # noqa: BLE001 - no picture to compare
        return None
    if a.size != b.size:
        return None
    mask = ImageChops.difference(a, b).point(lambda v: 255 if v >= CHANGE_LEVEL else 0)
    box = mask.getbbox()
    return box if box and mask.histogram()[255] >= CHANGE_MIN_PIXELS else None


async def what_changed(before: bytes, after: bytes, box: tuple[int, int, int, int], action: str, ctx: CallContext) -> str:
    """One sentence on what an action changed, from the changed part of the screen before and after it. For what the
    accessibility tree does not tell (a drawing, a chart, a painted readout): the caller asks only then."""
    import base64
    from io import BytesIO

    from PIL import Image

    pair = []
    for png in (before, after):
        img = Image.open(BytesIO(png)).convert("RGB")
        part = img.crop((max(0, box[0] - CHANGE_PAD), max(0, box[1] - CHANGE_PAD), min(img.width, box[2] + CHANGE_PAD),
                         min(img.height, box[3] + CHANGE_PAD)))
        part.thumbnail((CHANGE_EDGE, CHANGE_EDGE))
        buf = BytesIO()
        part.save(buf, "PNG")
        pair.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}"}})
    vctx = CallContext(**{**ctx.__dict__, "role": "vision_fallback", "vision": True})
    try:
        _, parsed = await invoke(vctx, [SystemMessage(content=_system()), HumanMessage(content=[
            *pair, {"type": "text", "text": render("vision", mode="change", action=action)}])], schema=ScreenChange)
    except BudgetExceeded:
        raise
    except Exception as exc:  # noqa: BLE001  no vision model: the step stays without a description
        log.warning("vision_unavailable", mode="change", error=str(exc)[:200], run_id=ctx.run_id)
        return ""
    return " ".join((parsed.change if parsed else "").split())[:240]


REFINE_BOX = (360, 240)  # screen pixels around the first guess that the second look zooms into
REFINE_ZOOM = 3


def crop_around(png: bytes, x: int, y: int, box: tuple[int, int] = REFINE_BOX, zoom: int = REFINE_ZOOM) -> tuple[str, int, int, float]:
    """A zoomed crop of the screen around (x, y). Returns (b64, left, top, scale): crop pixel / scale + (left, top) is a screen pixel."""
    from PIL import Image

    img = Image.open(io.BytesIO(png)).convert("RGB")
    W, H = img.size
    bw, bh = min(box[0], W), min(box[1], H)
    left = max(0, min(W - bw, x - bw // 2))
    top = max(0, min(H - bh, y - bh // 2))
    crop = img.crop((left, top, left + bw, top + bh)).resize((bw * zoom, bh * zoom), Image.LANCZOS)
    buf = io.BytesIO()
    crop.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode(), left, top, float(zoom)


async def locate(png: bytes, description: str, ctx: CallContext) -> dict[str, Any]:
    """Where a control is on the screen, in screen pixels. Two looks: the whole screen for a first guess, then
    a zoomed crop around it for the exact center (a checkbox is a few pixels wide in a downscaled screen)."""
    b64, sx, sy, (w, h) = prepare_image(png)
    prompt = render("vision", mode="locate", width=w, height=h, description=description)
    vctx = CallContext(**{**ctx.__dict__, "role": "vision_locate", "vision": True})
    result = {"found": False, "x": 0, "y": 0, "confidence": 0.0}
    try:
        _, parsed = await invoke(vctx, [SystemMessage(content=_system()), _image_message(b64, prompt)], schema=VisionLocation)
    except BudgetExceeded:
        raise
    except Exception as exc:  # noqa: BLE001  no vision model: the control is simply not found
        log.warning("vision_unavailable", mode="locate", error=str(exc)[:200], run_id=ctx.run_id)
        return result
    if parsed is not None and parsed.found:
        result = {"found": True, "x": int(parsed.x * sx), "y": int(parsed.y * sy), "confidence": parsed.confidence}
        try:
            cb64, left, top, scale = crop_around(png, result["x"], result["y"])
            cw, ch = int(REFINE_BOX[0] * scale), int(REFINE_BOX[1] * scale)
            _, fine = await invoke(vctx, [SystemMessage(content=_system()),
                                          _image_message(cb64, render("vision", mode="refine", width=cw, height=ch,
                                                                       description=description))], schema=VisionLocation)
            if fine is not None and fine.found:
                result.update(x=int(left + fine.x / scale), y=int(top + fine.y / scale),
                              confidence=max(result["confidence"], fine.confidence), refined=True)
        except Exception as exc:  # noqa: BLE001 - the first guess still stands
            log.warning("vision_refine_failed", error=str(exc)[:200])
    await emit(ctx.run_id, "vision", {"mode": "locate", "description": description, **result}, agent_id=ctx.agent_id)
    log.info("vision_fallback_used", mode="locate", description=description, found=result["found"])
    return result
