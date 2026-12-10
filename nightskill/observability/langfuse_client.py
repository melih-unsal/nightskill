"""Langfuse integration (self-hosted). Optional: without keys, tracing is off."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

import httpx

from nightskill.config import get_settings
from nightskill.log import get_logger

log = get_logger(__name__)
_client: Any = None
_disabled = False


def get_langfuse() -> Any | None:
    global _client, _disabled
    if _client is not None or _disabled:
        return _client
    s = get_settings()
    if not (s.langfuse_public_key and s.langfuse_secret_key):
        _disabled = True
        log.info("langfuse_disabled", reason="LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY not set")
        return None
    try:
        from langfuse import Langfuse

        _client = Langfuse(
            public_key=s.langfuse_public_key,
            secret_key=s.langfuse_secret_key,
            host=s.langfuse_host,
            flush_interval=2.0,
            should_export_span=_own_span,
        )
    except Exception as exc:  # noqa: BLE001
        _disabled = True
        log.warning("langfuse_init_failed", error=str(exc))
    return _client


def _own_span(span: Any) -> bool:
    """Export only spans nightskill creates. Provider SDKs add their own GenAI spans
    (for example `anthropic.messages.create`) that would double count tokens."""
    scope = getattr(getattr(span, "instrumentation_scope", None), "name", "") or ""
    return scope.startswith("langfuse")


def new_trace_id(seed: str | None = None) -> str | None:
    lf = get_langfuse()
    if lf is None:
        return None
    from langfuse import Langfuse

    return Langfuse.create_trace_id(seed=seed)


def trace_url(trace_id: str | None) -> str | None:
    if not trace_id:
        return None
    s = get_settings()
    return f"{s.langfuse_public_url.rstrip('/')}/project/{s.langfuse_project_id}/traces/{trace_id}"


@contextmanager
def generation(
    *,
    trace_id: str | None,
    name: str,
    model: str,
    input: Any,
    session_id: str | None,
    tags: list[str],
    metadata: dict[str, Any],
) -> Iterator[Any]:
    """Wrap one LLM call in a Langfuse generation. Yields the observation or None."""
    lf = get_langfuse()
    if lf is None or trace_id is None:
        yield None
        return
    from langfuse import propagate_attributes

    str_meta = {k: str(v) for k, v in metadata.items() if v is not None}
    try:
        with propagate_attributes(session_id=session_id, tags=tags, metadata=str_meta, trace_name=name):
            with lf.start_as_current_observation(
                trace_context={"trace_id": trace_id},
                name=name,
                as_type="generation",
                model=model,
                input=input,
                metadata=metadata,
            ) as gen:
                yield gen
    except GeneratorExit:  # pragma: no cover
        raise


def flush() -> None:
    lf = get_langfuse()
    if lf is not None:
        try:
            lf.flush()
        except Exception:  # noqa: BLE001
            pass


async def session_cost(run_id: str) -> dict[str, Any] | None:
    """Sum of generation costs Langfuse recorded for one run (session). Used as a cross check.

    Uses the v2 observations API, the real time read path of Langfuse v4.
    """
    s = get_settings()
    if not (s.langfuse_public_key and s.langfuse_secret_key):
        return None
    total, count, cursor = 0.0, 0, None
    try:
        async with httpx.AsyncClient(
            base_url=s.langfuse_host, auth=(s.langfuse_public_key, s.langfuse_secret_key), timeout=10
        ) as client:
            for _ in range(200):
                params = {"sessionId": run_id, "type": "GENERATION", "fields": "core,basic,usage", "limit": 100}
                if cursor:
                    params["cursor"] = cursor
                r = await client.get("/api/public/v2/observations", params=params)
                r.raise_for_status()
                body = r.json()
                for o in body.get("data", []):
                    total += float(o.get("totalCost") or 0.0)
                    count += 1
                cursor = (body.get("meta") or {}).get("cursor")
                if not cursor:
                    break
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc)}
    return {"total_usd": total, "generations": count}
