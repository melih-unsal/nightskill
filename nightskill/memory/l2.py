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
from sqlalchemy import and_, func, insert, or_, select, text, update

from nightskill.config import get_settings
from nightskill.db.engine import get_engine
from nightskill.db.tables import memory_l2, memory_l2_sources, memory_l3
from nightskill.events import emit
from nightskill.log import get_logger
from nightskill.memory.embeddings import embed_documents, get_embedder
from nightskill.models.llm import CallContext, invoke
from nightskill.prompts import render

log = get_logger(__name__)
# How close two inferences must be to be one, by embedder: the scales differ. The hash embedder (lite mode) counts
# words, so the same fact in other words scores far below 0.90, where nothing ever merged: a real app's 372 items held
# ten versions of one sentence, each with support 1. On 210 judged pairs of that memory, pairs that pass `compatible`
# were about different things 0 of 25 times above 0.75, 2 of 21 at 0.70 to 0.75 and 5 of 20 at 0.65 to 0.70.
MERGE_SIMILARITY = {"hash": 0.70, "local": 0.90, "voyage": 0.90}
MERGE_CANDIDATES = 5  # the nearest items looked at: the closest one may be about another value

_FAMILY = {"fact": "fact", "state": "fact", "ui_pattern": "pattern", "warning": "warning", "procedure": "procedure"}
_NEGATION = re.compile(r"\b(?:not|no|never|cannot|without|fails?|failed|ignores?|ignored|nothing|unavailable)\b|n't\b", re.I)


def merge_threshold() -> float:
    return MERGE_SIMILARITY.get(getattr(get_embedder(), "name", ""), 0.90)


def _values(text: str) -> set[str]:
    """The numbers and the names that hold one ("15", "C6-7"), as they are written."""
    words = (w.strip(".,;:!?()[]{}'\"").lower() for w in text.split())
    return {w for w in words if any(c.isdigit() for c in w)}


def compatible(kind_a: str, text_a: str, kind_b: str, text_b: str) -> bool:
    """Whether two close items can be one fact. Not when they are of another kind (what a dialog holds, how to do a
    task), when each names a value the other does not (length 15 and length 20 are two readings), or when only one of
    them says that something does not happen: "works" and "does not work" share nearly every word."""
    if _FAMILY.get(kind_a, kind_a) != _FAMILY.get(kind_b, kind_b):
        return False
    a, b = _values(text_a), _values(text_b)
    if a - b and b - a:
        return False
    return bool(_NEGATION.search(text_a)) == bool(_NEGATION.search(text_b))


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


async def _nearest(conn: Any, embedding: list[float], app: str, kind: str, body: str) -> dict[str, Any] | None:
    """The active item of the app that says the same as this new one, if there is one."""
    dist = memory_l2.c.embedding.cosine_distance(embedding)
    rows = await conn.execute(
        select(memory_l2, dist.label("dist")).where(and_(memory_l2.c.app == app, memory_l2.c.status == "active"))
        .order_by(dist).limit(MERGE_CANDIDATES)
    )
    floor = merge_threshold()
    for r in rows:
        if 1.0 - float(r.dist) < floor:
            return None
        if compatible(kind, body, r.kind, f"{r.title} {r.text}"):
            return dict(r._mapping)
    return None


async def store_inference(inf: Inference, app: str, run_id: str, embedding: list[float]) -> tuple[int, bool]:
    """Insert or merge one inference. Returns (l2 id, merged?)."""
    target_app = app
    async with get_engine().begin() as conn:
        near = await _nearest(conn, embedding, target_app, inf.kind, f"{inf.title} {inf.text}")
        if near is not None:
            runs = list(dict.fromkeys([*(near["runs"] or []), run_id]))
            apps = list(dict.fromkeys([*(near["apps"] or []), app]))
            new_conf = min(0.99, max(near["confidence"], inf.confidence) + 0.02)
            # The newest wording stays when it is as sure: it was written from the app as it is now.
            newer = ({"title": inf.title[:200], "text": inf.text[:1000], "embedding": embedding}
                     if inf.confidence >= near["confidence"] else {})
            await conn.execute(
                update(memory_l2)
                .where(memory_l2.c.id == near["id"])
                .values(
                    support=memory_l2.c.support + 1,
                    confirm_count=memory_l2.c.confirm_count + 1,
                    confidence=new_conf,
                    runs=runs,
                    apps=apps,
                    **newer,
                )
            )
            l2_id, merged = near["id"], True
            item = {**near, **newer, "support": near["support"] + 1, "confidence": new_conf}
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


async def evidence_age(conn: Any, ids: list[int]) -> dict[int, int]:
    """How recent each item's evidence is: its newest log line. An old item seen again is newer than its id says."""
    if not ids:
        return {}
    rows = await conn.execute(
        select(memory_l2_sources.c.l2_id, func.max(memory_l2_sources.c.l3_id).label("last"))
        .where(memory_l2_sources.c.l2_id.in_(ids)).group_by(memory_l2_sources.c.l2_id))
    found = {r.l2_id: int(r.last) for r in rows}
    return {i: found.get(i, 0) for i in ids}


