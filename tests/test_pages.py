"""The app's manual (memory/pages.py): notes merge, one page per screen says what they add up to, and what newer
evidence proved wrong is no longer loaded. The notes are modelled on a real app's: a driver bug made every click on a
part of a design look dead, the notes said to use the keyboard, and they were still loaded 300 times after the fix."""

import asyncio

import pytest
from sqlalchemy import select, update

from nightskill.agents import graph_store
from nightskill.db.engine import get_engine
from nightskill.db.tables import memory_l0, memory_l2, memory_pages, runs
from nightskill.memory import l0, l1, l2, l3, pages
from nightskill.memory.embeddings import embed_documents

DESIGN = ["e1 page tab 'Design' [selected]", "e2 page tab 'Results'", "e3 tree item 'Lid'", "e4 push button 'Edit'",
          "e5 menu 'File'", "e6 menu 'Edit'"]
DIALOG = [*DESIGN, "e7 spin button 'Length' value='10'", "e8 push button 'OK'"]


# Topics ------------------------------------------------------------------------------------------------------------


def test_a_screen_is_one_topic_whatever_file_is_open_and_whether_it_is_saved():
    same = [pages.topic_of(t, ["w"], DESIGN)[0] for t in ("Plan (plan.ork)", "*Plan (result.ork)", "* Plan (/tmp/a b.ork) ")]
    assert set(same) == {"plan: design tab"}
    assert pages.topic_of("notes.txt - Mousepad", ["w"]) == pages.topic_of("*other.md - Mousepad", ["w"]) == ("mousepad", "Mousepad")
    assert pages.topic_of("Untitled 1", ["w"])[0] == pages.topic_of("Untitled 22", ["w"])[0]
    assert pages.topic_of("Shipping (new)", ["w"])[1] == "Shipping (new)"  # no file name: part of the title


def test_a_dialog_is_its_own_topic_and_not_the_tab_of_the_window_behind_it():
    assert pages.topic_of("Lid configuration", ["plan", "lid configuration"], DIALOG)[1] == "Lid configuration"
    assert pages.topic_of("Plan", None, DESIGN)[1] == "Plan"  # an old state that does not tell its windows
    assert pages.topic_of("Shop", ["shop"], DESIGN, route="/orders/#")[0] == "page /orders/#"


def test_a_main_window_named_after_its_document_is_one_window():
    def state(window, windows, visits=1, elements=DESIGN):
        return {"window": window, "structure": {"windows": windows}, "elements": elements, "visits": visits}

    states = [state("Plan (a.ork)", ["plan"], 9), state("New", ["new"], 2), state("Lid configuration", ["plan", "lid configuration"]),
              state("About", ["about"], elements=["e1 push button 'Close'"])]
    assert pages.one_main_window(states) == {"Plan": "Plan", "New": "Plan"}
    assert pages.one_main_window(states, known=["New"]) == {"Plan": "New", "New": "New"}  # its page has that name already
    assert pages.one_main_window(states[:1]) == {}
    assert pages.one_main_window([state("a.txt - Editor", ["- editor"]), state("Plan", ["plan"])]) == {}


# Merging -----------------------------------------------------------------------------------------------------------


def test_two_readings_or_a_yes_and_a_no_are_not_one_fact():
    assert l2.compatible("fact", "Length 15 gives 44.9%", "state", "With Length 15 it gives 44.9%")
    assert not l2.compatible("fact", "Setting Length to 15 gives 44.9%", "fact", "Setting Length to 20 gives 41.1%")
    assert l2.compatible("fact", "The dialog holds Length", "fact", "The dialog holds Length 30")  # one only says more
    assert not l2.compatible("ui_pattern", "Escape closes the dialog", "ui_pattern", "Escape does not close the dialog")
    assert not l2.compatible("fact", "The tab has New and Run", "procedure", "The tab has New and Run")


async def _note(app: str, kind: str, title: str, text: str, run: str, state: str | None, conf: float = 0.85) -> int:
    line = await l3.write(run_id=run, app=app, kind="result", text=text, state_hash=state)
    vec = (await embed_documents([f"{title}. {text}"]))[0]
    return (await l2.store_inference(l2.Inference(kind=kind, title=title, text=text, confidence=conf, sources=[line]), app, run, vec))[0]


