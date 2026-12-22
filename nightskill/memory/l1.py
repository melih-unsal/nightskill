"""L1: running memory inside an agent's context window.

From the top of the hierarchy down, packed into a strict token budget: the index of the app's pages (one line per
screen, memory/pages.py), the page of the screen the agent is on, then single L2 notes found by vector similarity
(pgvector) and grep (ripgrep over the markdown mirror). Agents reach the rest themselves with the `memory_open`,
`memory_search` and `memory_grep` tools; the last two also serve the UI's Memory page.
"""

from __future__ import annotations

import asyncio
import re
import shutil
from typing import Any

from sqlalchemy import and_, select, update

from nightskill.config import get_settings
from nightskill.db.engine import get_engine
from nightskill.db.tables import memory_l2
from nightskill.events import emit
from nightskill.memory.embeddings import embed_query
from nightskill.memory.l2 import mirror_root

STOPWORDS = set(
    "a an the and or of to in on for with is are be this that it its how what where when which do does can i you "
    "learn explore find use using about from into by as at".split()
)


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _public(row: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in row.items() if k != "embedding"}


async def vector_search(query: str, app: str | None, k: int = 8) -> list[dict[str, Any]]:
    vec = await embed_query(query)
    dist = memory_l2.c.embedding.cosine_distance(vec)
    scope = memory_l2.c.app == app if app else True
    async with get_engine().connect() as conn:
        rows = await conn.execute(
            select(memory_l2, dist.label("dist")).where(and_(scope, memory_l2.c.status == "active")).order_by(dist).limit(k)
        )
        out = []
        for r in rows:
            item = _public(dict(r._mapping))
            item["score"] = round(1.0 - float(item.pop("dist")), 4)
            item["via"] = "vector"
            out.append(item)
        return out


async def grep_search(pattern: str, app: str | None, k: int = 8) -> list[dict[str, Any]]:
    """ripgrep over the L2 markdown mirror. Falls back to Python if rg is missing."""
    root = mirror_root()
    if not root.exists():
        return []
    folders = [root / app] if app else [root]
    folders = [f for f in folders if f.exists()]
    if not folders:
        return []
    files: list[str] = []
    rg = shutil.which("rg")
    if rg:
        proc = await asyncio.create_subprocess_exec(
            rg, "-i", "-l", "--max-count", "1", "-e", pattern, *[str(f) for f in folders],
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        )
        out, _ = await proc.communicate()
        files = out.decode().split()
    else:
        try:
            rx = re.compile(pattern, re.I)
        except re.error:
            rx = re.compile(re.escape(pattern), re.I)
        for f in folders:
            for p in f.rglob("*.md"):
                if rx.search(p.read_text(errors="ignore")):
                    files.append(str(p))
    ids = []
    for f in files:
        m = re.search(r"/(\d+)-[^/]*\.md$", f)
        if m:
            ids.append(int(m.group(1)))
    if not ids:
        return []
    async with get_engine().connect() as conn:
        rows = await conn.execute(
            select(memory_l2).where(and_(memory_l2.c.id.in_(ids[: k * 3]), memory_l2.c.status == "active",
                                         memory_l2.c.app == app if app else True))
        )
        items = [_public(dict(r._mapping)) for r in rows]
    for it in items:
        it["score"] = 0.5
        it["via"] = "grep"
    items.sort(key=lambda x: (-x["confidence"], -x["support"]))
    return items[:k]


def keywords(query: str, n: int = 4) -> list[str]:
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9+\-]{2,}", query) if w.lower() not in STOPWORDS]
    seen: list[str] = []
    for w in words:
        if w.lower() not in (s.lower() for s in seen):
            seen.append(w)
    return seen[:n]


INDEX_SHARE, PAGE_SHARE = 0.25, 0.4  # of the budget, at most: the notes get what these leave


def _cut(lines: list[str], budget: int) -> list[str]:
    """The first lines that fit in a token budget."""
    out, used = [], 0
    for line in lines:
        used += estimate_tokens(line) + 1
        if used > budget:
            break
        out.append(line)
    return out


