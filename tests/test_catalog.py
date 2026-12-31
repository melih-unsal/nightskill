"""The capability catalog: every path of the app graph gets a verdict, near copies are dropped."""

from __future__ import annotations

from typing import Any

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
        if schema is C.Checks:  # the second look keeps every title
            return None, C.Checks(capabilities=[C.Check(id=line.split(":")[0], verdict="ok")
                                                for line in text.splitlines() if line.startswith("C")])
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
    assert sum("next to" in a or "Read each one again" in a for a in asked) == 1  # each capability read again once
    # A second update asks about nothing: every path has its verdict, every capability was read again.
    asked.clear()
    assert not any((await C.update_catalog(APP)).values()) and not asked
    await C.mark_tried([caps[0]["id"]])
    assert [c["id"] for c in await C.capabilities(APP, untried=True)] == [caps[1]["id"]]


OTHER = "writer-never-judged"


def test_a_command_on_a_picked_row_keeps_the_click_that_picked_it():
    states = [{"hash": "root", "window": "Club", "name": "Club", "elements": ["e1 menu 'Player'", "e2 table row '9 Ann'", "e3 table row '17 Bob'"]},
              {"hash": "menu", "window": "Club", "name": "Player menu", "elements": ["e4 menu item 'Put on list'"]}]
    ann = {"role": "table row", "name": "9 Ann"}
    edges = [
        {"from_hash": "root", "to_hash": "menu", "action": click("menu", "Player"), "description": "opened"},
        {"from_hash": "menu", "to_hash": "root", "action": click("menu item", "Put on list"), "description": "no visible change"},
        {"from_hash": "menu", "to_hash": "root", "action": {**click("menu item", "Put on list"), "picked": ann}, "description": "9 Ann: listed"},
        {"from_hash": "root", "to_hash": "root", "action": {**click("table row", "17 Bob"), "picked": ann},
         "description": "'Ann' (row 9) and 'Bob' (row 17) changed places"},
    ]
    paths = {p["key"]: [s["name"] for s in p["path"]] for p in C.candidate_paths(states, edges, set())}
    assert paths["menu item|Put on list"] == ["9 Ann", "Player", "Put on list"]
    assert paths["table row|17 Bob"] == ["9 Ann", "17 Bob"]


