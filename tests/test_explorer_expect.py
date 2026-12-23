"""Every planned action says what it should do; an action that clearly did not do it is marked in the trace, the rest
of its plan is dropped and the model decides again. The real case: in OpenRocket the explorer clicked "Nose Cone" then
"Edit" 20 times, each time sure the next one would open the dialog."""

import pytest

from nightskill.agents import subagent as SA
from nightskill.agents.expect import check, expectation_met, mark, words
from nightskill.agents.subagent import ExplorerDecision, GroupSummary, PlannedAction
from nightskill.drivers.base import Action, ActionResult, Element, Snapshot, UIDriver, resolve_selector
from nightskill.prompts import render

# The matcher ---------------------------------------------------------------------------------------


def test_generic_words_like_dialog_or_opens_say_nothing_about_which_screen():
    assert words("The 'Nose cone' dialog opens with a Shape tab") == {"nose", "cone", "shape"}
    assert words("the display shows 5") == {"5"}


def test_an_expectation_is_met_when_the_new_title_a_new_control_or_a_changed_text_shows_it():
    assert expectation_met("dialog 'Nose cone configuration' opens", ["Nose cone configuration"], True) is True
    assert expectation_met("a Shape tab appears", ["page tab 'Shape'", "push button 'Close'"], True) is True
    assert expectation_met("the display shows 5", ["5"], True) is True
    # A word and its longer form are one word: Configure... opens the configuration.
    assert expectation_met("the configuration dialog opens", ["Configure rocket"], True) is True


def test_an_expectation_is_not_met_when_nothing_changed_at_all():
    assert expectation_met("dialog 'Nose cone configuration' opens", [], False) is False
    assert expectation_met("a dialog opens", [], False) is False  # vague, but something should have shown


def test_a_name_in_quotes_that_nothing_new_shows_is_not_met():
    assert expectation_met("dialog 'Nose cone configuration' opens", ["tooltip text"], True) is False


def test_plain_words_that_something_else_answered_cannot_tell():
    # The screen changed, in other words than the expectation's: no verdict, the plan goes on.
    assert expectation_met("the list grows by one", ["Test item 1"], True) is None


def test_states_nothing_happening_and_the_clicked_control_itself_cannot_tell():
    assert expectation_met("'Bold' is checked", ["x"], True) is None  # states are not compared here
    assert expectation_met("nothing changes", [], False) is None
    # The File menu's own name is no evidence: it was on the screen before the click.
    assert expectation_met("the 'File' menu opens", ["menu item 'New'", "menu item 'Open...'"], True, own="File") is None
    assert expectation_met("", [], False) is None


def test_check_reads_the_window_new_controls_changed_texts_and_the_drivers_note():
    before = ["push button 'Edit'"]
    after = ["push button 'Edit'", "page tab 'Shape'"]
    assert check("a 'Shape' tab", window="Rocket", moved=False, effect={}, before=before, after=after) is True
    assert check("'Nose cone' opens", window="Nose cone", moved=True, effect={}, before=before, after=before) is True
    effect = {"changed": {"text0": {"from": "3", "to": "5"}}}
    assert check("the display shows '5'", window="Calc", moved=False, effect=effect, before=before, after=before) is True
    assert check("'Nose cone' opens", window="Rocket", moved=False, effect={}, before=before, after=before) is False
    # A canvas stroke is not in the tree: the driver's note says what changed.
    assert check("a stroke on the canvas", window="Paint", moved=False, effect={}, before=before, after=before,
                 note="the canvas changed: 2.1% of it") is True


def test_the_mark_is_short_and_on_one_line():
    assert mark("dialog\n'Nose cone'   opens") == " -> NOT AS EXPECTED (expected: dialog 'Nose cone' opens)"


def test_the_explorer_prompt_asks_for_expectations_and_says_what_an_unmet_one_means():
    text = render("explorer", l0="", tools="- click", account=False, lessons="")
    assert "`expect`" in text and "NOT AS EXPECTED" in text and "another way" in text


# In the explorer loop ------------------------------------------------------------------------------


def button(name: str, path: str) -> Element:
    return Element(id=name.lower().replace(" ", "_"), role="push button", name=name, actions=["click"], path=path,
                   bbox=(10, 10, 30, 20))


class RocketDesigner(UIDriver):
    """A design window whose 'Edit' button does nothing (as a Java app's did under AT-SPI)."""

    name = "fake"

    def __init__(self) -> None:
        self.clicks: list[str] = []

    async def launch(self, app):  # noqa: ANN001, ARG002
        return None

    async def snapshot(self) -> Snapshot:
        els = [button("Nose Cone", "0.1"), button("Edit", "0.2"), button("Body Tube", "0.3")]
        return Snapshot(app="rocket", driver="fake", window_title="Rocket design", windows=["Rocket design"],
                        elements=els, texts=["Rocket design"])

    async def act(self, action: Action) -> ActionResult:
        if action.kind == "key":
            return ActionResult(ok=True)
        e = resolve_selector((await self.snapshot()).elements, action.selector or {})
        if e is None:
            return ActionResult(ok=False, error="element not found")
        self.clicks.append(e.name)
        return ActionResult(ok=True, target=e)

    async def screenshot(self) -> bytes:
        return b"\x89PNG fake"

    async def reset(self, hard: bool = False) -> None:  # noqa: ARG002
        return None


class Gate:
    async def checkpoint(self) -> float:
        return 1.0


class Memory:
    async def load(self, query: str, **kw) -> list:  # noqa: ARG002
        return []

    def render(self) -> str:
        return "(none)"


