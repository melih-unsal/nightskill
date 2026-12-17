"""CAPTCHA solver: a vision model answers the CAPTCHAs on a web page, so a check does not stop a run.

The browser half (drivers/captcha_dom.py) finds the CAPTCHAs from the DOM for free and does the typing and
clicking; this module asks the model only for what needs eyes:

    text                  the picture goes to the model, which reads it; the answer is typed into its field
                          and the form is submitted when it holds nothing else to fill in. A new picture
                          after a submit means a wrong reading: read again, up to `captcha_max_attempts`.
    an "I am not a robot" box (reCAPTCHA, hCaptcha, Turnstile)
                          ticked like a person does, with no model call. When a puzzle opens, it is solved next.
    recaptcha_grid        the puzzle's picture with each tile numbered on it, and its instruction; the model
                          names the tiles to click. Tiles that fade in new pictures are looked at again until
                          none matches, then the puzzle is verified.
    image_challenge       any other puzzle frame (hCaptcha, Arkose): the model gives points to click and the
                          point of its submit button.

What it will not do: solve on hosts listed in NIGHTSKILL_CAPTCHA_DENY (a bank, a government site), pass
NIGHTSKILL_CAPTCHA_MAX_USD on one page, or try a CAPTCHA more than NIGHTSKILL_CAPTCHA_MAX_ATTEMPTS times. Every
model call is counted in the run's cost and every step is a `captcha` event in the control room.
NIGHTSKILL_CAPTCHA_SOLVER=checkbox only ticks boxes; =off turns the solver off.
"""

from __future__ import annotations

import asyncio
import base64
import io
import math
from typing import Any, Awaitable, Callable
from urllib.parse import urlparse

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from nightskill.config import get_settings
from nightskill.log import get_logger
from nightskill.models.llm import CallContext, invoke
from nightskill.prompts import render

log = get_logger(__name__)

CHECKBOX_KINDS = ("recaptcha_checkbox", "hcaptcha_checkbox", "turnstile")
PUZZLE_KINDS = ("recaptcha_grid", "image_challenge")
MAX_GRID_ROUNDS = 4  # looks at one puzzle whose tiles fade in new pictures
EST_CALL_USD = 0.01  # a model call is not made when this much would pass the page's limit

OnEvent = Callable[[str, dict[str, Any]], Awaitable[None]]


class TextReading(BaseModel):
    text: str = Field(description="The characters of the CAPTCHA, or the result of its math question")
    confidence: float = Field(0.5, description="0 to 1")


class GridPick(BaseModel):
    target: str = Field(description="What the instruction asks for, in a few words")
    tiles: list[int] = Field(default_factory=list, description="Numbers of the tiles that show it, 1 based")


class Point(BaseModel):
    x: int
    y: int


class PointsAnswer(BaseModel):
    kind: str = Field("click", description="click, or unsupported when the puzzle needs a drag or typing")
    instruction: str = ""
    points: list[Point] = Field(default_factory=list)
    submit: Point | None = None


def enabled(kind: str | None = None) -> bool:
    mode = (get_settings().captcha_solver or "full").lower()
    if mode in ("off", "false", "0", "none"):
        return False
    if mode == "checkbox":
        return kind is None or kind in CHECKBOX_KINDS
    return True