@pytest.mark.db
async def test_the_same_fact_in_other_words_merges_with_the_hash_embedder(db):
    app = "words"
    a = await _note(app, "fact", "Settings tab contents", "The Settings tab shows the buttons New, Rename, Delete and "
                    "Duplicate, and Select color, Delete color for the selected row.", "r1", None, 0.8)
    b = await _note(app, "state", "Settings tab contents", "The Settings tab lists New, Rename, Delete and Duplicate "
                    "buttons, plus Select color and Delete color for the selected row.", "r2", None, 0.9)
    assert a == b
    item = await l2.get_item(a)
    assert item["support"] == 2 and item["runs"] == ["r1", "r2"] and "lists" in item["text"]  # the newer wording, as sure
    one = await _note(app, "fact", "Width changes the total", "Changing the Width of the box from 10 to 15 moved the total to 44.", "r1", None)
    two = await _note(app, "fact", "Width changes the total", "Changing the Width of the box from 10 to 20 moved the total to 41.", "r1", None)
    assert one != two


@pytest.mark.db
async def test_duplicates_stored_before_are_merged_into_the_oldest(db):
    app = "piles"
    texts = ["The Rename dialog sets the name of the selected row. OK applies it, Cancel leaves it unchanged.",
             "The Rename dialog sets the name of the selected row; OK applies it and Cancel leaves it unchanged."]
    ids = []
    for t in texts:
        line = await l3.write(run_id="r1", app=app, kind="result", text=t)
        vec = (await embed_documents([f"Rename dialog. {t}"]))[0]
        async with get_engine().begin() as conn:
            i = (await conn.execute(memory_l2.insert().values(app=app, kind="state", title="Rename dialog", text=t, confidence=0.8,
                                                              runs=["r1"], apps=[app], embedding=vec).returning(memory_l2.c.id))).scalar_one()
            await conn.execute(l2.memory_l2_sources.insert().values(l2_id=i, l3_id=line))
        ids.append(i)
        path = l2.write_mirror(await l2.get_item(i), [line])
        async with get_engine().begin() as conn:
            await conn.execute(update(memory_l2).where(memory_l2.c.id == i).values(mirror_path=path))
    assert await l2.compact(app) == 1 and await l2.compact(app) == 0
    kept, gone = await l2.get_item(ids[0]), await l2.get_item(ids[1])
    assert kept["support"] == 2 and kept["text"] == texts[1] and len(kept["sources"]) == 2 and gone["status"] == "merged"
    assert [p.name.split("-")[0] for p in (l2.mirror_root() / app).glob("*.md")] == [str(ids[0])]


# Pages -------------------------------------------------------------------------------------------------------------


async def _screen(app: str, h: str, window: str, windows: list[str], elements: list[str], run: str) -> None:
    await graph_store.upsert_state(app, h, window=window, elements=elements, run_id=run, screenshot=None,
                                   structure={"windows": windows, "window": windows[-1]})


async def _stale_world(app: str) -> dict[str, int]:
    """Run 1 (a driver that could not click tree rows) and run 2 (it can)."""
    async with get_engine().begin() as conn:
        for r in ("old", "new"):
            await conn.execute(runs.insert().values(id=f"{app}-{r}", app=app, goal="learn", status="done", budget_usd=1.0))
    old, new = f"{app}-old", f"{app}-new"
    await _screen(app, "d1", "Plan (plan.ork)", ["plan"], DESIGN, old)
    await _screen(app, "c1", "Lid configuration", ["plan", "lid configuration"], DIALOG, new)
    click = {"kind": "click", "selector": {"role": "push button", "name": "Edit"}}
    await graph_store.add_edge(app, "d1", "c1", click, "click|Edit", "click push button 'Edit' -> opened screen 'Lid configuration'", {}, new)
    ids = {
        "stale": await _note(app, "ui_pattern", "Part rows ignore clicks", "Clicking the Lid row then Edit showed no visible change; "
                             "the lid length needs the keyboard: press Home, Down, then Edit.", old, "d1"),
        "stale2": await _note(app, "warning", "Edit does nothing for the lid", "Edit never opened the lid length dialog; select it with "
                              "Home and Down keys instead.", old, "d1"),
        "tab": await _note(app, "fact", "Design tab", "The Design tab holds the parts tree and the Edit button.", old, "d1"),
        "recipe": await _note(app, "procedure", "Change the lid length", "Click tree item 'Lid', click push button 'Edit', type the length "
                              "into spin button 'Length', click push button 'OK'.", new, "c1", 0.95),
        "more": await _note(app, "fact", "Lid configuration fields", "The dialog holds the lid's length in centimeters.", new, "c1"),
    }
    return ids


