"""What the memory layer does to a real app's notes: before and after merging and pages.

    ANTHROPIC_API_KEY=... NIGHTSKILL_DATABASE_URL=<a COPY of a database> python scripts/bench/memory.py APP \
        --query "change the nose cone length" --stale "keyboard|Home/Down|ignore single clicks"

It writes to the database it is given (merges, retires, writes pages), so give it a copy: pg_dump the real one into a
new database first. `--stale` is a regular expression for claims known to be wrong today: the table counts how many of
them the app holds and how many an agent would still load for the query.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import tempfile
import time


async def measure(app: str, query: str, stale: re.Pattern[str], here: str | None) -> dict[str, float]:
    from sqlalchemy import and_, func, select

    from nightskill.db.engine import get_engine
    from nightskill.db.tables import memory_l0, memory_l2
    from nightskill.generation.pipeline import _knowledge
    from nightskill.memory.l1 import MemoryManager, estimate_tokens

    where = and_(memory_l2.c.app == app, memory_l2.c.status == "active")
    async with get_engine().connect() as conn:
        rows = (await conn.execute(select(memory_l2.c.title, memory_l2.c.text, memory_l2.c.support).where(where))).all()
        rules = (await conn.execute(select(func.count()).where(and_(memory_l0.c.scope == app, memory_l0.c.status == "approved")))).scalar_one()
    mm = MemoryManager(app)
    loaded = await mm.load(query, here=here)
    text, allowed, _ = await _knowledge(app, query)
    lines = text.splitlines()
    return {
        "active notes": len(rows),
        "notes seen more than once": sum(r.support > 1 for r in rows),
        "stale claims in memory": sum(bool(stale.search(f"{r.title} {r.text}")) for r in rows),
        "stale claims an agent loads (L1)": sum(bool(stale.search(f"{h['title']} {h['text']}")) for h in loaded)
        + sum(bool(stale.search(x)) for x in mm.page.splitlines()),
        "L1 tokens": estimate_tokens(mm.render()),
        "stale claims codegen reads": sum(bool(stale.search(x)) for x in lines),
        "codegen knowledge tokens": estimate_tokens(text),
        "notes codegen can cite": len(allowed),
        "approved L0 rules of the app": rules,
    }


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("app")
    ap.add_argument("--query", required=True)
    ap.add_argument("--stale", required=True)
    ap.add_argument("--here", help="topic key of the screen the agent is on, for the L1 after")
    ap.add_argument("--merge-only", action="store_true", help="no model call: merging alone")
    a = ap.parse_args()
    os.environ.setdefault("NIGHTSKILL_EMBEDDING_PROVIDER", "hash")
    os.environ.setdefault("NIGHTSKILL_DATA_DIR", tempfile.mkdtemp(prefix="nightskill-memory-"))
    from nightskill.db.engine import init_db
    from nightskill.memory import l0, l2, pages

    await init_db()
    stale = re.compile(a.stale, re.I)
    before = await measure(a.app, a.query, stale, a.here)
    merged = await l2.compact(a.app)
    middle = await measure(a.app, a.query, stale, a.here)
    print(f"merged {merged}")
    after = None
    if not a.merge_only:
        t = time.monotonic()
        print("pages", await pages.distill(a.app, min_new=1, wait=True), f"in {time.monotonic() - t:.0f} s")
        print("L0", await l0.promote())
        after = await measure(a.app, a.query, stale, a.here)
    print(f"\n| {'':34} | before | merged | pages |\n| --- | ---: | ---: | ---: |")
    for k, v in before.items():
        print(f"| {k:34} | {v:6} | {middle[k]:6} | {after[k] if after else '':5} |")


if __name__ == "__main__":
    asyncio.run(main())