@pytest.mark.usefixtures("db")
async def test_a_path_the_model_never_judged_is_asked_again_later(monkeypatch):
    await graph_store.upsert_state(OTHER, "r", window="Writer", elements=["e1 push button 'Save'"], run_id="r1",
                                   screenshot=None)
    await graph_store.add_edge(OTHER, "r", "r", click("push button", "Save"), "push button|Save", "saved", {}, "r1")
    answers: list[list[C.PathVerdict]] = [[], [], [C.PathVerdict(id="P1", verdict="capability", title="Save the document",
                                                                 description="Saves it.")]]

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        if schema is C.Checks:
            return None, C.Checks()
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
        if schema is C.Checks:
            return None, C.Checks()
        return None, C.Verdicts(paths=[C.PathVerdict(id="P1", verdict="capability", title="Make the selected text bold",
                                                     description="Bold.")])

    monkeypatch.setattr(C, "invoke", first)
    await C.update_catalog(SHORTCUTS)
    (bold,) = await C.capabilities(SHORTCUTS)
    # The shortcut and the menu item come later, worded so that no similarity search would match them.
    await graph_store.add_edge(SHORTCUTS, "r", "r", {"kind": "key", "keys": "ctrl+b"}, "key|ctrl+b", "bold", {}, "r1")
    await graph_store.add_edge(SHORTCUTS, "r", "r", click("menu item", "Strong"), "menu item|Strong", "bold", {}, "r1")

    async def later(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        if schema is C.Checks:
            return None, C.Checks()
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


def test_a_route_leaves_out_the_detours_of_the_exploration():
    # Calc: the explorer clicked Font Color first, so the shortest recorded route to every later screen began
    # with it. Undo was on the first screen all along; Row's menu needs the Row button; Fill Down needs the menu.
    main = ["e1 push button 'Font Color'", "e2 push button 'Undo'", "e3 push button 'Row'", "e9 page tab 'Sheet1'"]
    states = [{"hash": "root", "window": "Calc", "name": "Calc", "elements": main},
              {"hash": "main", "window": "Calc", "name": "Calc", "elements": [*main, "e4 toggle button 'Clone'"]},
              {"hash": "rowmenu", "window": "", "name": "Row menu", "elements": ["e5 menu item 'Fill Down'"]},
              {"hash": "dlg", "window": "Sort", "name": "Sort", "elements": ["e6 push button 'OK'"]}]
    edges = [
        {"from_hash": "root", "to_hash": "main", "action": click("push button", "Font Color"), "description": "x"},
        {"from_hash": "main", "to_hash": "main", "action": click("push button", "Undo"), "description": "undone"},
        {"from_hash": "main", "to_hash": "rowmenu", "action": click("push button", "Row"), "description": "menu"},
        {"from_hash": "rowmenu", "to_hash": "main", "action": click("menu item", "Fill Down"), "description": "filled"},
        {"from_hash": "main", "to_hash": "main", "action": {"kind": "key", "keys": "ctrl+a"}, "description": "all"},
        {"from_hash": "main", "to_hash": "main", "action": {"kind": "type", "selector": {"role": "page tab", "name": "Sheet1"},
                                                            "text": "5\n"}, "description": "typed"},
    ]
    paths = {p["key"]: [C.step_text(s) for s in p["path"]] for p in C.candidate_paths(states, edges, set())}
    assert paths["push button|Undo"] == ["click push button 'Undo'"]
    assert paths["menu item|Fill Down"] == ["click push button 'Row'", "click menu item 'Fill Down'"]
    assert paths["key|ctrl+a"] == ["press ctrl+a"]  # a shortcut works in the window it was pressed in
    # Typing is never left out: what it typed is what the next step works on.
    typed = [edges[0], edges[5]]
    chain = C.refine([*typed, edges[1]], "root", {s["hash"]: s for s in states})
    assert [e["description"] for e in chain] == ["typed", "undone"]
    # A step that opened another window is kept even when the next control has the same name somewhere else.
    states[0]["elements"] = [*main, "e6 push button 'OK'"]
    sort = {"from_hash": "main", "to_hash": "dlg", "action": click("push button", "Sort"), "description": "opened"}
    ok = {"from_hash": "dlg", "to_hash": "main", "action": click("push button", "OK"), "description": "sorted"}
    assert [e["description"] for e in C.refine([sort, ok], "main", {s["hash"]: s for s in states})] == ["opened", "sorted"]
    # A tab stays before a click on a row, though the row is on the first screen too: there the click does something else.
    squad = [{"hash": h, "window": "Club", "elements": ["e1 page tab 'Players'", "e2 table row '9 Ann'"]} for h in ("a", "b")]
    tab = {"from_hash": "a", "to_hash": "b", "action": click("page tab", "Players"), "description": "tab"}
    row = {"from_hash": "b", "to_hash": "b", "action": click("table row", "9 Ann"), "description": "row"}
    screens = {s["hash"]: s for s in squad}
    assert [e["description"] for e in C.refine([tab, row], "a", screens)] == ["tab", "row"]
    # A dialog opened and closed again with Escape on the way is a detour too.
    esc = {"from_hash": "dlg", "to_hash": "main", "action": {"kind": "key", "keys": "Escape"}, "description": "closed"}
    undo = {"from_hash": "main", "to_hash": "main", "action": click("push button", "Undo"), "description": "undone"}
    assert [e["description"] for e in C.refine([sort, esc, undo], "main", {s["hash"]: s for s in states})] == ["undone"]


@pytest.mark.usefixtures("db")
async def test_a_capability_is_read_again_next_to_its_cleaned_route(monkeypatch):
    from sqlalchemy import select

    from nightskill.db.engine import get_engine
    from nightskill.db.tables import app_capabilities

    app = "catcheck"
    rows = [("push button|Date", "Insert a hyperlink", [{"op": "click", "role": "push button", "name": "Date"}]),
            ("push button|Undo", "Undo the last edit", [{"op": "click", "role": "push button", "name": "Undo"}]),
            ("push button|Row", "Open the row menu", [{"op": "click", "role": "push button", "name": "Row"}]),
            ("push button|Sort", "Sort the selection", [{"op": "click", "role": "push button", "name": "Sort"}])]
    async with get_engine().begin() as conn:
        for key, title, path in rows:
            await conn.execute(app_capabilities.insert().values(app=app, key=key, title=title, description="d",
                                                                params=[], path=path, controls=[], effect="x"))
        ids = {r.key: r.id for r in await conn.execute(select(app_capabilities.c.key, app_capabilities.c.id)
                                                        .where(app_capabilities.c.app == app))}
    prompts: list[str] = []

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        assert schema is C.Checks
        prompts.append(str(messages[-1].content))
        return None, C.Checks(capabilities=[
            C.Check(id=f"C{ids['push button|Date']}", verdict="fix", title="Insert the current date",
                    description="Puts today's date into the selected cell."),
            C.Check(id=f"C{ids['push button|Undo']}", verdict="ok"),
            C.Check(id=f"C{ids['push button|Row']}", verdict="wrong")])  # Sort was skipped

    monkeypatch.setattr(C, "invoke", fake_invoke)
    assert await C.recheck(app, title="Calc") == {"ok": 1, "fix": 1, "wrong": 1}
    assert "route: click push button 'Date'" in prompts[0] and "Insert a hyperlink" in prompts[0]
    async with get_engine().connect() as conn:
        got = {r.key: r for r in await conn.execute(select(app_capabilities).where(app_capabilities.c.app == app))}
    assert got["push button|Date"].title == "Insert the current date" and got["push button|Date"].checked
    assert got["push button|Date"].embedding is not None
    assert got["push button|Undo"].checked and got["push button|Undo"].title == "Undo the last edit"
    assert got["push button|Row"].verdict == "nothing"
    assert not got["push button|Sort"].checked  # not answered: asked again next time
    prompts.clear()
    assert await C.recheck(app, title="Calc") == {"ok": 0, "fix": 0, "wrong": 0}
    assert "Sort the selection" in prompts[0] and "Undo the last edit" not in prompts[0]
    # A route found again in another form is read again.
    await C._refresh(app, [{"key": "push button|Undo", "path": [{"op": "key", "keys": "ctrl+z"}], "controls": [], "effect": "x"}])
    async with get_engine().connect() as conn:
        undo = (await conn.execute(select(app_capabilities).where(app_capabilities.c.key == "push button|Undo"))).first()
    assert not undo.checked


def test_a_command_with_no_visible_change_is_not_wrong():
    def cap(step, effect="click push button 'X' -> no visible change"):
        return {"path": [step], "effect": effect}

    click = {"op": "click", "role": "push button", "name": "Freeze Panes"}
    assert C.acts_unseen(cap(click))
    assert C.acts_unseen(cap({"op": "click", "role": "menu item", "name": "Copy"}))
    assert C.acts_unseen(cap({"op": "key", "keys": "ctrl+c"}))
    # What it showed is there to judge, and leaving a dialog or moving the cursor is no command.
    assert not C.acts_unseen(cap(click, "opened screen 'Freeze'"))
    assert not C.acts_unseen(cap({"op": "click", "role": "push button", "name": "Close"}))
    assert not C.acts_unseen(cap({"op": "key", "keys": "Escape"}))
    assert not C.acts_unseen(cap({"op": "click", "role": "menu", "name": "Edit"}))


@pytest.mark.usefixtures("db")
async def test_a_checker_cannot_drop_a_command_whose_effect_was_not_seen(monkeypatch):
    from sqlalchemy import select

    from nightskill.db.engine import get_engine
    from nightskill.db.tables import app_capabilities

    app = "catunseen"
    rows = [("push button|Freeze Panes", "Freeze panes", "click push button 'Freeze Panes' -> no visible change"),
            ("push button|About", "Show the About box", "click push button 'About' -> opened screen 'About'")]
    async with get_engine().begin() as conn:
        for key, title, effect in rows:
            await conn.execute(app_capabilities.insert().values(
                app=app, key=key, title=title, description="d", params=[], controls=[], effect=effect,
                path=[{"op": "click", "role": "push button", "name": key.split("|")[1]}]))
        ids = {r.key: r.id for r in await conn.execute(select(app_capabilities.c.key, app_capabilities.c.id)
                                                        .where(app_capabilities.c.app == app))}

    async def fake_invoke(ctx, messages, *, schema=None, **kw):  # noqa: ANN001, ARG001
        return None, C.Checks(capabilities=[C.Check(id=f"C{i}", verdict="wrong") for i in ids.values()])

    monkeypatch.setattr(C, "invoke", fake_invoke)
    assert await C.recheck(app, title="Calc") == {"ok": 1, "fix": 0, "wrong": 1}
    async with get_engine().connect() as conn:
        got = {r.key: r for r in await conn.execute(select(app_capabilities).where(app_capabilities.c.app == app))}
    assert got["push button|Freeze Panes"].verdict == "capability" and got["push button|Freeze Panes"].checked
    assert got["push button|About"].verdict == "nothing"


def test_a_part_of_the_graph_the_first_screen_does_not_reach_gets_routes_from_its_own_first_screen():
    """The survey reads GIMP's dialogs with a picture open: those screens hang off the picture's screen, which no
    recorded action reaches from GIMP as it opens. Their paths start there, with every menu on the way."""
    from nightskill.agents.catalog import routes

    def click(role, name):  # noqa: ANN001, ANN202
        return {"kind": "click", "selector": {"role": role, "name": name, "path": "0"}}

    states = [{"hash": "plain", "window": "GIMP", "elements": []}, {"hash": "pic", "window": "- gimp", "elements": []},
              {"hash": "filters", "window": "- gimp", "elements": []}, {"hash": "blur", "window": "- gimp", "elements": []},
              {"hash": "dialog", "window": "Gaussian Blur", "elements": ["e1 spin button 'Size X'"]}]
    edges = [
        {"from_hash": "plain", "to_hash": "plain", "action": click("menu", "Help"), "description": "", "id": 1},
        {"from_hash": "pic", "to_hash": "filters", "action": click("menu", "Filters"), "description": "", "id": 2},
        {"from_hash": "filters", "to_hash": "blur", "action": click("menu", "Blur"), "description": "", "id": 3},
        {"from_hash": "blur", "to_hash": "dialog", "action": click("menu item", "Gaussian Blur..."),
         "description": "opened Gaussian Blur", "id": 4},
    ]
    r = routes(states, edges)
    assert [x["id"] for x in r["dialog"]] == [2, 3, 4] and r["pic"] == []
    paths = {p["key"]: p for p in C.candidate_paths(states, edges, set())}
    gauss = paths["menu item|Gaussian Blur..."]
    assert [s["name"] for s in gauss["path"]] == ["Filters", "Blur", "Gaussian Blur..."] and gauss["length"] == 3
    assert gauss["controls"] == ["spin button 'Size X'"]


def _seen(*rows: tuple[str, str]) -> list[dict[str, Any]]:
    return [{"hash": h, "window": w, "elements": ["e1 push button 'OK'", "e2 push button 'Right'", "e3 push button 'Left'"]} for h, w in rows]


def _did(a: str, b: str, name: str) -> dict[str, Any]:
    return {"from_hash": a, "to_hash": b, "description": f"click {name} -> changed", "effect": None,
            "action": {"kind": "click", "selector": {"role": "push button", "name": name}}}


def test_closing_a_window_that_pops_up_by_itself_is_no_part_of_a_route():
    states = _seen(("a", "doc"), ("n", "News"), ("n2", "News"), ("b", "doc"), ("c", "doc"))
    edges = [_did("a", "n", "Right"), _did("n", "b", "OK"), _did("b", "c", "Left"), _did("b", "n2", "Left"), _did("c", "a", "Right")]
    by_hash = {s["hash"]: s for s in states}
    assert C.pops_up_alone(edges, by_hash) == {"News"}
    paths = C.candidate_paths(states, edges, set())
    assert paths and not any(st.get("name") == "OK" for p in paths for st in p["path"])


def test_a_dialog_that_a_button_opens_every_time_is_part_of_the_route():
    states = _seen(("a", "doc"), ("n", "Count"), ("b", "doc"))
    edges = [_did("a", "n", "Right"), _did("b", "n", "Left"), _did("n", "b", "OK")]
    assert C.pops_up_alone(edges, {s["hash"]: s for s in states}) == set()


def test_a_field_that_was_filled_in_is_the_path_and_not_the_click_into_it():
    states = [{"hash": "root", "window": "W", "name": "Main", "elements": ["e1 text 'Page Number' value='1'"]}]
    field = {"role": "text", "name": "Page Number", "path": "0"}
    edges = [{"from_hash": "root", "to_hash": "root", "action": {"kind": "click", "selector": field},
              "description": "click text 'Page Number' -> the picture changed around 629,769, which no control or text tells"},
             {"from_hash": "root", "to_hash": "root", "action": {"kind": "type", "text": "2", "selector": field},
              "description": "type '2' into text 'Page Number' -> display/text: '1' -> '2'"}]
    for order in (edges, edges[::-1]):
        (p,) = C.candidate_paths(states, order, set())
        assert p["path"][-1]["op"] == "type" and "'1' -> '2'" in p["effect"]


def test_a_named_path_that_changed_the_screen_is_not_called_nothing():
    v = C.PathVerdict(id="P1", verdict="nothing", title="Play the next week")
    assert C.said_nothing(v, "click push button 'Begin a new week' -> 12 rows changed")
    assert not C.said_nothing(v, "click push button 'Begin a new week' -> no visible change (the screenshots are the same)")
    assert not C.said_nothing(C.PathVerdict(id="P1", verdict="nothing"), "opened screen 'About'")
    assert not C.said_nothing(C.PathVerdict(id="P1", verdict="navigation", title="Open the menu"), "opened screen 'Menu'")
