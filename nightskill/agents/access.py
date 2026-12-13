"""Access agent: a small LangGraph sub-agent that gets a web app onto the screen before it is explored.

    observe -> (look) -> fix -> observe ... -> finish

Some sites do not show their app to a fresh sandbox browser: the browser refuses the certificate of a
TLS-inspecting proxy (pypi.org behind a corporate proxy), a bot check runs first ("Just a moment..."), a
cookie wall covers the page, the server answers 429. The explorer would then learn that page instead of
the app. This agent sees the page, decides what it is and applies the fix:

* `observe` asks the browser what the page is (address, title, HTTP status, load error, frames, text, an
  overlay) and makes a free, rule based guess (drivers/page_access.classify).
* `look` is the VLM: a screenshot of the page and that report go to the vision model, which names the
  kind of page, says whether the app can be used, and where an overlay's close button is. It runs when the
  rules cannot tell, when a fix did not work, and once at the end to confirm that the app is really there.
* `fix` applies the remedy for the kind: trust the CA the environment already trusts (certificates),
  wait (bot checks that finish by themselves), back off and reload (rate limits, network errors),
  close the overlay (rules first, then the point the VLM found).
* `finish` reports what happened.

What it never does: turn certificate checks off, or answer a human verification (an "I am human"
checkbox, a CAPTCHA). Those are for a person: the agent hands the page over (an `access` event, the
control room shows the live screen), waits up to `handoff_s` for the page to clear, and otherwise
reports that a person is needed.

Cost: every model call goes through models/llm.invoke (budget checks, cost entries, Langfuse) with the
`access` role, and the agent stops calling the model when its own budget (`max_usd`) is spent. Outside a
run (`nightskill access`), a spend ledger file enforces NIGHTSKILL_GLOBAL_MAX_USD across calls.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable, TypedDict

from langchain_core.messages import SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from nightskill.drivers.page_access import KINDS, classify
from nightskill.log import get_logger
from nightskill.models.llm import BudgetExceeded, CallContext, invoke
from nightskill.prompts import render

log = get_logger(__name__)

MAX_STEPS = 12
AUTO_CHECK_WAITS = (3, 4, 5, 6)  # seconds; a JavaScript bot check usually finishes within 5 to 15 seconds
BACKOFF = (3, 10)  # rate limits and network errors: wait, then reload
HANDOFF_POLL_S = 3
LOOK_EST_USD = 0.002  # a generous estimate of one look (a screenshot is about 1500 input tokens)
FATAL = {"cert_error", "network_error", "human_check", "blocked", "auto_check", "rate_limited"}


class AccessVerdict(BaseModel):
    kind: str = Field(description="one of: " + ", ".join(KINDS))
    usable: bool = Field(description="the site's own content is shown and can be used now")
    summary: str = Field(description="one sentence: what the page shows")
    close_x: int | None = Field(None, description="overlay only: center x of the button that closes it")
    close_y: int | None = Field(None, description="overlay only: center y of the button that closes it")


class AccessState(TypedDict, total=False):
    url: str
    step: int
    max_steps: int
    status: dict[str, Any]
    kind: str
    why: str
    tries: dict[str, int]
    history: list[str]
    verdict: dict[str, Any] | None
    looked_at: int  # the step of the last look
    confirmed: bool
    cost_usd: float
    llm_calls: int
    done: bool
    result: dict[str, Any]


class SpendLedger:
    """A file that adds up model spend outside of a run (no database), against a hard limit."""

    def __init__(self, path: Path, limit_usd: float) -> None:
        self.path, self.limit = Path(path), float(limit_usd)

    def total(self) -> float:
        try:
            return float(json.loads(self.path.read_text()).get("total_usd", 0.0))
        except (OSError, ValueError):
            return 0.0

    def check(self, upcoming: float = 0.0) -> None:
        spent = self.total()
        if spent + upcoming > self.limit:
            raise BudgetExceeded(f"spend ${spent:.4f} would pass the limit ${self.limit:.2f} (ledger {self.path})")

    def add(self, usd: float, note: str = "") -> float:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            data = json.loads(self.path.read_text())
        except (OSError, ValueError):
            data = {"total_usd": 0.0, "calls": 0}
        data["total_usd"] = round(float(data.get("total_usd", 0.0)) + usd, 8)
        data["calls"] = int(data.get("calls", 0)) + 1
        data["last"] = {"usd": usd, "note": note, "ts": time.time()}
        self.path.write_text(json.dumps(data, indent=1))
        return data["total_usd"]


@dataclass
class AccessRuntime:
    """Runtime objects, never checkpointed. `driver` is a BrowserDriver or a RemoteDriver of a web slot."""

    driver: Any
    ctx: CallContext
    max_usd: float = 0.03
    handoff_s: float = 0.0  # how long a person may take to answer a human check (0: do not wait)
    use_vision: bool = True
    ledger: SpendLedger | None = None
    on_event: Callable[[str, dict[str, Any]], Awaitable[None]] | None = None
    shots: list[bytes] = field(default_factory=list)


def _rt(config: RunnableConfig) -> AccessRuntime:
    return config["configurable"]["runtime"]


async def _event(rt: AccessRuntime, kind: str, data: dict[str, Any]) -> None:
    log.info("access_" + kind, **{k: v for k, v in data.items() if isinstance(v, (str, int, float, bool))})
    if rt.on_event is not None:
        await rt.on_event(kind, data)


def _line(state: AccessState, text: str) -> list[str]:
    return [*state.get("history", []), f"{state.get('step', 0)}: {text}"][-30:]


# Nodes -------------------------------------------------------------------------------------------


async def observe(state: AccessState, config: RunnableConfig) -> dict[str, Any]:
    rt = _rt(config)
    status = await rt.driver.page_status()
    kind, why = classify(status)
    await _event(rt, "observe", {"step": state.get("step", 0), "kind": kind, "why": why,
                                 "url": status.get("url", ""), "title": status.get("title", "")})
    return {"status": status, "kind": kind, "why": why,
            "history": _line(state, f"page {status.get('url', '')!r} title {status.get('title', '')!r}: {kind} {why}".strip())}


def _needs_look(state: AccessState, rt: AccessRuntime) -> bool:
    if not rt.use_vision or state.get("cost_usd", 0.0) + LOOK_EST_USD > rt.max_usd:
        return False
    kind = state.get("kind")
    if kind == "unknown":
        return True
    if kind == "ok":
        return not state.get("confirmed")  # confirm once that the app is really there
    if kind == "overlay":
        return state.get("tries", {}).get("overlay", 0) >= 1  # the rules could not close it
    if kind == "blocked":
        return state.get("looked_at", -1) < 0  # a 403 can be the site's own page: look once
    return False


async def look(state: AccessState, config: RunnableConfig) -> dict[str, Any]:
    """The VLM: what is this page, can the app be used, where does an overlay close."""
    from nightskill.drivers.vision import _image_message, prepare_image

    rt = _rt(config)
    status = state.get("status") or {}
    png = await rt.driver.page_screenshot()
    rt.shots.append(png)
    b64, sx, sy, (w, h) = prepare_image(png)
    prompt = render("access", mode="look", width=w, height=h, url=status.get("url", ""), title=status.get("title", ""),
                    http_status=status.get("http_status"), load_error=status.get("load_error", ""),
                    guess=f"{state.get('kind')} {state.get('why', '')}".strip(),
                    note=(status.get("overlay") or {}).get("text", "")[:200])
    if rt.ledger is not None:
        rt.ledger.check(LOOK_EST_USD)
    ctx = CallContext(**{**rt.ctx.__dict__, "role": "access", "vision": True})
    raw, parsed = await invoke(ctx, [SystemMessage(content=render("access", mode="system")), _image_message(b64, prompt)],
                               schema=AccessVerdict)
    cost = float(raw.response_metadata.get("nightskill", {}).get("cost_usd", 0.0))
    if rt.ledger is not None:
        rt.ledger.add(cost, f"access look {status.get('url', '')}")
    out: dict[str, Any] = {"cost_usd": state.get("cost_usd", 0.0) + cost, "llm_calls": state.get("llm_calls", 0) + 1,
                           "looked_at": state.get("step", 0)}
    if parsed is None:
        out["history"] = _line(state, "look: the model gave no readable answer")
        return out
    v = parsed.model_dump()
    if v.get("close_x") is not None and v.get("close_y") is not None:
        v["close_x"], v["close_y"] = int(v["close_x"] * sx), int(v["close_y"] * sy)
    kind = v["kind"] if v["kind"] in KINDS else "unknown"
    if state.get("kind") in ("human_check", "auto_check") or kind in ("human_check", "auto_check"):
        v["close_x"] = v["close_y"] = None  # a person answers a human check, never a click of ours
    await _event(rt, "look", {"step": state.get("step", 0), "kind": kind, "usable": v["usable"], "summary": v["summary"],
                              "cost_usd": cost})
    out.update({"verdict": v, "history": _line(state, f"look: {kind}, usable={v['usable']}: {v['summary']}")})
    if state.get("kind") == "ok" and kind in ("ok", "overlay") and v["usable"]:
        out["confirmed"] = True
    elif state.get("kind") in ("unknown", "ok", "blocked"):
        # The rules saw no problem or could not tell: the picture decides.
        out["kind"] = "ok" if v["usable"] else kind
        out["confirmed"] = bool(v["usable"])
    return out


async def fix(state: AccessState, config: RunnableConfig) -> dict[str, Any]:
    rt = _rt(config)
    kind = state.get("kind", "unknown")
    tries = dict(state.get("tries", {}))
    n = tries.get(kind, 0)
    tries[kind] = n + 1
    step = state.get("step", 0) + 1
    out: dict[str, Any] = {"tries": tries, "step": step}
    status = state.get("status") or {}

    def stop(ok: bool, note: str) -> dict[str, Any]:
        return {**out, "done": True, "result": {"ok": ok, "kind": kind, "note": note}}

    if kind == "ok":
        return stop(True, "the app is on the screen")
    if kind == "cert_error":
        if n >= 1:
            return stop(False, "the browser still refuses the certificate after trusting the environment's CA")
        res = await rt.driver.page_op("trust_tls")
        await _event(rt, "fix", {"step": step, "kind": kind, "op": "trust_tls", "trusted": res.get("trusted"),
                                 "anchor": res.get("anchor", ""), "issuer": res.get("issuer", ""),
                                 "error": res.get("error", "")})
        if not res.get("trusted"):
            return stop(False, "certificate not trusted by this environment either "
                               f"(issuer {res.get('issuer') or 'unknown'}: {res.get('error') or 'no reason'}). If a "
                               "TLS-inspecting proxy signs it, set NIGHTSKILL_CA_BUNDLE to the proxy's CA file. "
                               "Verification is never turned off.")
        return {**out, "history": _line(state, f"trusted the CA {res.get('anchor') or res.get('issuer', '')} "
                                               f"(it signs {res.get('issuer', '')}) and restarted the browser")}
    if kind == "auto_check":
        if n >= len(AUTO_CHECK_WAITS) + 1:
            if "human check widget" in state.get("why", ""):
                return await _handoff(state, rt, out)  # the check wants a person: never answered by the agent
            return stop(False, "the bot check did not finish; it may need a person or another network")
        if n == len(AUTO_CHECK_WAITS):
            await rt.driver.page_op("reload")
            return {**out, "history": _line(state, "the check is still running: reloaded once")}
        s = AUTO_CHECK_WAITS[n]
        await rt.driver.page_op("wait", seconds=s)
        await _event(rt, "fix", {"step": step, "kind": kind, "op": "wait", "seconds": s})
        return {**out, "history": _line(state, f"waited {s}s for the bot check")}
    if kind in ("rate_limited", "network_error"):
        if n >= len(BACKOFF):
            return stop(False, f"still {kind.replace('_', ' ')} after {n} retries: {state.get('why', '')}")
        await rt.driver.page_op("wait", seconds=BACKOFF[n])
        res = await rt.driver.page_op("reload")
        await _event(rt, "fix", {"step": step, "kind": kind, "op": "reload", "after_s": BACKOFF[n]})
        return {**out, "history": _line(state, f"waited {BACKOFF[n]}s and reloaded ({res.get('load_error') or 'loaded'})")}
    if kind == "human_check":
        return await _handoff(state, rt, out)
    if kind == "overlay":
        verdict = state.get("verdict") or {}
        if n == 0:
            res = await rt.driver.page_op("dismiss_overlay")
            await _event(rt, "fix", {"step": step, "kind": kind, "op": "dismiss_overlay", **res})
            return {**out, "history": _line(state, f"closed the overlay with {res.get('clicked')!r}" if res.get("ok")
                                            else f"no close button found by rules: {res.get('error')}")}
        if n == 1 and verdict.get("close_x") is not None:
            res = await rt.driver.page_op("click_point", x=verdict["close_x"], y=verdict["close_y"])
            await _event(rt, "fix", {"step": step, "kind": kind, "op": "click_point", **res})
            return {**out, "history": _line(state, f"clicked the close point the model saw ({res})")}
        if n <= 2:
            await rt.driver.page_op("key", keys="Escape")
            return {**out, "history": _line(state, "pressed Escape on the overlay")}
        # An overlay that stays is not fatal: the explorer can still close or use it.
        return stop(True, "an overlay stays on the page; the app is behind it")
    if kind == "blocked":
        if n >= 1:
            return stop(False, f"the site refuses this browser: {state.get('why', '')}")
        await rt.driver.page_op("wait", seconds=5)
        await rt.driver.page_op("reload", home=True)
        return {**out, "history": _line(state, "blocked: waited 5s and reloaded the start page")}
    # unknown, and no look possible (vision off or budget spent)
    if n >= 1:
        return stop(not (status.get("load_error")), f"could not tell what the page is: {state.get('why', '')}")
    await rt.driver.page_op("wait", seconds=3)
    return {**out, "history": _line(state, "the page shows almost nothing: waited 3s")}


async def _handoff(state: AccessState, rt: AccessRuntime, out: dict[str, Any]) -> dict[str, Any]:
    """A human check: a person answers it in the live view. Wait for the page to change, or report it."""
    status = state.get("status") or {}
    await _event(rt, "needs_human", {"step": out["step"], "url": status.get("url", ""), "title": status.get("title", ""),
                                     "wait_s": rt.handoff_s,
                                     "message": "A human verification check is on the page. Answer it in the live "
                                                "view; the agent never clicks it."})
    deadline = time.monotonic() + rt.handoff_s
    while time.monotonic() < deadline:
        await rt.driver.page_op("wait", seconds=HANDOFF_POLL_S)
        kind, why = classify(await rt.driver.page_status())
        if kind not in ("human_check", "auto_check"):
            return {**out, "history": _line(state, f"the check was answered: the page is now {kind}")}
    out["kind"] = "human_check"
    return {**out, "done": True, "result": {"ok": False, "kind": "human_check", "needs_human": True,
                                            "note": "a human verification check needs a person: answer it in the "
                                                    "control room's live view, then resume"}}


async def finish(state: AccessState, config: RunnableConfig) -> dict[str, Any]:
    rt = _rt(config)
    res = dict(state.get("result") or {})
    if not res:
        res = {"ok": state.get("kind") == "ok", "kind": state.get("kind"), "note": "step limit reached"}
    status = state.get("status") or {}
    res.update({"url": status.get("url", ""), "title": status.get("title", ""), "steps": state.get("step", 0),
                "llm_calls": state.get("llm_calls", 0), "cost_usd": round(state.get("cost_usd", 0.0), 6),
                "history": state.get("history", []), "verdict": state.get("verdict")})
    await _event(rt, "finish", {k: v for k, v in res.items() if k not in ("history", "verdict")})
    return {"result": res}


# Graph -------------------------------------------------------------------------------------------


def _after_observe(state: AccessState, config: RunnableConfig) -> str:
    if state.get("step", 0) >= state.get("max_steps", MAX_STEPS):
        return "finish"
    return "look" if _needs_look(state, _rt(config)) else "fix"


def _after_fix(state: AccessState) -> str:
    if state.get("done") or state.get("step", 0) >= state.get("max_steps", MAX_STEPS):
        return "finish"
    return "observe"


def build_graph() -> StateGraph:
    g = StateGraph(AccessState)
    g.add_node("observe", observe)
    g.add_node("look", look)
    g.add_node("fix", fix)
    g.add_node("finish", finish)
    g.add_edge(START, "observe")
    g.add_conditional_edges("observe", _after_observe, {"look": "look", "fix": "fix", "finish": "finish"})
    g.add_edge("look", "fix")
    g.add_conditional_edges("fix", _after_fix, {"observe": "observe", "finish": "finish"})
    g.add_edge("finish", END)
    return g


_GRAPH = None


async def ensure_access(rt: AccessRuntime, url: str = "", max_steps: int = MAX_STEPS) -> dict[str, Any]:
    """Run the access agent on the page the driver shows. Returns {"ok", "kind", "note", ...}.

    A driver without page access (a desktop app, an older daemon) is left alone: {"ok": True, "skipped": ...}."""
    global _GRAPH
    if not hasattr(rt.driver, "page_status"):
        return {"ok": True, "skipped": "not a web driver"}
    try:
        await rt.driver.page_status()
    except Exception as exc:  # noqa: BLE001 - an older daemon has no /page
        return {"ok": True, "skipped": f"page access unavailable: {exc}"[:200]}
    if _GRAPH is None:
        _GRAPH = build_graph().compile()
    final = await _GRAPH.ainvoke({"url": url, "step": 0, "max_steps": max_steps, "tries": {}, "history": [],
                                  "cost_usd": 0.0, "llm_calls": 0},
                                 {"configurable": {"runtime": rt}, "recursion_limit": 4 * max_steps + 10})
    return final["result"]


def looks_blocked(title: str, url: str) -> bool:
    """A free check for the explorer: does a snapshot look like a page the access agent should handle?"""
    kind, _ = classify({"title": title, "url": url, "text": "", "controls": 1})
    return kind in FATAL


async def ensure_run_access(driver: Any, app_spec: dict[str, Any], run_id: str | None, agent_id: str | None = None,
                            group_id: str | None = None) -> dict[str, Any]:
    """The access agent inside a run: its steps are `access` events, its model calls count in the run's cost."""
    from nightskill.config import get_settings
    from nightskill.events import emit

    if app_spec.get("kind") != "web":
        return {"ok": True, "skipped": "not a web app"}
    s = get_settings()

    async def on_event(kind: str, data: dict[str, Any]) -> None:
        if run_id:
            await emit(run_id, "access", {"phase": kind, **data}, agent_id=agent_id, group_id=group_id)

    rt = AccessRuntime(driver=driver, ctx=CallContext(role="access", run_id=run_id, agent_id=agent_id, group_id=group_id),
                       max_usd=s.access_max_usd, handoff_s=s.access_handoff_s, on_event=on_event)
    return await ensure_access(rt, url=app_spec.get("url", ""))