def _writer(ids: dict[str, int]):  # noqa: ANN202
    def answer(messages, schema):  # noqa: ANN001, ANN202, ARG001
        prompt = messages[-1].content
        if "Lid configuration\n" in prompt.split("Notes about")[0]:
            return pages.Page(summary="Change the lid's length.", purpose="Sets the lid's size.", howtos=[
                pages.HowTo(task="Change the lid length", steps=["type {length} into spin button 'Length'", "click push button 'OK'"],
                            sources=[ids["recipe"], 999999])])
        assert f"[{ids['recipe']}]" in prompt and "opened screen 'Lid configuration'" in prompt
        return pages.Page(summary="Edit the parts of the plan.", purpose="Holds the parts tree and Edit.", howtos=[
            pages.HowTo(task="Change the lid length", steps=["click tree item 'Lid'", "click push button 'Edit'"], sources=[ids["recipe"]]),
            pages.HowTo(task="Invented", steps=["press F13"], sources=[])],
            obsolete=[pages.Obsolete(id=ids["stale"], by=ids["recipe"]), pages.Obsolete(id=ids["stale2"], by=0),
                      pages.Obsolete(id=ids["recipe"], by=ids["stale"])])
    return answer


@pytest.mark.db
async def test_pages_replace_the_notes_that_newer_evidence_proved_wrong(db, fake_llm):
    app = "boxes"
    ids = await _stale_world(app)
    query = "change the lid length"
    before = {h["id"] for h in await l1.MemoryManager(app).load(query)}
    assert {ids["stale"], ids["stale2"]} <= before  # what an agent was given: the wrong way next to the right one

    fake_llm.answers["page_writer"] = _writer(ids)
    got = await pages.distill(app, "boxes-new", min_new=1)
    assert got["pages"] == 2 and got["superseded"] == 2
    async with get_engine().connect() as conn:
        status = {r.id: r.status for r in await conn.execute(select(memory_l2.c.id, memory_l2.c.status).where(memory_l2.c.app == app))}
    # The recipe is not of that screen and newer than the note named as its replacement: it stays.
    assert [k for k, i in ids.items() if status[i] == "superseded"] == ["stale", "stale2"] and status[ids["recipe"]] == "active"

    mm = l1.MemoryManager(app)
    loaded = {h["id"] for h in await mm.load(query, here="plan: design tab")}
    shown = mm.render()
    assert not loaded & {ids["stale"], ids["stale2"]} and "Home" not in shown
    assert "This screen (Plan: Design tab)" in shown and "click tree item 'Lid'" in shown and "F13" not in shown
    assert "- Lid configuration: Change the lid's length." in shown  # the other page is in the index
    assert not await l1.grep_search("Home, Down", app)
    assert "type {length}" in await mm.open("the lid configuration") and "Pages:" in await mm.open("printer")

    folder = pages.mirror_root() / app
    assert "(lid-configuration.md)" in (folder / "index.md").read_text() and (folder / "plan-design-tab.md").exists()

    # Nothing new: no call. One new note is enough only before the tools are written.
    calls = len(fake_llm.calls)
    assert (await pages.distill(app, min_new=1))["pages"] == 0
    await _note(app, "fact", "Lid material", "The dialog also shows a material combo box.", "boxes-new", "c1")
    assert (await pages.distill(app))["pages"] == 0 and len(fake_llm.calls) == calls
    assert (await pages.distill(app, min_new=1))["pages"] == 1


@pytest.mark.db
async def test_codegen_reads_the_pages_first_and_their_evidence_counts(db, fake_llm):
    from nightskill.generation.pipeline import _knowledge

    app = "boxes3"
    ids = await _stale_world(app)
    loose = await _note(app, "procedure", "Print the plan", "Press ctrl+p, then click push button 'Print'.", "boxes3-new", None)
    text, allowed, _ = await _knowledge(app, "change the lid length")
    assert "Home, Down" in text  # single notes only
    fake_llm.answers["page_writer"] = _writer(ids)
    await pages.distill(app, min_new=1)
    text, allowed, items = await _knowledge(app, "change the lid length")
    assert text.index("### Lid configuration") < text.index("### Single notes") and "Home" not in text
    assert f"L2#{ids['recipe']}" in text and {ids["recipe"], loose} <= allowed and ids["stale"] not in allowed
    assert ids["recipe"] in {i["id"] for i in items}


