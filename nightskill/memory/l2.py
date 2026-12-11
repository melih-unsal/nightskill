"""L2: inferences derived from L3, each with references to its L3 sources.

Produced asynchronously by background "dreaming" jobs (TaskQueue), never on
the agents' hot path. Several jobs can run in parallel: each one claims a
disjoint batch of unconsolidated L3 rows with UPDATE ... RETURNING.
L2 items are stored with an embedding in pgvector and mirrored as markdown
files so agents can also grep them.

Every L2 item belongs to one app (`app` is never NULL): knowledge learned in one app is only
loaded for that app, so a calculator's "main window" never shows up in a text editor's memory.
"Escape closes menus" may be learned once per app; that costs a few rows and keeps each app's
memory in its own words.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field
from sqlalchemy import and_, insert, or_, select, text, update

from nightskill.config import get_settings
from nightskill.db.engine import get_engine
from nightskill.db.tables import memory_l2, memory_l2_sources, memory_l3
from nightskill.events import emit
from nightskill.log import get_logger
from nightskill.memory.embeddings import embed_documents
from nightskill.models.llm import CallContext, invoke
from nightskill.prompts import render

log = get_logger(__name__)
MERGE_SIMILARITY = 0.90


class Inference(BaseModel):
    kind: Literal["fact", "procedure", "state", "warning", "ui_pattern"]
    title: str = Field(description="5 to 10 words")
    text: str = Field(description="the inference, under 40 words")
    confidence: float = Field(description="0 to 1")
    sources: list[int] = Field(description="ids of the log lines that support it")
    tags: list[str] = Field(default_factory=list)


class Consolidation(BaseModel):
    inferences: list[Inference]


def mirror_root() -> Path:
    return get_settings().memory_dir / "l2"


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:50] or "item"


def write_mirror(item: dict[str, Any], sources: list[int]) -> str:
    folder = mirror_root() / (item.get("app") or "_unknown")
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob(f"{item['id']}-*.md"):
        old.unlink()
    path = folder / f"{item['id']}-{_slug(item['title'])}.md"
    body = (
        "---\n"
        f"id: {item['id']}\n"
        f"app: {item.get('app')}\n"
        f"kind: {item['kind']}\n"
        f"confidence: {item['confidence']:.2f}\n"
        f"support: {item.get('support', 1)}\n"
        f"sources: [{', '.join(str(s) for s in sorted(set(sources)))}]\n"
        f"tags: [{', '.join(item.get('tags') or [])}]\n"
        "---\n"
        f"# {item['title']}\n\n{item['text']}\n"
    )
    path.write_text(body)
    return str(path.relative_to(get_settings().data_dir))


async def _claim(run_id: str | None, app: str | None, limit: int) -> list[dict[str, Any]]:
    # Action rows are left out: the result row of the same step already says what was done and what it did.
    sub = select(memory_l3.c.id).where(and_(memory_l3.c.consolidated.is_(False), memory_l3.c.kind != "action"))
    if run_id:
        sub = sub.where(memory_l3.c.run_id == run_id)
    if app:
        sub = sub.where(memory_l3.c.app == app)
    sub = sub.order_by(memory_l3.c.id).limit(limit).with_for_update(skip_locked=True)
    async with get_engine().begin() as conn:
        rows = await conn.execute(
            update(memory_l3)
            .where(memory_l3.c.id.in_(sub.scalar_subquery()))
            .values(consolidated=True)
            .returning(memory_l3.c.id, memory_l3.c.app, memory_l3.c.kind, memory_l3.c.text, memory_l3.c.run_id)
        )
        return [dict(r._mapping) for r in rows]


async def _pending(run_id: str | None, app: str | None) -> int:
    from sqlalchemy import func

    q = select(func.count()).select_from(memory_l3).where(and_(memory_l3.c.consolidated.is_(False), memory_l3.c.kind != "action"))
    if run_id:
        q = q.where(memory_l3.c.run_id == run_id)
    if app:
        q = q.where(memory_l3.c.app == app)
    async with get_engine().connect() as conn:
        return int((await conn.execute(q)).scalar_one())


async def adopt_cross_app_items() -> int:
    """One-time move of the old shared ("cross_app") items to the app they were learned in.

    Their text was written in that app's words ("returning to the main calculator window"), so
    each goes back to the first app in its `apps`. Learned L0 rules follow their L2 sources; the
    hand-written seed rules stay general. Safe to run on every start: it only touches NULL apps."""
    from nightskill.db.tables import memory_l0

    async with get_engine().begin() as conn:
        rows = [dict(r._mapping) for r in await conn.execute(select(memory_l2).where(memory_l2.c.app.is_(None)))]
        for r in rows:
            origin = (r["apps"] or [None])[0]
            if origin:
                await conn.execute(update(memory_l2).where(memory_l2.c.id == r["id"]).values(app=origin))
                r["app"] = origin
        learned = await conn.execute(
            select(memory_l0).where(and_(memory_l0.c.scope == "cross_app",
                                         or_(memory_l0.c.approved_by.is_(None), memory_l0.c.approved_by != "seed"))))
        for item in learned:
            first = (item.source_l2 or [None])[0]
            app = first and (await conn.execute(select(memory_l2.c.app).where(memory_l2.c.id == first))).scalar_one_or_none()
            if app:
                await conn.execute(update(memory_l0).where(memory_l0.c.id == item.id).values(scope=app))
    moved = 0
    for r in rows:
        if not r.get("app"):
            continue
        async with get_engine().connect() as conn:
            sources = [x.l3_id for x in await conn.execute(select(memory_l2_sources.c.l3_id).where(memory_l2_sources.c.l2_id == r["id"]))]
        if r.get("mirror_path"):
            (get_settings().data_dir / r["mirror_path"]).unlink(missing_ok=True)
        mirror = write_mirror(r, sources)
        async with get_engine().begin() as conn:
            await conn.execute(update(memory_l2).where(memory_l2.c.id == r["id"]).values(mirror_path=mirror))
        moved += 1
    if moved:
        log.info("l2_cross_app_adopted", items=moved)
    return moved


async def _release(ids: list[int]) -> None:
    async with get_engine().begin() as conn:
        await conn.execute(update(memory_l3).where(memory_l3.c.id.in_(ids)).values(consolidated=False))


async def _known_titles(app: str, limit: int = 40) -> str:
    async with get_engine().connect() as conn:
        rows = await conn.execute(
            select(memory_l2.c.title, memory_l2.c.support)
            .where(and_(memory_l2.c.status == "active", memory_l2.c.app == app))
            .order_by(memory_l2.c.support.desc())
            .limit(limit)
        )
        return "\n".join(f"- {r.title} (support {r.support})" for r in rows)


async def _nearest(conn: Any, embedding: list[float], app: str) -> tuple[dict[str, Any] | None, float]:
    scope = memory_l2.c.app == app
    dist = memory_l2.c.embedding.cosine_distance(embedding)
    r = (
        await conn.execute(
            select(memory_l2, dist.label("dist")).where(and_(scope, memory_l2.c.status == "active")).order_by(dist).limit(1)
        )
    ).first()
    if r is None:
        return None, 0.0
    return dict(r._mapping), 1.0 - float(r.dist)


async def store_inference(inf: Inference, app: str, run_id: str, embedding: list[float]) -> tuple[int, bool]:
    """Insert or merge one inference. Returns (l2 id, merged?)."""
    target_app = app
    async with get_engine().begin() as conn:
        near, sim = await _nearest(conn, embedding, target_app)
        if near is not None and sim >= MERGE_SIMILARITY:
            runs = list(dict.fromkeys([*(near["runs"] or []), run_id]))
            apps = list(dict.fromkeys([*(near["apps"] or []), app]))
            new_conf = min(0.99, max(near["confidence"], inf.confidence) + 0.02)
            await conn.execute(
                update(memory_l2)
                .where(memory_l2.c.id == near["id"])
                .values(
                    support=memory_l2.c.support + 1,
                    confirm_count=memory_l2.c.confirm_count + 1,
                    confidence=new_conf,
                    runs=runs,
                    apps=apps,
                )
            )
            l2_id, merged = near["id"], True
            item = {**near, "support": near["support"] + 1, "confidence": new_conf}
        else:
            l2_id = (
                await conn.execute(
                    insert(memory_l2)
                    .values(
                        app=target_app,
                        kind=inf.kind,
                        title=inf.title[:200],
                        text=inf.text[:1000],
                        confidence=max(0.0, min(1.0, inf.confidence)),
                        runs=[run_id],
                        apps=[app],
                        tags=inf.tags[:8],
                        embedding=embedding,
                    )
                    .returning(memory_l2.c.id)
                )
            ).scalar_one()
            merged = False
            item = {
                "id": l2_id,
                "app": target_app,
                "kind": inf.kind,
                "title": inf.title,
                "text": inf.text,
                "confidence": inf.confidence,
                "support": 1,
                "tags": inf.tags,
            }
        for src in set(inf.sources):
            await conn.execute(
                text("INSERT INTO memory_l2_sources (l2_id, l3_id) VALUES (:a, :b) ON CONFLICT DO NOTHING"),
                {"a": l2_id, "b": src},
            )
        all_sources = [
            r.l3_id for r in await conn.execute(select(memory_l2_sources.c.l3_id).where(memory_l2_sources.c.l2_id == l2_id))
        ]
    mirror = write_mirror(item, all_sources)
    async with get_engine().begin() as conn:
        await conn.execute(update(memory_l2).where(memory_l2.c.id == l2_id).values(mirror_path=mirror))
    return l2_id, merged


async def consolidate(run_id: str | None = None, app: str | None = None, batch: int | None = None,
                      min_rows: int = 1) -> dict[str, Any]:
    """One dreaming job: claim a batch of L3 items, infer, store L2 with references.

    `min_rows` skips small batches: one call per 80 rows costs far less than four calls per 20,
    and the rest is consolidated before the tools are generated anyway."""
    batch = batch or get_settings().l2_batch_size
    if min_rows > 1 and await _pending(run_id, app) < min_rows:
        return {"claimed": 0, "created": 0, "merged": 0}
    claimed = await _claim(run_id, app, batch)
    if not claimed:
        return {"claimed": 0, "created": 0, "merged": 0}
    app_name = app or claimed[0]["app"]
    the_run = run_id or claimed[0]["run_id"]
    ids = {c["id"] for c in claimed}
    lines = "\n".join(f"[{c['id']}] {c['kind']}: {c['text'][:400]}" for c in claimed)
    try:
        prompt = render("consolidator", app=app_name, items=lines, existing=await _known_titles(app_name))
        _, parsed = await invoke(
            CallContext(role="memory_consolidator", run_id=the_run, agent_id="dreamer", tags=["dreaming"]),
            [SystemMessage(content="You write precise, evidence-backed memory for software agents."), HumanMessage(content=prompt)],
            schema=Consolidation,
        )
    except Exception:
        await _release(list(ids))
        raise
    created = merged = 0
    if parsed is not None:
        good = []
        for inf in parsed.inferences:
            inf.sources = [s for s in inf.sources if s in ids]
            if inf.sources and inf.text.strip():
                good.append(inf)
        vectors = await embed_documents([f"{i.title}. {i.text}" for i in good])
        for inf, vec in zip(good, vectors):
            _, was_merged = await store_inference(inf, app_name, the_run, vec)
            merged += int(was_merged)
            created += int(not was_merged)
    result = {"claimed": len(claimed), "created": created, "merged": merged, "app": app_name}
    log.info("l2_consolidated", run_id=the_run, **result)
    await emit(the_run, "l2", result, agent_id="dreamer")
    return result


async def consolidate_all(run_id: str | None = None, app: str | None = None, max_batches: int = 20,
                          min_rows: int = 1) -> dict[str, int]:
    totals = {"claimed": 0, "created": 0, "merged": 0}
    for _ in range(max_batches):
        r = await consolidate(run_id, app, min_rows=min_rows)
        if not r["claimed"]:
            break
        for k in totals:
            totals[k] += r[k]
    return totals


async def get_item(l2_id: int) -> dict[str, Any] | None:
    async with get_engine().connect() as conn:
        r = (await conn.execute(select(memory_l2).where(memory_l2.c.id == l2_id))).first()
        if r is None:
            return None
        item = dict(r._mapping)
        item.pop("embedding", None)
        src = await conn.execute(
            select(memory_l3)
            .join(memory_l2_sources, memory_l2_sources.c.l3_id == memory_l3.c.id)
            .where(memory_l2_sources.c.l2_id == l2_id)
            .order_by(memory_l3.c.id)
        )
        item["sources"] = [dict(s._mapping) for s in src]
    return item