class MemoryManager:
    """Owns one agent's L1 view."""

    def __init__(self, app: str, run_id: str | None = None, agent_id: str | None = None, budget_tokens: int | None = None):
        self.app = app
        self.run_id = run_id
        self.agent_id = agent_id
        self.budget = budget_tokens or get_settings().l1_max_tokens
        self.items: list[dict[str, Any]] = []
        self.index: list[str] = []
        self.page = ""

    async def open(self, topic: str) -> str:
        """The page about a topic, whole: what the agent asked for."""
        from nightskill.memory.pages import open_page

        return await open_page(self.app, topic)

    async def _load_pages(self, here: str | None, query: str = "") -> tuple[int, set[int]]:
        """Fills the index and the current screen's page; returns the tokens they take and the notes they stand for."""
        from nightskill.memory import pages

        self.index, self.page = [], ""
        try:
            found = await pages.pages(self.app)
        except Exception:  # noqa: BLE001 - a database from before pages existed
            return 0, set()
        mine = next((p for p in found if here == p["topic"] or here in (p["aliases"] or [])), None) if here else None
        covered = pages.left_out(found)  # not loaded unasked on any screen; memory_search still finds them
        if mine is not None:
            lines = _cut([f"This screen ({mine['title']}): {mine['body'].splitlines()[0]}", *mine["body"].splitlines()[1:]],
                         int(self.budget * PAGE_SHARE))
            if lines:
                self.page = "\n".join(lines)
                covered |= set(mine["seen"] or [])
        self.index = _cut([pages.index_line(p) for p in pages.by_query(found, query) if p is not mine], int(self.budget * INDEX_SHARE))
        spent = sum(estimate_tokens(x) + 1 for x in [*self.index, *self.page.splitlines()] if x)
        return spent + 30 * bool(spent), covered  # 30: the headings

    async def search(self, query: str, k: int = 6) -> list[dict[str, Any]]:
        return await vector_search(query, self.app, k)

    async def grep(self, pattern: str, k: int = 6) -> list[dict[str, Any]]:
        return await grep_search(pattern, self.app, k)

    async def load(self, query: str, extra_patterns: list[str] | None = None, here: str | None = None) -> list[dict[str, Any]]:
        """Rebuild L1 for a query: the page index, the page of the screen `here` (a topic of memory/pages.py), then
        vector hits + grep hits, ranked, packed into what is left of the budget."""
        spent, covered = await self._load_pages(here, query)
        try:
            hits = await self.search(query, k=10)
        except Exception:  # noqa: BLE001 - empty memory or embedder warming up
            hits = []
        patterns = (extra_patterns or []) + keywords(query)
        if patterns:
            alt = "|".join(re.escape(p) for p in patterns)
            hits += await self.grep(alt, k=6)
        best: dict[int, dict[str, Any]] = {}
        for h in hits:
            cur = best.get(h["id"])
            if cur is None or h["score"] > cur["score"]:
                best[h["id"]] = h
        ranked = sorted(best.values(), key=lambda h: h["score"] * (0.5 + h["confidence"]), reverse=True)
        chosen, used = [], spent
        for h in ranked:
            if h["id"] in covered:
                continue  # a page says it
            cost = estimate_tokens(self._line(h))
            if used + cost > self.budget:
                continue
            chosen.append(h)
            used += cost
        self.items = chosen
        if chosen:
            async with get_engine().begin() as conn:
                await conn.execute(
                    update(memory_l2)
                    .where(memory_l2.c.id.in_([c["id"] for c in chosen]))
                    .values(use_count=memory_l2.c.use_count + 1)
                )
        if self.run_id:
            await emit(
                self.run_id,
                "l1",
                {
                    "query": query[:200],
                    "budget_tokens": self.budget,
                    "used_tokens": used,
                    "page": here if self.page else None,
                    "pages": len(self.index) + bool(self.page),
                    "items": [
                        {"id": c["id"], "title": c["title"], "text": c["text"], "confidence": c["confidence"], "via": c["via"]}
                        for c in chosen
                    ],
                },
                agent_id=self.agent_id,
            )
        return chosen

    @staticmethod
    def _line(h: dict[str, Any]) -> str:
        scope = "any app" if h.get("app") is None else h.get("app")
        return f"- [L2#{h['id']} {h['kind']}, conf {h['confidence']:.2f}, {scope}] {h['title']}: {h['text']}"

    def render(self) -> str:
        parts = []
        if self.index:
            parts.append("Pages of the app's manual (memory_open with a page's name reads one):\n" + "\n".join(self.index))
        if self.page:
            parts.append(self.page)
        if self.items:
            notes = "\n".join(self._line(h) for h in self.items)
            parts.append(f"Notes:\n{notes}" if parts else notes)
        return "\n\n".join(parts) or "(nothing relevant in memory yet)"

    @staticmethod
    def render_hits(hits: list[dict[str, Any]]) -> str:
        if not hits:
            return "(no results)"
        return "\n".join(MemoryManager._line(h) for h in hits)
