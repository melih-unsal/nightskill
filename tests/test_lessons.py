"""Lessons carry over between apps of one toolkit: in a Java app a tree row's text is in its tooltip, whatever the app.
The OpenRocket runs found such things the hard way; the next Java app starts knowing them."""

import types
import uuid

import pytest

from nightskill.memory import lessons as L


@pytest.fixture
def store(tmp_path, monkeypatch):  # noqa: ANN001, ANN201
    path = tmp_path / "memory" / "lessons.json"
    monkeypatch.setattr(L, "_path", lambda: path)
    return path


def test_the_toolkit_name_of_the_accessibility_api_becomes_one_key_per_toolkit():
    assert L.toolkit_key("J2SE-access-bridge") == "java"
    assert L.toolkit_key("GTK") == "gtk" and L.toolkit_key("GAIL") == "gtk" and L.toolkit_key("Qt") == "qt"
    assert L.toolkit_key("Some Kit 2") == "some-kit-2"
    # Without a toolkit name, the kind of app.
    assert L.toolkit_key("", "web") == "web" and L.toolkit_key("", "desktop") == "desktop" and L.toolkit_key() == "desktop"


def test_the_shipped_seed_has_the_java_lessons_and_one_for_every_app():
    java = [s["text"] for s in L.seed() if s["toolkit"] == "java"]
    assert any("tooltip" in t for t in java) and any("label control just before" in t for t in java)
    assert any("keyboard" in t for t in java)
    every = [s for s in L.seed() if s["toolkit"] == L.ANY]
    assert every and all(s["for"] == "explore" for s in every)
    assert all(t.isascii() for t in [s["text"] for s in L.seed()])


def test_a_prompt_gets_its_toolkits_lessons_then_the_ones_for_every_app(store):  # noqa: ARG001
    java = L.lessons_for("java", "explore")
    assert "tooltip" in java[0] and any("does nothing twice" in t for t in java)
    gtk = L.lessons_for("gtk", "explore")
    assert not any("tooltip" in t for t in gtk) and any("does nothing twice" in t for t in gtk)
    # The click lesson is for the explorer: codegen does not click by trial.
    assert not any("does nothing twice" in t for t in L.lessons_for("java", "build"))
    assert L.render("gtk", "build") == ""
    assert L.render("java", "build").startswith("- Tree rows have no name")


def test_learned_lessons_are_kept_deduplicated_confirmed_and_capped(store):
    assert L.add("java", "Menus open on release, not on press.", "explore", run_id="r1")
    assert L.add("java", "menus open on RELEASE,  not on press", "explore", run_id="r1")  # the same, written otherwise
    assert L.add("java", "Menus open on release, not on press.", "explore", run_id="r2")
    items = L.learned()
    assert len(items) == 1 and items[0]["seen"] == 2  # once per run
    assert "Menus open on release" in L.render("java", "explore")
    assert "Menus open on release" not in L.render("gtk", "explore")
    # A lesson the seed already has is not stored again.
    assert L.add("java", "Tree rows have no name of their own: their text is in the tooltip.")
    assert len(L.learned()) == 1
    for i in range(L.MAX_PER_TOOLKIT + 5):
        L.add("qt", f"Lesson number {i} for this toolkit.")
    assert sum(1 for i in L.learned() if i["toolkit"] == "qt") == L.MAX_PER_TOOLKIT
    assert len(L.lessons_for("qt", "explore")) == L.RENDER_MAX
    assert store.exists()


def test_nothing_that_points_at_one_app_or_person_is_ever_stored(store):
    for text in ["See https://example.com/help for the menus.", "Write to ada@example.com first.",
                 "Open /home/ada/rockets/design.ork first.", "The key is sk-ant-0123456789abcdefghijklmnop.",
                 "Caf\u00e9 menus are odd.", "x" * 300, ""]:
        assert not L.add("java", text)
    assert L.learned() == [] and not store.exists()


def test_a_broken_lessons_file_counts_as_none(store):
    store.parent.mkdir(parents=True)
    store.write_text("{not json")
    assert L.learned() == [] and L.lessons_for("java", "explore")  # the seed still shows


def test_a_runs_report_shows_known_patterns():
    circling = {"finish_reason": "stopped: the last 10 actions were only click 'Edit', again and again, without getting further"}
    assert L.patterns([circling], {}) == [L.GOING_ROUND]
    assert L.patterns([{"finish_reason": "objective reached", "not_as_expected": 2}], {}) == []
    assert L.patterns([{"not_as_expected": 2}, {"not_as_expected": 1}], {}) == [L.NOT_AS_EXPECTED]
    tests = {"test_open_1": {"passed": False, "message": "inconclusive: the tool read 'x', the same as before it acted"},
             "test_open_2": {"passed": True, "message": ""}}
    assert L.patterns([], tests) == [L.INCONCLUSIVE]
    assert L.patterns([{}], {"test_a_1": {"passed": True, "message": ""}}) == []