async def retire(ids: list[int], status: str) -> None:
    """Takes items out of use ("merged" into another, "superseded" by newer evidence): nothing loads them any more and
    their markdown is gone from the mirror, so grep does not find them. The rows stay, with their log lines."""
    if not ids:
        return
    async with get_engine().begin() as conn:
        rows = (await conn.execute(update(memory_l2).where(and_(memory_l2.c.id.in_(ids), memory_l2.c.status == "active"))
                                   .values(status=status).returning(memory_l2.c.mirror_path))).all()
    for r in rows:
        if r.mirror_path:
            (get_settings().data_dir / r.mirror_path).unlink(missing_ok=True)


async def compact(app: str) -> int:
    """`_compact` until nothing merges: an item that took a newer wording may now match another one."""
    merged = 0
    for _ in range(4):
        n = await _compact(app)
        merged += n
        if not n:
            break
    return merged


async def _compact(app: str) -> int:
    """Merges the duplicates already stored: memory written before items merged as they should, or two jobs that wrote
    the same fact at the same time. The oldest id stays (tools and L0 rules refer to it) with the newest wording that
    is about as sure, and the support, runs and log lines of all. Returns how many items were merged into others."""
    import numpy as np

    async with get_engine().connect() as conn:
        rows = [dict(r._mapping) for r in await conn.execute(
            select(memory_l2).where(and_(memory_l2.c.app == app, memory_l2.c.status == "active",
                                         memory_l2.c.embedding.is_not(None))).order_by(memory_l2.c.id))]
        age = await evidence_age(conn, [r["id"] for r in rows])
    if len(rows) < 2:
        return 0
    vectors = np.array([np.asarray(r["embedding"], dtype=float) for r in rows])
    close = vectors @ vectors.T
    floor = merge_threshold()
    body = [f"{r['title']} {r['text']}" for r in rows]
    clusters: list[list[int]] = []
    for i in range(len(rows)):
        # Compared with the first item of each cluster, not with any: a chain of small steps must not join two facts.
        fits = [c for c in clusters if close[i][c[0]] >= floor
                and all(compatible(rows[i]["kind"], body[i], rows[j]["kind"], body[j]) for j in c)]
        if fits:
            max(fits, key=lambda c: close[i][c[0]]).append(i)
        else:
            clusters.append([i])
    merged = 0
    for cluster in (c for c in clusters if len(c) > 1):
        items = [rows[i] for i in cluster]
        keep, rest = items[0], items[1:]
        best = max(i["confidence"] for i in items)
        text_of = max((i for i in items if i["confidence"] >= best - 0.1), key=lambda i: (age[i["id"]], i["id"]))
        support = sum(i["support"] for i in items)
        values = {
            "title": text_of["title"], "text": text_of["text"], "kind": text_of["kind"], "embedding": text_of["embedding"],
            "support": support, "confirm_count": sum(i["confirm_count"] for i in items) + len(rest),
            "use_count": max(i["use_count"] for i in items), "confidence": min(0.99, best + 0.02 * len(rest)),
            "runs": list(dict.fromkeys(r for i in items for r in i["runs"] or [])),
        }
        gone = [i["id"] for i in rest]
        async with get_engine().begin() as conn:
            await conn.execute(update(memory_l2).where(memory_l2.c.id == keep["id"]).values(**values))
            await conn.execute(text("INSERT INTO memory_l2_sources (l2_id, l3_id) SELECT :keep, l3_id FROM memory_l2_sources "
                                    "WHERE l2_id = ANY(:gone) ON CONFLICT DO NOTHING"), {"keep": keep["id"], "gone": gone})
            sources = [r.l3_id for r in await conn.execute(
                select(memory_l2_sources.c.l3_id).where(memory_l2_sources.c.l2_id == keep["id"]))]
        await retire(gone, "merged")
        mirror = write_mirror({**keep, **values}, sources)
        async with get_engine().begin() as conn:
            await conn.execute(update(memory_l2).where(memory_l2.c.id == keep["id"]).values(mirror_path=mirror))
        merged += len(rest)
    if merged:
        log.info("l2_compacted", app=app, merged=merged, left=len(rows) - merged)
    return merged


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
                          min_rows: int = 1, apps: set[str] | None = None) -> dict[str, int]:
    """Dreaming until nothing is left (or `max_batches`). `apps` collects the apps that got new or changed items."""
    totals = {"claimed": 0, "created": 0, "merged": 0}
    for _ in range(max_batches):
        r = await consolidate(run_id, app, min_rows=min_rows)
        if not r["claimed"]:
            break
        for k in totals:
            totals[k] += r[k]
        if apps is not None and r["created"] + r["merged"]:
            apps.add(r["app"])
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
