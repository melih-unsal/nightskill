"""The capability catalog: every path of the app graph gets a verdict, near copies are dropped."""

from __future__ import annotations

import pytest

from nightskill.agents import catalog as C
from nightskill.agents import graph_store

APP = "catwriter"


def click(role: str, name: str) -> dict:
    return {"kind": "click", "selector": {"role": role, "name": name, "path": "0"}}


def test_paths_follow_the_shortest_route_and_skip_navigation():
    states = [{"hash": "root", "window": "Writer", "name": "Main", "elements": ["e1 menu 'Format'"]},
              {"hash": "fmt", "window": "Writer", "name": "Format menu", "elements": ["e2 menu item 'Character...'"]},
              {"hash": "chr", "window": "Character", "name": "Character dialog",
               "elements": ["e3 page tab 'Position'", "e4 radio button '90 degrees'", "e5 push button 'OK'"]}]
    edges = [
        {"from_hash": "root", "to_hash": "fmt", "action": click("menu", "Format"), "description": "opened the menu"},
        {"from_hash": "fmt", "to_hash": "chr", "action": click("menu item", "Character..."), "description": "opened Character"},
        {"from_hash": "chr", "to_hash": "root", "action": click("push button", "OK"), "description": "closed"},
        {"from_hash": "root", "to_hash": "root", "action": {"kind": "key", "keys": "ctrl+b"}, "description": "bold on"},
        {"from_hash": "root", "to_hash": "?", "action": click("menu item", "Exit"), "description": "x", "dangerous": True},
    ]
    paths = {p["key"]: p for p in C.candidate_paths(states, edges, set())}
    # The menu and OK only move around; Exit was never done.
    assert set(paths) == {"menu item|Character...", "key|ctrl+b"}
    p = paths["menu item|Character..."]
    assert [s["name"] for s in p["path"]] == ["Format", "Character..."]
    assert "radio button '90 degrees'" in p["controls"] and p["screen"] == "Character"
    assert C.parse_line("e4 radio button '90 degrees' [checked]") == ("radio button", "90 degrees")
    # The same button pressed on an empty page and on a page with text: the effect that shows something is kept.
    brk = [*edges, {"from_hash": "chr", "to_hash": "chr", "action": click("push button", "Page Break"),
                    "description": "click push button 'Page Break' -> no visible change"},
           {"from_hash": "fmt", "to_hash": "fmt", "action": click("push button", "Page Break"),
            "description": "display/text: 'Page 1 of 1' -> 'Pages 1 and 2 of 2'"}]
    (pb,) = [p for p in C.candidate_paths(states, brk, set()) if p["key"] == "push button|Page Break"]
    assert pb["effect"] == "display/text: 'Page 1 of 1' -> 'Pages 1 and 2 of 2'"
    # A dialog over the main window: what the action brought up comes first, whatever the order on screen.
    main = {"elements": [f"e{i} push button 'Tool {i}'" for i in range(60)] + ["e70 text 'Document' value='hi'"]}
    dialog = {"elements": main["elements"][:-1] + ["e70 text 'Document' value='hi there' [focused]",
                                                   "e85 spin button 'Rows' value='2'", "e102 push button 'Insert'"]}
    assert C.controls_of(dialog, before=main)[:2] == ["spin button 'Rows' value='2'", "push button 'Insert'"]
    assert len(C.controls_of(dialog, before=main)) == 40
    # Already in the catalog: not asked again.
    assert set(p["key"] for p in C.candidate_paths(states, edges, {"key|ctrl+b"})) == {"menu item|Character..."}


@pytest.mark.usefixtures("db")
async def test_every_path_gets_a_verdict_and_copies_are_dropped(monkeypatch):
    for h, window, els in (("r", "Writer", ["e1 menu 'Format'"]), ("m", "Writer", ["e2 menu item 'Bold'"]),
                           ("d", "Word Count", ["e3 text 'Words'", "e4 push button 'Close'"])):
        await graph_store.upsert_state(APP, h, window=window, elements=els, run_id="r1", screenshot=None)
    await graph_store.add_edge(APP, "r", "m", click("menu", "Format"), "menu|Format", "opened", {}, "r1")
    await graph_store.add_edge(APP, "m", "r", click("menu item", "Bold"), "menu item|Bold", "text bold", {}, "r1")
    await graph_store.add_edge(APP, "r", "r", {"kind": "key", "keys": "ctrl+b"}, "key|ctrl+b", "text bold", {}, "r1")
    await graph_store.add_edge(APP, "r", "d", click("menu item", "Word Count"), "menu item|Word Count", "dialog", {}, "r1")
    await graph_store.add_edge(APP, "r", "r", click("push button", "Tip of the Day"), "push button|Tip", "a tip", {}, "r1")

    asked: list[str] = []

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        text = str(messages[-1].content)
        asked.append(text)
        if schema is C.SameAnswer:
            return None, C.SameAnswer(duplicates=["Q1"])
        out = []
        ids = [line for line in text.splitlines() if line.startswith("P")]
        for line in ids:
            pid = line.split(":")[0]
            if "Tip of the Day" in line and len(ids) > 1:
                continue  # skipped in a long batch: it has to be asked again on its own
            if "Tip of the Day" in line:
                out.append(C.PathVerdict(id=pid, verdict="nothing"))
            elif "Word Count" in line:
                out.append(C.PathVerdict(id=pid, verdict="capability", title="Count the words of the document",
                                         description="Opens Word Count and reads the number of words."))
            else:  # Bold by menu and by key: the same capability, worded alike
                out.append(C.PathVerdict(id=pid, verdict="capability", title="Make the selected text bold",
                                         description="Turns bold on for the selected text."))
        return None, C.Verdicts(paths=out)

    monkeypatch.setattr(C, "invoke", fake_invoke)
    counts = await C.update_catalog(APP, title="Writer", goal="learn it")
    assert sum("Tip of the Day" in a for a in asked) == 2
    assert counts == {"capability": 2, "duplicate": 1, "option": 0, "navigation": 0, "nothing": 1}
    caps = await C.capabilities(APP)
    assert sorted(c["title"] for c in caps) == ["Count the words of the document", "Make the selected text bold"]
    assert "route: click menu" in C.describe(caps[0]) or "route: press" in C.describe(caps[0])
    # A second update asks about nothing: every path has its verdict.
    asked.clear()
    assert not any((await C.update_catalog(APP)).values()) and not asked
    await C.mark_tried([caps[0]["id"]])
    assert [c["id"] for c in await C.capabilities(APP, untried=True)] == [caps[1]["id"]]