def test_a_note_is_retired_only_by_newer_evidence():
    note = {"runs": ["r1"]}
    own = {1: note, 2: note, 3: {"runs": ["r3"]}, 4: note, 5: note}
    age, order = {1: 10, 2: 50, 3: 60, 4: 11, 5: 12, 9: 40}, {"r1": 0, "r2": 1, "r3": 2}
    page = pages.Page(summary="s", purpose="p", howtos=[pages.HowTo(task="t", steps=["a"], sources=[5])], obsolete=[
        pages.Obsolete(id=1, by=9),  # newer
        pages.Obsolete(id=2, by=9),  # the note is newer than its replacement
        pages.Obsolete(id=3, by=0),  # seen again in a run after the effects
        pages.Obsolete(id=4, by=0),  # a verified tool stands on it
        pages.Obsolete(id=5, by=9),  # the page cites it
        pages.Obsolete(id=77, by=9), pages.Obsolete(id=9, by=1)])  # not given; another screen's
    assert pages.accept_obsolete(page, own, {1, 2, 3, 4, 5, 9}, age, order, effects_run=1, proven={4}) == [1]
    page.obsolete = [pages.Obsolete(id=1, by=0)]
    assert pages.accept_obsolete(page, own, {1}, age, order, effects_run=1, proven=set()) == [1]
    assert pages.accept_obsolete(page, own, {1}, age, order, effects_run=-1, proven=set()) == []  # nothing was seen to work


# L0 ----------------------------------------------------------------------------------------------------------------


@pytest.mark.db
async def test_a_rule_found_again_in_another_run_reaches_l0_and_leaves_it_when_disproved(db, fake_llm):
    app = "rules"
    text = "Select a tree row before Edit, or Edit opens another part."
    i = [await _note(app, "ui_pattern", "Select a row first", text, r, None) for r in ("a", "b", "b", "b")][0]
    async with get_engine().begin() as conn:
        await conn.execute(update(memory_l2).where(memory_l2.c.id == i).values(use_count=1))
    fake_llm.answers["l0_promoter"] = l0.L0Proposal(statements=[l0.L0Statement(text=text, confidence=0.88, source_ids=[i])])
    assert (await l0.promote("b"))["auto_approved"] == 1  # nobody has to confirm it
    assert text in await l0.render_l0(app)
    await l2.retire([i], "superseded")
    assert await pages.demote_orphans(app) == 1 and text not in await l0.render_l0(app)
    async with get_engine().connect() as conn:
        assert (await conn.execute(select(memory_l0.c.status).where(memory_l0.c.scope == app))).scalar_one() == "demoted"


async def test_a_finished_lite_run_waits_for_its_memory_jobs(monkeypatch):
    from nightskill import lite
    from nightskill.queue import base, inline, tasks

    done = []

    async def promote(payload):  # noqa: ANN001, ANN202
        await asyncio.sleep(0.2)  # the model call that was cancelled
        done.append(payload)

    async def forever(payload):  # noqa: ANN001, ANN202, ARG001
        await asyncio.sleep(60)

    q = inline.InlineQueue()
    monkeypatch.setattr(base, "get_queue", lambda: q)
    monkeypatch.setitem(tasks.TASKS, "promote_l0", promote)
    monkeypatch.setitem(tasks.TASKS, "learn_run", forever)
    await q.enqueue("promote_l0", {"n": 1})
    await q.enqueue("learn_run", {})
    await asyncio.wait_for(lite._stop_tasks(finish_memory=True), 5)
    assert done == [{"n": 1}] and not q.tasks
    await q.enqueue("promote_l0", {"n": 2})
    await lite._stop_tasks()  # Ctrl-C: nothing is waited for
    assert len(done) == 1


@pytest.mark.db
async def test_consolidating_queues_the_pages_of_the_apps_it_touched(db, fake_llm, monkeypatch):
    from nightskill.queue import base, tasks

    queued = []

    class Queue:
        async def enqueue(self, task, payload):  # noqa: ANN001, ANN202
            queued.append((task, payload))

    monkeypatch.setattr(base, "get_queue", lambda: Queue())
    line = await l3.write(run_id="run-q", app="queueapp", kind="result", text="After click 'Run': 3 rows")
    fake_llm.answers["memory_consolidator"] = l2.Consolidation(inferences=[
        l2.Inference(kind="fact", title="Run fills the table", text="Run fills the table with 3 rows.", confidence=0.9, sources=[line])])
    await tasks.consolidate_l2({"run_id": "run-q"})
    assert queued == [("distill_pages", {"run_id": "run-q", "app": "queueapp", "promote": False})]


def test_an_agent_with_memory_can_open_the_pages_its_index_lists():
    from nightskill.agents.tools import DEFAULT_TOOLS, validate

    assert "memory_open" in DEFAULT_TOOLS and "memory_open" in validate(["click", "memory_search"])
    assert "memory_open" not in validate(["click"])


@pytest.mark.db
async def test_the_table_is_there(db):
    async with get_engine().connect() as conn:
        await conn.execute(select(memory_pages).limit(1))