async def explore(monkeypatch, fake_llm, plan: list[PlannedAction], steps: int = 4) -> tuple[RocketDesigner, list, dict]:  # noqa: ANN001
    """Runs observe, decide and act like the graph does; returns the driver and, per model call, the clicks done
    before it and the prompt it got."""
    from nightskill.config import get_settings

    async def no(run_id):  # noqa: ANN001, ARG001
        return False

    monkeypatch.setattr(SA.control, "wrapping_up", no)
    monkeypatch.setattr(type(get_settings()), "action_delay_s", 0.0, raising=False)
    driver = RocketDesigner()
    calls: list[tuple[list[str], str]] = []

    def explorer(messages, schema):  # noqa: ANN001
        if schema is GroupSummary:
            return GroupSummary(summary="s")
        calls.append((list(driver.clicks), str(messages[-1].content)))
        if len(calls) == 1:
            return ExplorerDecision(state_name="design", state_summary="the rocket design", plan=plan)
        return ExplorerDecision(state_name="design", state_summary="the rocket design",
                                plan=[PlannedAction(tool="key", keys="Return", reason="open the selected part")])

    fake_llm.answers["explorer"] = explorer
    rt = SA.Runtime(driver=driver, gate=Gate(), memory=Memory())
    cfg = {"configurable": {"runtime": rt}}
    import uuid

    run = uuid.uuid4().hex[:12]
    group = {"id": f"g-{run}", "key": "A", "title": "Parts", "objective": "Edit the nose cone", "tools": ["click", "key"],
             "budget": {"max_steps": 20}}
    app = {"name": f"rocket-{run}", "title": "Rocket", "kind": "desktop", "launch": "true"}
    state: dict = SA.initial_state(run_id=run, app_spec=app, group=group, agent_id="a1")
    for _ in range(steps):
        state.update(await SA.observe(state, cfg))
        state.update(await SA.decide(state, cfg))
        if state.get("done") or not state.get("pending"):
            break
        state.update(await SA.act(state, cfg))
    state.update(await SA.observe(state, cfg))
    return driver, calls, state


@pytest.mark.db
async def test_a_click_that_does_not_open_what_it_should_drops_the_plan_and_asks_the_model_again(db, fake_llm, monkeypatch):
    plan = [PlannedAction(tool="click", element_id="nose_cone", reason="select it", expect="'Nose Cone' is selected"),
            PlannedAction(tool="click", element_id="edit", reason="edit it", expect="dialog 'Nose cone configuration' opens"),
            PlannedAction(tool="click", element_id="body_tube", reason="then the body tube", expect="'Body tube' selected")]
    driver, calls, state = await explore(monkeypatch, fake_llm, plan)
    assert len(calls) == 2
    # Asked again right after Edit did nothing, before the rest of the plan (Body Tube) was clicked.
    assert calls[1][0] == ["Nose Cone", "Edit"]
    assert "click push button 'Edit' -> no visible change (the screenshots before and after are the same) -> NOT AS EXPECTED (expected: dialog 'Nose cone configuration' " \
           "opens)" in calls[1][1]
    assert "NOT AS EXPECTED" not in calls[1][1].split("click push button 'Edit'")[0]  # a state cannot be checked here
    assert not state.get("rethink")


@pytest.mark.db
async def test_without_expectations_the_plan_runs_as_before(db, fake_llm, monkeypatch):
    plan = [PlannedAction(tool="click", element_id="nose_cone", reason="select it"),
            PlannedAction(tool="click", element_id="edit", reason="edit it"),
            PlannedAction(tool="click", element_id="body_tube", reason="then the body tube")]
    driver, calls, state = await explore(monkeypatch, fake_llm, plan)
    assert len(calls) == 1 and driver.clicks[:3] == ["Nose Cone", "Edit", "Body Tube"]
    assert not any("NOT AS EXPECTED" in line for line in state["trace"])


@pytest.mark.db
@pytest.mark.parametrize("focused", [True, False])
async def test_a_task_does_not_type_the_same_search_forever(db, monkeypatch, focused):
    import io
    import uuid

    from PIL import Image

    from nightskill.config import get_settings

    class Search(RocketDesigner):
        async def snapshot(self) -> Snapshot:
            box = Element(id="q", role="textbox", name="Search", actions=["type"], path="0.1", bbox=(1, 1, 9, 9))
            return Snapshot(app="rocket", driver="fake", window_title="Parts", elements=[box], texts=["0 parts"])

        async def act(self, action: Action) -> ActionResult:
            self.clicks.append(action.text)
            return ActionResult(ok=True)

        async def screenshot(self) -> bytes:
            out = io.BytesIO()
            Image.new("RGB", (40, 30), "white").save(out, "PNG")
            return out.getvalue()

    monkeypatch.setattr(type(get_settings()), "action_delay_s", 0.0, raising=False)
    driver, run = Search(), uuid.uuid4().hex[:12]
    rt = SA.Runtime(driver=driver, gate=Gate(), memory=Memory())
    cfg = {"configurable": {"runtime": rt}}
    group = {"id": f"g-{run}", "key": "A", "title": "Search", "objective": "Search a part", "tools": ["type"],
             "budget": {"max_steps": 20, "focused": focused}}
    state: dict = SA.initial_state(run_id=run, app_spec={"name": f"r-{run}", "title": "R", "kind": "web", "url": "http://t/"},
                                   group=group, agent_id="a1")
    for text in ("Test",) * 3 + ("Tube",) + ("Test",) * 2:
        rt.snapshot = await driver.snapshot()
        state.update(cur_hash="h", pending={"tool": "type", "element_id": "q", "text": text})
        state.update(await SA.act(state, cfg))
        if state.get("done"):
            break
    assert driver.clicks == ["Test"] * 3 + ["Tube"] + ([] if focused else ["Test"] * 2)
    assert bool(state.get("done")) is focused and not str(state.get("finish_reason") or "").startswith("objective reached")
