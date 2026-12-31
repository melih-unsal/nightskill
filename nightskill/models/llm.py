"""The single entry point for every LLM call in nightskill.

`invoke()` does, in order:
1. budget pre-check (global hard cap, then the run budget; auto-pause on hit),
2. role -> tier alias -> chat model resolution through the ModelRouter,
3. a Langfuse generation with explicit usage and cost,
4. a cost entry in Postgres plus a live `cost` event for the UI.

Because the cost sent to Langfuse and the cost stored for the in-app panel are
computed by the same function, the two always match.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Sequence

from langchain_core.messages import AIMessage, BaseMessage, SystemMessage
from sqlalchemy import func, insert, select, update

from nightskill.config import get_settings
from nightskill.db.engine import get_engine
from nightskill.db.tables import cost_entries, runs, task_groups
from nightskill.events import emit
from nightskill.log import get_logger
from nightskill.models.pricing import Usage, compute_cost
from nightskill.models.router import ModelRouter, ResolvedModel, get_router
from nightskill.observability import langfuse_client as lfc

log = get_logger(__name__)

CACHE_MIN_CHARS = 6000  # only mark long, reused system prompts for prompt caching


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class CallContext:
    role: str
    run_id: str | None = None
    agent_id: str | None = None
    group_id: str | None = None
    tags: list[str] = field(default_factory=list)
    vision: bool = False
    persist: bool = True  # write a cost entry (false only in unit tests)


# Budget ----------------------------------------------------------------------


async def total_spend() -> float:
    async with get_engine().connect() as conn:
        res = await conn.execute(select(func.coalesce(func.sum(cost_entries.c.cost_usd), 0.0)))
        return float(res.scalar_one())


async def run_budget(run_id: str) -> tuple[float, float]:
    async with get_engine().connect() as conn:
        res = await conn.execute(select(runs.c.cost_usd, runs.c.budget_usd).where(runs.c.id == run_id))
        r = res.first()
    if r is None:
        return 0.0, float("inf")
    return float(r.cost_usd), float(r.budget_usd)


async def ensure_budget(ctx: CallContext) -> None:
    settings = get_settings()
    spent = await total_spend()
    if spent >= settings.global_max_usd:
        raise BudgetExceeded(
            f"Global spend ${spent:.4f} reached NIGHTSKILL_GLOBAL_MAX_USD=${settings.global_max_usd:.2f}. "
            "Raise the limit to continue."
        )
    if not ctx.run_id:
        return
    from nightskill import control

    while True:
        cost, budget = await run_budget(ctx.run_id)
        if cost < budget:
            return
        state = await control.get_state(ctx.run_id)
        if state.mode == "stopping":
            raise control.StopRequested()
        if state.wrap_up:
            # The run is ending because its budget is spent: it cannot wait for a new one again. Writing more tools is what
            # costs; the small calls that end a group or check what was built go on.
            if ctx.role in ("codegen", "task_codegen"):
                raise BudgetExceeded(f"${cost:.3f} of ${budget:.2f} is spent")
            return
        if not (state.mode == "paused" and state.reason == "budget"):
            async with get_engine().begin() as conn:
                await conn.execute(
                    update(runs).where(runs.c.id == ctx.run_id).values(status="paused", pause_reason="budget")
                )
            await control.set_mode(ctx.run_id, "paused", reason="budget")
            await emit(ctx.run_id, "budget_reached", {"cost_usd": cost, "budget_usd": budget}, agent_id=ctx.agent_id)
            log.warning("run_budget_reached", run_id=ctx.run_id, cost=cost, budget=budget)
        # Wait until the user raises the budget and resumes, or stops the run.
        await control.AgentGate(ctx.run_id, ctx.agent_id or "budget").checkpoint()


# Model cache -------------------------------------------------------------------

_model_cache: dict[tuple[str, str, str], Any] = {}


def _chat_model(router: ModelRouter, resolved: ResolvedModel, overrides: dict[str, Any]) -> Any:
    key = (resolved.alias, resolved.model_id, repr(sorted({**resolved.params, **overrides}.items())))
    if key not in _model_cache:
        _model_cache[key] = router.chat_model(resolved, **overrides)
    return _model_cache[key]


def _with_prompt_cache(messages: Sequence[BaseMessage], kind: str) -> list[BaseMessage]:
    if kind != "anthropic":
        return list(messages)
    out: list[BaseMessage] = []
    for m in messages:
        if isinstance(m, SystemMessage) and isinstance(m.content, str) and len(m.content) >= CACHE_MIN_CHARS:
            m = SystemMessage(content=[{"type": "text", "text": m.content, "cache_control": {"type": "ephemeral"}}])
        out.append(m)
    return out


MOST_TOKENS = 20000  # an answer that may be longer has to be streamed


def was_cut(raw: AIMessage) -> bool:
    """Whether the answer ended because its room was used up."""
    said = raw.response_metadata or {}
    return (said.get("stop_reason") or said.get("finish_reason") or "") in ("max_tokens", "length")


def _structured_method(kind: str) -> str:
    return "function_calling" if kind == "openai_compatible" else "json_schema"


def _preview(messages: Sequence[BaseMessage], limit: int = 4000) -> list[dict[str, Any]]:
    out = []
    for m in messages:
        content = m.content
        if isinstance(content, list):
            parts = []
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    parts.append(block["text"])
                elif isinstance(block, dict):
                    parts.append(f"[{block.get('type')}]")
            content = "\n".join(parts)
        out.append({"role": m.type, "content": str(content)[:limit]})
    return out


# Main entry ----------------------------------------------------------------


async def invoke(
    ctx: CallContext,
    messages: Sequence[BaseMessage],
    *,
    tools: Sequence[Any] | None = None,
    schema: type | None = None,
    router: ModelRouter | None = None,
    **overrides: Any,
) -> tuple[AIMessage, Any]:
    """Call the model for `ctx.role`. Returns (raw AIMessage, parsed schema or None)."""
    if ctx.persist:
        await ensure_budget(ctx)
    router = router or get_router()
    resolved = router.resolve(ctx.role)
    model = _chat_model(router, resolved, overrides)
    msgs = _with_prompt_cache(messages, resolved.kind)

    runnable: Any = model
    if tools:
        runnable = model.bind_tools(list(tools))
    if schema is not None:
        runnable = model.with_structured_output(schema, method=_structured_method(resolved.kind), include_raw=True)

    trace_id = lfc.new_trace_id()
    tags = [f"role:{ctx.role}", f"model:{resolved.alias}", *ctx.tags]
    if ctx.group_id:
        tags.append(f"group:{ctx.group_id}")
    meta = {
        "run_id": ctx.run_id,
        "agent_id": ctx.agent_id,
        "group_id": ctx.group_id,
        "role": ctx.role,
        "model_alias": resolved.alias,
        "model_id": resolved.model_id,
        "fallback_from": resolved.fallback_from,
        "vision": ctx.vision,
    }
    started = time.perf_counter()
    parsed = None
    with lfc.generation(
        trace_id=trace_id,
        name=ctx.role,
        model=resolved.model_id,
        input=_preview(messages),
        session_id=ctx.run_id,
        tags=tags,
        metadata=meta,
    ) as gen:
        try:
            result = await runnable.ainvoke(msgs)
        except Exception as exc:
            if gen is not None:
                gen.update(level="ERROR", status_message=str(exc)[:500])
            log.error("llm_call_failed", role=ctx.role, model=resolved.model_id, error=str(exc)[:500])
            raise
        if schema is not None:
            raw: AIMessage = result["raw"]
            parsed = result.get("parsed")
            if parsed is None and result.get("parsing_error"):
                log.warning("structured_parse_failed", role=ctx.role, error=str(result["parsing_error"])[:300])
        else:
            raw = result
        latency_ms = int((time.perf_counter() - started) * 1000)
        usage = Usage.from_usage_metadata(getattr(raw, "usage_metadata", None))
        cost = compute_cost(router.pricing, resolved.model_id, resolved.kind, usage)
        if gen is not None:
            gen.update(
                output=_output_preview(raw, parsed),
                usage_details={
                    "input": usage.input_tokens,
                    "output": usage.output_tokens,
                    "cache_read_input_tokens": usage.cache_read_tokens,
                    "cache_creation_input_tokens": usage.cache_write_tokens,
                },
                cost_details={
                    "input": cost.input_usd,
                    "output": cost.output_usd,
                    "cache_read_input_tokens": cost.cache_read_usd,
                    "cache_creation_input_tokens": cost.cache_write_usd,
                    "total": cost.total,
                },
            )

    await _record_cost(ctx, resolved, usage, cost.total, latency_ms, trace_id)
    if schema is not None and was_cut(raw):
        room = int({**resolved.params, **overrides}.get("max_tokens") or 0)
        if 0 < room < MOST_TOKENS:
            # The end of the JSON is missing: the whole answer is lost, or its last entries (seven tools at once in one
            # run). The room was too small, not the model wrong: asked again with twice the room.
            log.warning("answer_cut", role=ctx.role, max_tokens=room, asked_again_with=min(2 * room, MOST_TOKENS))
            again = await invoke(ctx, messages, tools=tools, schema=schema, router=router,
                                 **{**overrides, "max_tokens": min(2 * room, MOST_TOKENS)})
            if again[1] is not None:
                return again
    raw.response_metadata["nightskill"] = {"cost_usd": cost.total, "model": resolved.alias,
                                           "trace_url": lfc.trace_url(trace_id)}
    return raw, parsed


def _output_preview(raw: AIMessage, parsed: Any) -> Any:
    if parsed is not None:
        return parsed.model_dump() if hasattr(parsed, "model_dump") else parsed
    out: dict[str, Any] = {"text": raw.text if hasattr(raw, "text") else str(raw.content)}
    if getattr(raw, "tool_calls", None):
        out["tool_calls"] = [{"name": t["name"], "args": t["args"]} for t in raw.tool_calls]
    return out


async def _record_cost(
    ctx: CallContext, resolved: ResolvedModel, usage: Usage, cost_usd: float, latency_ms: int, trace_id: str | None
) -> None:
    url = lfc.trace_url(trace_id)
    entry = {
        "run_id": ctx.run_id,
        "role": ctx.role,
        "agent_id": ctx.agent_id,
        "group_id": ctx.group_id,
        "alias": resolved.alias,
        "provider": resolved.provider,
        "model_id": resolved.model_id,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "cache_read_tokens": usage.cache_read_tokens,
        "cache_write_tokens": usage.cache_write_tokens,
        "cost_usd": cost_usd,
        "latency_ms": latency_ms,
        "trace_id": trace_id,
        "trace_url": url,
        "vision": ctx.vision,
    }
    log.info("llm_call", **{k: v for k, v in entry.items() if k not in ("trace_url",)})
    if not ctx.persist:
        return
    run_cost = None
    async with get_engine().begin() as conn:
        await conn.execute(insert(cost_entries).values(**entry))
        if ctx.run_id:
            res = await conn.execute(
                update(runs)
                .where(runs.c.id == ctx.run_id)
                .values(cost_usd=runs.c.cost_usd + cost_usd)
                .returning(runs.c.cost_usd)
            )
            run_cost = res.scalar_one_or_none()
        if ctx.group_id:
            await conn.execute(
                update(task_groups)
                .where(task_groups.c.id == ctx.group_id)
                .values(cost_usd=task_groups.c.cost_usd + cost_usd)
            )
    if ctx.run_id:
        await emit(
            ctx.run_id,
            "cost",
            {**entry, "run_cost_usd": run_cost},
            agent_id=ctx.agent_id,
            group_id=ctx.group_id,
        )