@pytest.mark.db
async def test_a_learn_run_records_its_patterns_for_the_toolkit_its_explorers_saw(db, store):  # noqa: ARG001
    from sqlalchemy import insert

    from nightskill.db.engine import get_engine
    from nightskill.db.tables import runs, task_groups

    run_id, app = uuid.uuid4().hex[:12], f"rocket-{uuid.uuid4().hex[:6]}"
    result = {"finish_reason": "stopped: the last 10 actions were only click 'Nose Cone' and click 'Edit', again and "
                               "again, without getting further", "toolkit": "java", "not_as_expected": 4}
    async with get_engine().begin() as conn:
        await conn.execute(insert(runs).values(id=run_id, app=app, status="done", budget_usd=1.0))
        await conn.execute(insert(task_groups).values(id=f"{run_id}-A", run_id=run_id, key="A", title="Parts",
                                                      objective="Edit the parts", result=result))
    tests = {"test_open_design_1": {"passed": False, "message": "inconclusive: read the same before and after"}}
    got = await L.learn_from_run(run_id, {"name": app, "kind": "desktop"}, tests)
    assert got == [L.GOING_ROUND[1], L.NOT_AS_EXPECTED[1], L.INCONCLUSIVE[1]]
    assert L.GOING_ROUND[1] in L.lessons_for("java", "explore")
    assert L.INCONCLUSIVE[1] in L.lessons_for("java", "build")
    assert L.GOING_ROUND[1] not in L.lessons_for("gtk", "explore")  # another toolkit learns nothing from it
    # Codegen of a later run of the app finds the toolkit its explorers saw; an app never explored, its kind.
    assert await L.app_toolkit({"name": app, "kind": "desktop"}) == "java"
    assert await L.app_toolkit({"name": "never-explored", "kind": "web"}) == "web"
    text = (store.read_text()).lower()
    assert "rocket" not in text and "nose" not in text and "edit" not in text  # nothing of the app itself


@pytest.mark.db
async def test_the_explorer_prompt_shows_the_lessons_of_the_apps_toolkit(db, fake_llm, store):  # noqa: ARG001
    from nightskill.agents import subagent as SA
    from nightskill.agents.subagent import ExplorerDecision
    from nightskill.drivers.base import Element, Snapshot

    systems: list[str] = []

    def explorer(messages, schema):  # noqa: ANN001, ARG001
        systems.append(str(messages[0].content))
        return ExplorerDecision(state_name="s", state_summary="s")

    fake_llm.answers["explorer"] = explorer

    class Memory:
        async def load(self, query: str, **kw) -> list:  # noqa: ARG002
            return []

        def render(self) -> str:
            return "(none)"

    snap = Snapshot(app="r", driver="atspi", window_title="Design", toolkit="J2SE-access-bridge",
                    elements=[Element(id="e1", role="push button", name="Edit", actions=["click"], path="0.1")])
    rt = SA.Runtime(driver=None, gate=None, memory=Memory(), snapshot=snap)
    state = {"app": f"r-{uuid.uuid4().hex[:6]}", "run_id": "r", "agent_id": "a", "cur_hash": "h", "max_steps": 9,
             "app_spec": {"name": "r", "kind": "desktop"},
             "group": {"id": "g", "key": "A", "title": "T", "objective": "o", "tools": ["click"], "budget": {}}}
    await SA._llm_decide(state, rt, set())
    assert "# Lessons from other apps built like this one" in systems[0]
    assert "their text is in the tooltip" in systems[0]
    await SA._llm_decide({**state, "toolkit": "web"}, rt, set())
    assert "tooltip" not in systems[1] and "does nothing twice" in systems[1]


def test_the_codegen_context_shows_lessons_only_when_there_are_some():
    from nightskill.prompts import render

    base = dict(app="a", title="A", tool_hint="", knowledge="", skills="", screens="", edges="", results="",
                app_prefix="a", outward=[], account=False, support=[], samples="", start="")
    assert "Lessons from other apps" not in render("codegen_context", **base, lessons="")
    text = render("codegen_context", **base, lessons=L.render("java", "build"))
    assert "## Lessons from other apps built like this one\n- Tree rows have no name" in text


def test_the_atspi_driver_reports_the_toolkit_of_the_app(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "pyatspi", types.SimpleNamespace(DESKTOP_COORDS=0, STATE_SHOWING="showing"))
    from nightskill.drivers import atspi

    app = types.SimpleNamespace(get_toolkit_name=lambda: "J2SE-access-bridge")
    frame = types.SimpleNamespace(getApplication=lambda: app)
    assert atspi.toolkit_name(frame) == "J2SE-access-bridge"
    assert atspi.toolkit_name(types.SimpleNamespace()) == ""  # gone from the bus
    assert atspi._is_java(frame, "J2SE-access-bridge") and not atspi._is_java(frame, "GTK")


async def test_the_reason_a_circling_explorer_stops_with_is_the_pattern_a_run_learns_from(monkeypatch):
    from nightskill.agents import subagent as SA

    async def no(run_id):  # noqa: ANN001, ARG001
        return False

    monkeypatch.setattr(SA.control, "wrapping_up", no)
    trace = ["click push button 'Nose Cone' -> x", "click push button 'Edit' -> no visible change"] * 5
    state = {"run_id": "r", "cur_hash": "h", "group": {"id": "g", "budget": {}}, "max_steps": 99, "trace": trace}
    out = await SA._choose(state, None, None, {"todo": [], "todo_tries": {}})
    assert out["done"] and L.patterns([{"finish_reason": out["finish_reason"]}], {}) == [L.GOING_ROUND]