def denied(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    for suffix in (get_settings().captcha_deny or "").split(","):
        suffix = suffix.strip().lower().lstrip("*")
        if suffix and (host == suffix.lstrip(".") or host.endswith(suffix if suffix.startswith(".") else "." + suffix)):
            return True
    return False


def _image(b64: str, text: str) -> HumanMessage:
    return HumanMessage(content=[{"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                                 {"type": "text", "text": text}])


def numbered_grid(png: bytes, frame_box: list[int], tiles: list[list[int]]) -> str:
    """The puzzle's picture with each tile's number drawn in its top left corner (base64 PNG)."""
    from PIL import Image, ImageDraw, ImageFont

    img = Image.open(io.BytesIO(png)).convert("RGB")
    sx, sy = img.width / max(frame_box[2], 1), img.height / max(frame_box[3], 1)
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.load_default(size=max(12, int(14 * sx)))
    except TypeError:  # Pillow < 10.1
        font = ImageFont.load_default()
    for i, (x, y, w, h) in enumerate(tiles, start=1):
        lx, ly = (x - frame_box[0]) * sx + 3, (y - frame_box[1]) * sy + 3
        label = str(i)
        tw = draw.textlength(label, font=font)
        draw.rectangle([lx, ly, lx + tw + 8, ly + 20 * sy], fill=(0, 0, 0))
        draw.text((lx + 4, ly + 2), label, fill=(255, 255, 0), font=font)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


def grid_cols(tiles: list[list[int]]) -> int:
    if not tiles:
        return 0
    first_y = tiles[0][1]
    return sum(1 for t in tiles if abs(t[1] - first_y) < 5) or int(math.sqrt(len(tiles)))


class Solver:
    """Solves the CAPTCHAs of the page a driver shows. One instance per page visit."""

    def __init__(self, driver: Any, ctx: CallContext, *, max_attempts: int | None = None, max_usd: float | None = None,
                 limit: int = 6, on_event: OnEvent | None = None) -> None:
        s = get_settings()
        self.driver = driver
        self.ctx = CallContext(**{**ctx.__dict__, "role": "captcha", "vision": True})
        self.max_attempts = max_attempts or s.captcha_max_attempts
        self.max_usd = s.captcha_max_usd if max_usd is None else max_usd
        self.limit = limit
        self.on_event = on_event
        self.cost_usd = 0.0
        self.calls = 0

    # plumbing -----------------------------------------------------------------------------------

    async def _event(self, phase: str, data: dict[str, Any]) -> None:
        log.info("captcha_" + phase, **{k: v for k, v in data.items() if isinstance(v, (str, int, float, bool))})
        if self.on_event is not None:
            await self.on_event(phase, data)

    def _can_spend(self) -> bool:
        return self.cost_usd + EST_CALL_USD <= self.max_usd

    async def _ask(self, b64: str, prompt: str, schema: type[BaseModel]) -> Any:
        raw, parsed = await invoke(self.ctx, [SystemMessage(content=render("captcha", mode="system")), _image(b64, prompt)],
                                   schema=schema)
        self.calls += 1
        self.cost_usd += float(raw.response_metadata.get("nightskill", {}).get("cost_usd", 0.0))
        return parsed

    async def find(self) -> list[dict[str, Any]]:
        res = await self.driver.page_op("captcha_find")
        return list(res.get("captchas") or []) if res.get("ok") else []

    async def _click(self, x: float, y: float) -> None:
        await self.driver.page_op("click_point", x=int(x), y=int(y), human=True)  # a CAPTCHA watches the mouse

    async def _pause(self, s: float) -> None:
        await self.driver.page_op("wait", seconds=s)

    async def _png(self, cid: str) -> bytes | None:
        res = await self.driver.page_op("captcha_image", id=cid)
        return base64.b64decode(res["png_b64"]) if res.get("ok") else None

    # the page -----------------------------------------------------------------------------------

    async def solve_page(self, url: str = "") -> dict[str, Any]:
        """Solve what is on the page now. {"found", "solved", "results", "cost_usd", "calls", ...}."""
        if not enabled():
            return {"found": False, "skipped": "the solver is off (NIGHTSKILL_CAPTCHA_SOLVER=off)"}
        if url and denied(url):
            await self._event("skip", {"url": url, "reason": "host in NIGHTSKILL_CAPTCHA_DENY"})
            return {"found": True, "solved": 0, "skipped": "host in NIGHTSKILL_CAPTCHA_DENY", "results": []}
        found = await self.find()
        if not found:
            return {"found": False, "solved": 0, "results": [], "cost_usd": 0.0, "calls": 0}
        await self._event("found", {"url": url, "kinds": ",".join(sorted({c["kind"] for c in found})), "count": len(found)})
        results: list[dict[str, Any]] = []
        # A puzzle that is open first, then the boxes, then text CAPTCHAs.
        order = {k: i for i, k in enumerate((*PUZZLE_KINDS, *CHECKBOX_KINDS, "text"))}
        done_text = 0
        for c in sorted(found, key=lambda c: order.get(c["kind"], 9)):
            if not enabled(c["kind"]):
                results.append({"id": c["id"], "kind": c["kind"], "status": "skipped", "note": "only boxes are ticked"})
                continue
            if c["kind"] == "text":
                if done_text >= self.limit:
                    continue
                done_text += 1
                results.append(await self.solve_text(c))
            elif c["kind"] in CHECKBOX_KINDS:
                if c.get("checked"):
                    continue
                results.append(await self.solve_checkbox(c))
            elif c["kind"] in PUZZLE_KINDS:
                results.append(await self.solve_puzzle(c))
            if not self._can_spend():
                break
        solved = sum(1 for r in results if r.get("status") in ("solved", "answered"))
        out = {"found": True, "solved": solved, "results": results, "cost_usd": round(self.cost_usd, 6), "calls": self.calls}
        await self._event("done", {"url": url, "solved": solved, "tried": len(results), "cost_usd": round(self.cost_usd, 6),
                                   "calls": self.calls})
        return out

    # text ---------------------------------------------------------------------------------------

    async def solve_text(self, c: dict[str, Any]) -> dict[str, Any]:
        tries: list[str] = []
        for attempt in range(1, self.max_attempts + 1):
            if not self._can_spend():
                return {"id": c["id"], "kind": "text", "status": "budget", "tries": tries}
            png = await self._png(c["id"])
            if png is None:
                return {"id": c["id"], "kind": "text", "status": "gone", "tries": tries}
            reading = await self._ask(base64.b64encode(png).decode(), render("captcha", mode="text", label=c.get("label", "")),
                                      TextReading)
            if reading is None or not reading.text.strip():
                tries.append("")
                continue
            text = reading.text.strip()
            tries.append(text)
            submit = bool(c.get("submit_ok"))
            res = await self.driver.page_op("captcha_answer", id=c["id"], text=text, submit=submit)
            await self._event("answer", {"kind": "text", "id": c["id"], "text": text, "confidence": reading.confidence,
                                         "attempt": attempt, "submitted": bool(res.get("submitted")), "ok": bool(res.get("ok"))})
            if not res.get("ok"):
                return {"id": c["id"], "kind": "text", "status": "failed", "error": res.get("error"), "tries": tries}
            if not res.get("submitted"):
                # Part of a larger form (a login, a sign up): the answer is in its field, the form is the agent's.
                return {"id": c["id"], "kind": "text", "status": "answered", "text": text, "tries": tries}
            # Submitted: a CAPTCHA still in the same place means the reading was wrong (and its picture is new).
            again = [n for n in await self.find() if n["kind"] == "text" and _same_place(n, c)]
            if not again:
                return {"id": c["id"], "kind": "text", "status": "solved", "text": text, "tries": tries}
            c = again[0]
        return {"id": c["id"], "kind": "text", "status": "failed", "tries": tries}

    # boxes --------------------------------------------------------------------------------------

    async def solve_checkbox(self, c: dict[str, Any]) -> dict[str, Any]:
        for attempt in range(1, min(self.max_attempts, 2) + 1):
            x, y, w, h = c["box"]
            await self._click(x + w / 2, y + h / 2)
            await self._event("tick", {"kind": c["kind"], "id": c["id"], "attempt": attempt, "x": x + w // 2, "y": y + h // 2})
            await self._pause(3)
            now = await self.find()
            puzzle = next((n for n in now if n["kind"] in PUZZLE_KINDS), None)
            if puzzle is not None and enabled(puzzle["kind"]):
                res = {**(await self.solve_puzzle(puzzle)), "via": c["kind"]}
                if res["status"] != "expired" or not self._can_spend():
                    return res
                now = await self.find()  # the puzzle closed and the box is empty again: tick it once more
            box = next((n for n in now if n["kind"] == c["kind"]), None)
            if box is None or box.get("checked"):
                return {"id": c["id"], "kind": c["kind"], "status": "solved"}
            c = box
        return {"id": c["id"], "kind": c["kind"], "status": "failed"}

    # puzzles ------------------------------------------------------------------------------------

    async def solve_puzzle(self, c: dict[str, Any]) -> dict[str, Any]:
        """A puzzle is solved when its box is ticked; one with no box (hCaptcha's own frame) when it closes.
        A puzzle can ask for a second one (reCAPTCHA's "Next"): each counts as an attempt, up to twice the tries."""
        rounds = 0
        for attempt in range(1, 2 * self.max_attempts + 1):
            if c["kind"] == "recaptcha_grid" and c.get("tiles"):
                rounds += await self._grid(c, attempt)
            else:
                if not await self._points(c, attempt):
                    return {"id": c["id"], "kind": c["kind"], "status": "unsupported"}
                rounds += 1
            await self._pause(2.5)
            now = await self.find()
            open_puzzle = next((n for n in now if n["kind"] == c["kind"]), None)
            box = next((n for n in now if n["kind"] in CHECKBOX_KINDS), None)
            if box is not None and box.get("checked"):
                return {"id": c["id"], "kind": c["kind"], "status": "solved", "rounds": rounds}
            if open_puzzle is None:
                # Closed with its box still empty: the answer was refused or the puzzle timed out.
                return {"id": c["id"], "kind": c["kind"], "status": "solved" if box is None else "expired", "rounds": rounds}
            c = open_puzzle
            if not self._can_spend():
                return {"id": c["id"], "kind": c["kind"], "status": "budget", "rounds": rounds}
        return {"id": c["id"], "kind": c["kind"], "status": "failed", "rounds": rounds}

    async def _grid(self, c: dict[str, Any], attempt: int) -> int:
        """One reCAPTCHA puzzle: pick tiles, look again while new pictures fade in, then verify."""
        dynamic = "none left" in (c.get("prompt") or "").lower()
        clicked: set[int] = set()
        rounds = 0
        for rnd in range(1, MAX_GRID_ROUNDS + 1):
            if not self._can_spend():
                break
            png = await self._png(c["id"])
            if png is None:
                break
            tiles = c["tiles"]
            b64 = numbered_grid(png, c["box"], tiles)
            pick = await self._ask(b64, render("captcha", mode="grid", prompt=c.get("prompt") or "select the matching images",
                                               tiles=len(tiles), cols=grid_cols(tiles), round=rnd,
                                               errors="; ".join(c.get("errors") or [])), GridPick)
            rounds += 1
            chosen = sorted({t for t in (pick.tiles if pick else []) if 1 <= t <= len(tiles)})
            if not dynamic:
                chosen = [t for t in chosen if t not in clicked]  # a second click would unselect it
            await self._event("pick", {"kind": c["kind"], "id": c["id"], "attempt": attempt, "round": rnd,
                                       "prompt": c.get("prompt", ""), "tiles": ",".join(map(str, chosen))})
            for t in chosen:
                x, y, w, h = tiles[t - 1]
                await self._click(x + w / 2, y + h / 2)
                clicked.add(t)
                await asyncio.sleep(0.25)
            if not dynamic or not chosen:
                break
            await self._pause(4)  # the new pictures fade in
            fresh = next((n for n in await self.find() if n["kind"] == "recaptcha_grid"), None)
            if fresh is None:
                break
            c = {**fresh, "prompt": fresh.get("prompt") or c.get("prompt")}
        if c.get("verify"):
            x, y, w, h = c["verify"]
            await self._click(x + w / 2, y + h / 2)
            await self._event("verify", {"kind": c["kind"], "id": c["id"], "attempt": attempt})
        return rounds

    async def _points(self, c: dict[str, Any], attempt: int) -> bool:
        """Any other puzzle: the model gives the points to click and the submit button."""
        if not self._can_spend():
            return True
        png = await self._png(c["id"])
        if png is None:
            return True
        from nightskill.drivers.vision import prepare_image

        from PIL import Image

        b64, sx, sy, (w, h) = prepare_image(png)
        pw, ph = Image.open(io.BytesIO(png)).size
        fx, fy, fw, fh = c["box"]
        # Model pixels -> shot pixels (sx, sy) -> viewport pixels (the shot can be at a device scale).
        kx, ky = sx * fw / max(pw, 1), sy * fh / max(ph, 1)
        ans = await self._ask(b64, render("captcha", mode="points", width=w, height=h, hint=""), PointsAnswer)
        if ans is None or ans.kind == "unsupported":
            await self._event("unsupported", {"kind": c["kind"], "id": c["id"], "instruction": ans.instruction if ans else ""})
            return False
        await self._event("pick", {"kind": c["kind"], "id": c["id"], "attempt": attempt, "prompt": ans.instruction,
                                   "points": len(ans.points)})
        for p in ans.points[:16]:
            await self._click(fx + p.x * kx, fy + p.y * ky)
            await asyncio.sleep(0.3)
        if ans.submit is not None:
            await self._click(fx + ans.submit.x * kx, fy + ans.submit.y * ky)
            await self._event("verify", {"kind": c["kind"], "id": c["id"], "attempt": attempt})
        return True


def _same_place(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """The same CAPTCHA after a submit: its field has the same selector (an error line above it moves it down)."""
    if a.get("field") and a.get("field") == b.get("field"):
        return True
    pa, pb = a.get("input_box") or a["box"], b.get("input_box") or b["box"]
    return abs(pa[0] - pb[0]) < 30 and abs(pa[1] - pb[1]) < 60


async def solve_page(driver: Any, ctx: CallContext, url: str = "", **kw: Any) -> dict[str, Any]:
    """Solve the CAPTCHAs on the page a driver shows. A driver without page access is left alone."""
    if not hasattr(driver, "page_op"):
        return {"found": False, "skipped": "not a web driver"}
    try:
        return await Solver(driver, ctx, **kw).solve_page(url)
    except Exception as exc:  # noqa: BLE001 - a CAPTCHA that cannot be solved never stops a run
        log.warning("captcha_solver_failed", error=str(exc)[:300])
        return {"found": True, "solved": 0, "error": str(exc)[:300], "results": []}


async def has_captcha(driver: Any) -> bool:
    """Free: a CAPTCHA on the page that the solver would answer (no model call)."""
    if not enabled() or not hasattr(driver, "page_op"):
        return False
    try:
        res = await driver.page_op("captcha_find")
    except Exception:  # noqa: BLE001 - an older daemon, a page that navigates
        return False
    return any(enabled(c["kind"]) and not c.get("checked") for c in res.get("captchas") or [])
