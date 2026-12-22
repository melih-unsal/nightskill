"""L0: short, very valuable knowledge placed in every system prompt of an app's agents.

Lifecycle:
1. L2 items that recur (support + confirmations >= L0_MIN_OCCURRENCES), were
   loaded into an L1 at least once and have confidence >= L0_MIN_CONFIDENCE
   become promotion candidates.
2. The l0_promoter model rewrites them as short general statements.
3. A statement with confidence >= L0_AUTO_APPROVE_CONFIDENCE is approved
   automatically, and so is a confident one whose source was found again in
   another run and seen twice as often as step 1 asks (`proven`); others wait
   for the user in the Memory page.
4. Approved items can later be edited, demoted or removed.

Every learned rule belongs to the app it was learned in (its L2 sources' app). Only the
hand-written seed rules (config/l0_seed.md) are general and shown for every app.

The approved set is also written to a versioned file:
`<data>/memory/L0.md` plus `<data>/memory/l0_history/L0.v<N>.md`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, insert, or_, select, update

from nightskill.config import get_settings
from nightskill.db.engine import get_engine
from nightskill.db.tables import memory_l0, memory_l2, memory_l2_sources, memory_l3, memory_pages
from nightskill.events import emit
from nightskill.log import get_logger
from nightskill.memory.l1 import estimate_tokens
from nightskill.models.llm import CallContext, invoke
from nightskill.prompts import render

log = get_logger(__name__)


class L0Statement(BaseModel):
    text: str = Field(description="statement, under 25 words")
    confidence: float
    source_ids: list[int] = Field(description="ids of the candidate items it comes from")


class L0Proposal(BaseModel):
    statements: list[L0Statement]


async def seed_if_empty() -> int:
    async with get_engine().connect() as conn:
        n = (await conn.execute(select(func.count()).select_from(memory_l0))).scalar_one()
    if n:
        return 0
    seed = get_settings().config_dir / "l0_seed.md"
    if not seed.exists():
        return 0
    items = [line[2:].strip() for line in seed.read_text().splitlines() if line.startswith("- ")]
    async with get_engine().begin() as conn:
        for text in items:
            await conn.execute(
                insert(memory_l0).values(
                    text=text, scope="cross_app", status="approved", confidence=0.9, approved_by="seed", occurrences=0
                )
            )
    await write_versioned_file()
    return len(items)


async def approved(app: str | None = None) -> list[dict[str, Any]]:
    seed = and_(memory_l0.c.scope == "cross_app", memory_l0.c.approved_by == "seed")
    scope = or_(seed, memory_l0.c.scope == app) if app else seed
    async with get_engine().connect() as conn:
        rows = await conn.execute(
            select(memory_l0)
            .where(and_(memory_l0.c.status == "approved", scope))
            .order_by(memory_l0.c.confidence.desc(), memory_l0.c.id)
        )
        return [dict(r._mapping) for r in rows]


async def render_l0(app: str | None = None) -> str:
    """The L0 block for system prompts, cut to L0_MAX_TOKENS."""
    budget = get_settings().l0_max_tokens
    lines, used = [], 0
    for item in await approved(app):
        line = f"- {item['text']}"
        cost = estimate_tokens(line)
        if used + cost > budget:
            break
        lines.append(line)
        used += cost
    return "\n".join(lines) if lines else "(empty)"


async def list_all() -> list[dict[str, Any]]:
    async with get_engine().connect() as conn:
        rows = await conn.execute(select(memory_l0).order_by(memory_l0.c.status, memory_l0.c.confidence.desc()))
        return [dict(r._mapping) for r in rows]


async def write_versioned_file() -> str:
    mem = get_settings().memory_dir
    hist = mem / "l0_history"
    hist.mkdir(parents=True, exist_ok=True)
    version = len(list(hist.glob("L0.v*.md"))) + 1
    items = await approved_all()
    lines = [
        f"# L0 memory (version {version})",
        "",
        f"Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')}. Edit through the Memory page or the API.",
        "",
    ]
    for it in items:
        lines.append(f"- [{it['scope']}] {it['text']}  (id {it['id']}, conf {it['confidence']:.2f}, by {it['approved_by']})")
    content = "\n".join(lines) + "\n"
    (hist / f"L0.v{version}.md").write_text(content)
    (mem / "L0.md").write_text(content)
    return f"L0.v{version}.md"


async def approved_all() -> list[dict[str, Any]]:
    async with get_engine().connect() as conn:
        rows = await conn.execute(
            select(memory_l0).where(memory_l0.c.status == "approved").order_by(memory_l0.c.scope, memory_l0.c.id)
        )
        return [dict(r._mapping) for r in rows]


async def set_status(item_id: int, status: str, by: str = "user", text: str | None = None) -> dict[str, Any] | None:
    if status not in ("candidate", "approved", "rejected", "demoted"):
        raise ValueError("bad status")
    values: dict[str, Any] = {"status": status}
    if status == "approved":
        values["approved_by"] = by
    if text is not None:
        values["text"] = text.strip()[:400]
    async with get_engine().begin() as conn:
        r = (await conn.execute(update(memory_l0).where(memory_l0.c.id == item_id).values(**values).returning(memory_l0))).first()
    if r is None:
        return None
    await write_versioned_file()
    await emit(None, "l0", {"id": item_id, "status": status})
    return dict(r._mapping)


def proven(items: list[dict[str, Any]]) -> bool:
    """A rule that needs no one's word: agents that did not know of each other (another group of the same run, or
    another run) found it too. An app is learned in one run, so its groups are the witnesses that count."""
    return any(max(int(i.get("groups") or 0), len(set(i.get("runs") or []))) >= 2 for i in items)


async def _witnesses(ids: list[int]) -> dict[int, int]:
    """For each L2 item, how many groups the log lines behind it come from."""
    if not ids:
        return {}
    async with get_engine().connect() as conn:
        rows = await conn.execute(
            select(memory_l2_sources.c.l2_id, func.count(func.distinct(memory_l3.c.group_id)))
            .join(memory_l3, memory_l3.c.id == memory_l2_sources.c.l3_id)
            .where(memory_l2_sources.c.l2_id.in_(ids)).group_by(memory_l2_sources.c.l2_id))
        return {r[0]: int(r[1]) for r in rows}


async def candidates_from_l2() -> list[dict[str, Any]]:
    from nightskill.memory.pages import left_out

    s = get_settings()
    occurrences = memory_l2.c.support + memory_l2.c.confirm_count
    async with get_engine().connect() as conn:
        already = {
            sid
            for row in await conn.execute(select(memory_l0.c.source_l2))
            for sid in (row.source_l2 or [])
        }
        # A note its page left out is no rule: the page has it better, or found it doubtful.
        already |= left_out([dict(r._mapping) for r in await conn.execute(select(memory_pages.c.seen, memory_pages.c.sources))])
        rows = await conn.execute(
            select(memory_l2, occurrences.label("occ"))
            .where(
                and_(
                    memory_l2.c.status == "active",
                    occurrences >= s.l0_min_occurrences,
                    memory_l2.c.confidence >= s.l0_min_confidence,
                    memory_l2.c.use_count >= 1,
                )
            )
            .order_by(occurrences.desc())
            .limit(30)
        )
        out = []
        for r in rows:
            d = {k: v for k, v in dict(r._mapping).items() if k != "embedding"}
            if d["id"] not in already:
                out.append(d)
    seen_by = await _witnesses([d["id"] for d in out])
    return [{**d, "groups": seen_by.get(d["id"], 0)} for d in out]


async def promote(run_id: str | None = None) -> dict[str, Any]:
    """Promotion job: L2 items past the thresholds -> L0 candidates (auto approved above the bar)."""
    s = get_settings()
    cands = await candidates_from_l2()
    if not cands:
        return {"candidates": 0, "created": 0, "auto_approved": 0}
    existing = "\n".join(f"- {i['text']}" for i in await approved_all())
    lines = "\n".join(
        f"[{c['id']}] ({c['kind']}, app={c['app'] or 'any'}, seen {c['occ']}x in {len(c['apps'] or [])} app(s), "
        f"conf {c['confidence']:.2f}) {c['title']}: {c['text']}"
        for c in cands
    )
    _, parsed = await invoke(
        CallContext(role="l0_promoter", run_id=run_id, agent_id="l0-promoter", tags=["l0"]),
        [
            SystemMessage(content="You curate a tiny, high value memory for software agents."),
            HumanMessage(content=render("l0_promoter", candidates=lines, existing=existing)),
        ],
        schema=L0Proposal,
    )
    created = auto = 0
    by_id = {c["id"]: c for c in cands}
    if parsed is not None:
        async with get_engine().begin() as conn:
            for st in parsed.statements:
                sources = [i for i in st.source_ids if i in by_id]
                if not sources or not st.text.strip():
                    continue
                # One statement, one app: sources from another app would mix their wording in.
                app = by_id[sources[0]]["app"]
                sources = [i for i in sources if by_id[i]["app"] == app]
                if not app:
                    continue
                occ = sum(int(by_id[i]["occ"]) for i in sources)
                sure = st.confidence >= s.l0_auto_approve_confidence or (
                    st.confidence >= s.l0_min_confidence and proven([by_id[i] for i in sources]))
                status = "approved" if sure else "candidate"
                await conn.execute(
                    insert(memory_l0).values(
                        text=st.text.strip()[:400],
                        scope=app,
                        status=status,
                        confidence=st.confidence,
                        occurrences=occ,
                        source_l2=sources,
                        approved_by="auto" if status == "approved" else None,
                    )
                )
                created += 1
                auto += int(status == "approved")
    if auto:
        await write_versioned_file()
    result = {"candidates": len(cands), "created": created, "auto_approved": auto}
    log.info("l0_promotion", **result)
    await emit(run_id, "l0", result, agent_id="l0-promoter")
    return result
