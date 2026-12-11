"""L3 -> L2 (dreaming) -> L1 (retrieval) -> L0 (promotion), against a real pgvector database."""

import pytest
from sqlalchemy import select, update

from nightskill.db.engine import get_engine
from nightskill.db.tables import memory_l0, memory_l2, memory_l3
from nightskill.memory import l0, l1, l2, l3

pytestmark = [pytest.mark.db]
APP = "calculator"


async def _l3(text: str, run: str = "run-mem") -> int:
    return await l3.write(run_id=run, app=APP, kind="result", text=text, agent_id="explorer-1", step=1)


async def test_dreaming_creates_l2_with_l3_references_and_markdown_mirror(db, fake_llm):
    a = await _l3("clicked button '7' then '*' then '6' then '=': display shows 42")
    b = await _l3("clicked 'C': display shows 0")
    fake_llm.answers["memory_consolidator"] = l2.Consolidation(inferences=[
        l2.Inference(kind="procedure", title="Multiply two numbers", text="Press digits, '*', digits, then '=' to multiply.",
                     confidence=0.9, sources=[a, 999_999]),
        l2.Inference(kind="fact", title="Clear resets the display", text="'C' resets the display to 0.", confidence=0.85, sources=[b]),
        l2.Inference(kind="fact", title="No evidence", text="Invented.", confidence=0.9, sources=[]),
    ])
    res = await l2.consolidate(run_id="run-mem")
    assert res["claimed"] >= 2 and res["created"] == 2  # the inference without valid sources is dropped
    async with get_engine().connect() as conn:
        assert all(r.consolidated for r in await conn.execute(select(memory_l3).where(memory_l3.c.id.in_([a, b]))))
        rows = (await conn.execute(select(memory_l2).where(memory_l2.c.title == "Multiply two numbers"))).all()
    item = await l2.get_item(rows[0].id)
    assert [s["id"] for s in item["sources"]] == [a]  # unknown source id 999999 filtered out
    mirror = (l2.mirror_root() / APP).glob(f"{item['id']}-*.md")
    text = next(mirror).read_text()
    assert "# Multiply two numbers" in text and f"sources: [{a}]" in text


async def test_same_inference_again_is_merged_not_duplicated(db, fake_llm):
    c = await _l3("again: 3 * 4 = 12")
    fake_llm.answers["memory_consolidator"] = l2.Consolidation(inferences=[
        l2.Inference(kind="procedure", title="Multiply two numbers", text="Press digits, '*', digits, then '=' to multiply.",
                     confidence=0.9, sources=[c]),
    ])
    res = await l2.consolidate(run_id="run-mem")
    assert res["merged"] == 1 and res["created"] == 0
    async with get_engine().connect() as conn:
        rows = (await conn.execute(select(memory_l2).where(memory_l2.c.title == "Multiply two numbers"))).all()
    assert len(rows) == 1 and rows[0].support == 2 and rows[0].confirm_count == 1


async def test_parallel_dreaming_jobs_claim_disjoint_batches(db):
    ids = [await _l3(f"observation {i}", run="run-claim") for i in range(10)]
    first = await l2._claim("run-claim", None, 6)
    second = await l2._claim("run-claim", None, 6)
    got1, got2 = {r["id"] for r in first}, {r["id"] for r in second}
    assert not got1 & got2 and got1 | got2 == set(ids)


async def test_l1_combines_vector_and_grep_within_the_token_budget(db):
    mm = l1.MemoryManager(APP, run_id="run-mem", agent_id="explorer-1", budget_tokens=60)
    items = await mm.load("multiply numbers with the '*' button")
    assert items, "expected hits"
    assert sum(l1.estimate_tokens(mm._line(i)) for i in items) <= 60
    assert {"vector", "grep"} & {i["via"] for i in items}
    grep = await l1.grep_search("Clear resets", APP)
    assert grep and grep[0]["title"] == "Clear resets the display"
    async with get_engine().connect() as conn:
        used = (await conn.execute(select(memory_l2.c.use_count).where(memory_l2.c.id == items[0]["id"]))).scalar_one()
    assert used >= 1
    assert "Multiply" in mm.render() or "Clear" in mm.render()