OTHER = "writer-never-judged"


@pytest.mark.usefixtures("db")
async def test_a_path_the_model_never_judged_is_asked_again_later(monkeypatch):
    await graph_store.upsert_state(OTHER, "r", window="Writer", elements=["e1 push button 'Save'"], run_id="r1",
                                   screenshot=None)
    await graph_store.add_edge(OTHER, "r", "r", click("push button", "Save"), "push button|Save", "saved", {}, "r1")
    answers: list[list[C.PathVerdict]] = [[], [], [C.PathVerdict(id="P1", verdict="capability", title="Save the document",
                                                                 description="Saves it.")]]

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        return None, C.Verdicts(paths=answers.pop(0))

    monkeypatch.setattr(C, "invoke", fake_invoke)
    assert not any((await C.update_catalog(OTHER)).values())
    assert await C.known_keys(OTHER) == set()
    assert (await C.update_catalog(OTHER))["capability"] == 1


SHORTCUTS = "writer-shortcuts"


@pytest.mark.usefixtures("db")
async def test_the_model_names_a_copy_of_a_capability_it_was_shown(monkeypatch):
    await graph_store.upsert_state(SHORTCUTS, "r", window="Writer", elements=["e1 toggle button 'Bold'"], run_id="r1",
                                   screenshot=None)
    await graph_store.add_edge(SHORTCUTS, "r", "r", click("toggle button", "Bold"), "toggle button|Bold", "bold", {}, "r1")
    shown: list[str] = []

    async def first(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        return None, C.Verdicts(paths=[C.PathVerdict(id="P1", verdict="capability", title="Make the selected text bold",
                                                     description="Bold.")])

    monkeypatch.setattr(C, "invoke", first)
    await C.update_catalog(SHORTCUTS)
    (bold,) = await C.capabilities(SHORTCUTS)
    # The shortcut and the menu item come later, worded so that no similarity search would match them.
    await graph_store.add_edge(SHORTCUTS, "r", "r", {"kind": "key", "keys": "ctrl+b"}, "key|ctrl+b", "bold", {}, "r1")
    await graph_store.add_edge(SHORTCUTS, "r", "r", click("menu item", "Strong"), "menu item|Strong", "bold", {}, "r1")

    async def later(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        text = str(messages[-1].content)
        shown.append(text)
        out = []
        for line in (x for x in text.splitlines() if x.startswith("P")):
            pid = line.split(":")[0]
            if "ctrl+b" in line:
                out.append(C.PathVerdict(id=pid, verdict="capability", title="Embolden via keyboard",
                                         description="Shortcut.", same_as=f"C{bold['id']}"))
            else:
                out.append(C.PathVerdict(id=pid, verdict="capability", title="Strong emphasis from the menu",
                                         description="Menu.", same_as="P1" if pid != "P1" else ""))
        return None, C.Verdicts(paths=out)

    monkeypatch.setattr(C, "invoke", later)
    counts = await C.update_catalog(SHORTCUTS)
    assert f"C{bold['id']}: Make the selected text bold" in shown[0]
    assert counts["duplicate"] >= 1 and [c["id"] for c in await C.capabilities(SHORTCUTS)][0] == bold["id"]
    assert len(await C.capabilities(SHORTCUTS)) + counts["duplicate"] == 3
    async with C.get_engine().connect() as conn:
        rows = {r.key: r for r in await conn.execute(C.select(C.app_capabilities).where(C.app_capabilities.c.app == SHORTCUTS))}
    assert rows["key|ctrl+b"].verdict == "duplicate" and rows["key|ctrl+b"].duplicate_of == bold["id"]
    # Codegen sees the other routes to a capability, with the screens they open.
    from nightskill.generation.pipeline import render_caps

    bold["also"] = (await C.copies(SHORTCUTS))[bold["id"]]
    assert "also reached by: press ctrl+b" in render_caps([bold])