async def test_l0_promotion_respects_thresholds_and_approval(db, fake_llm, monkeypatch):
    async with get_engine().begin() as conn:
        await conn.execute(update(memory_l2).where(memory_l2.c.title == "Multiply two numbers").values(support=3, confidence=0.95, use_count=2))
        await conn.execute(update(memory_l2).where(memory_l2.c.title == "Clear resets the display").values(support=1, confidence=0.95, use_count=2))
    cands = await l0.candidates_from_l2()
    titles = {c["title"] for c in cands}
    assert "Multiply two numbers" in titles and "Clear resets the display" not in titles  # occurrences below L0_MIN_OCCURRENCES

    src = next(c["id"] for c in cands if c["title"] == "Multiply two numbers")
    fake_llm.answers["l0_promoter"] = l0.L0Proposal(statements=[
        l0.L0Statement(text="Calculators compute when you press '=' after the operands.", confidence=0.97, source_ids=[src]),
    ])
    res = await l0.promote("run-mem")
    assert res == {"candidates": len(cands), "created": 1, "auto_approved": 1}
    assert "press '='" in await l0.render_l0(APP)
    files = sorted((l0.get_settings().memory_dir / "l0_history").glob("L0.v*.md"))
    assert files, "versioned L0 file"
    assert (l0.get_settings().memory_dir / "L0.md").read_text().count("press '='") == 1

    # Already promoted sources are not proposed again.
    assert src not in {c["id"] for c in await l0.candidates_from_l2()}

    # A candidate below the auto approval bar waits for the user.
    monkeypatch.setattr(l0, "candidates_from_l2", lambda: _one(src))
    fake_llm.answers["l0_promoter"] = l0.L0Proposal(statements=[
        l0.L0Statement(text="Prefer keyboard shortcuts.", confidence=0.85, source_ids=[src]),
    ])
    assert (await l0.promote())["auto_approved"] == 0
    async with get_engine().connect() as conn:
        cand = (await conn.execute(select(memory_l0).where(memory_l0.c.text == "Prefer keyboard shortcuts."))).first()
    assert cand.status == "candidate"
    item = await l0.set_status(cand.id, "approved", by="user", text="Prefer keyboard shortcuts when they exist.")
    assert item["status"] == "approved" and item["approved_by"] == "user"


async def _one(src: int):
    return [{"id": src, "kind": "procedure", "app": APP, "occ": 3, "apps": [APP], "confidence": 0.95, "title": "t", "text": "x"}]


async def test_seed_l0(db):
    n = await l0.seed_if_empty()
    assert n == 0 or n >= 3


async def test_action_rows_are_not_sent_to_the_consolidator(db):
    """The result row of a step already says what was done: action rows only cost tokens."""
    act = await l3.write(run_id="run-act", app=APP, kind="action", text="click '7'", agent_id="a", step=1)
    res = await l3.write(run_id="run-act", app=APP, kind="result", text="After click '7': display 7", agent_id="a", step=1)
    claimed = {r["id"] for r in await l2._claim("run-act", None, 10)}
    assert res in claimed and act not in claimed


async def test_memory_of_one_app_never_reaches_another(db, fake_llm):
    other = await l3.write(run_id="run-iso", app="texteditor", kind="result", agent_id="a", step=1,
                           text="Escape closed the Search menu of the editor")
    fake_llm.answers["memory_consolidator"] = l2.Consolidation(inferences=[
        l2.Inference(kind="ui_pattern", title="Escape closes the editor menus", text="Escape closes an open menu of the editor.",
                     confidence=0.95, sources=[other]),
    ])
    await l2.consolidate(run_id="run-iso")
    async with get_engine().connect() as conn:
        row = (await conn.execute(select(memory_l2).where(memory_l2.c.title == "Escape closes the editor menus"))).first()
    assert row.app == "texteditor"
    calc = await l1.vector_search("Escape closes an open menu", APP, k=20)
    assert all(i["app"] == APP for i in calc)
    assert not await l1.grep_search("editor menus", APP)
    assert await l1.grep_search("editor menus", "texteditor")


async def test_old_shared_items_are_adopted_by_the_app_they_came_from(db):
    from nightskill.memory.embeddings import embed_documents

    vec = (await embed_documents(["Escape returns to the main calculator window"]))[0]
    async with get_engine().begin() as conn:
        l2_id = (await conn.execute(memory_l2.insert().values(
            app=None, kind="ui_pattern", title="Escape returns to the calculator", text="Escape returns to the main calculator window.",
            confidence=0.9, runs=["r"], apps=[APP, "texteditor"], embedding=vec).returning(memory_l2.c.id))).scalar_one()
        l0_id = (await conn.execute(memory_l0.insert().values(
            text="Escape returns to the main calculator window.", scope="cross_app", status="approved", confidence=0.95,
            source_l2=[l2_id], approved_by="auto").returning(memory_l0.c.id))).scalar_one()
    assert await l2.adopt_cross_app_items() >= 1
    async with get_engine().connect() as conn:
        assert (await conn.execute(select(memory_l2.c.app).where(memory_l2.c.id == l2_id))).scalar_one() == APP
        assert (await conn.execute(select(memory_l0.c.scope).where(memory_l0.c.id == l0_id))).scalar_one() == APP
    assert "calculator window" not in await l0.render_l0("texteditor")
    assert "calculator window" in await l0.render_l0(APP)
