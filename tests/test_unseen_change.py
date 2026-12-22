"""An action after which no text or field changed: the tree's tabs, check boxes and tables are compared, then the
pixels, and only a picture that changed without the tree knowing costs a vision call."""

import types
from io import BytesIO

import pytest
from PIL import Image, ImageDraw

from nightskill.agents import subagent as sa
from nightskill.drivers import vision
from nightskill.drivers.base import Element, Snapshot


def _png(size=0) -> bytes:
    img = Image.new("RGB", (400, 300), "white")
    if size:
        ImageDraw.Draw(img).rectangle([100, 100, 100 + size, 100 + size], fill="black")
    out = BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def _snap(*elements, tables=()):
    return Snapshot(app="r", driver="t", window_title="Rocket", windows=["Rocket"], tables=list(tables), elements=[
        Element(id=f"e{i}", role=r, name=n, states=s, window="Rocket", actions=["click"]) for i, (r, n, s) in enumerate(elements)])


@pytest.fixture
def look(tmp_path, monkeypatch):
    asked = []

    async def what_changed(before, after, box, action, ctx):
        asked.append((box, action))
        return "the rocket is drawn shorter"
    monkeypatch.setattr(vision, "what_changed", what_changed)
    monkeypatch.setattr(sa, "_tools", lambda state: ["look_at_screen"])
    monkeypatch.setattr(sa, "_ctx", lambda state: None)
    monkeypatch.setattr(sa, "get_settings", lambda: types.SimpleNamespace(data_dir=tmp_path))
    state = {"prev_shot": "a.png"}

    async def run(prior, snap, before, after):
        (tmp_path / "a.png").write_bytes(before)
        return await sa._unseen_change(state, prior, snap, after, "click tab 'Stability'")
    return run, asked, state


async def test_what_the_tree_tells_costs_nothing(look):
    run, asked, _ = look
    table = {"columns": ["Part", "CG"], "rows": [["Total", "26"]]}
    prior = _snap(("page tab", "Stability", []), ("check box", "Show CG", []), tables=[table])
    snap = _snap(("page tab", "Stability", ["selected"]), ("check box", "Show CG", ["checked"]),
                 tables=[{**table, "rows": [["Total", "24"]]}])
    told = await run(prior, snap, _png(), _png(50))
    assert "Total: CG 26 -> 24" in told and "Show CG: off -> on" in told and asked == []
    only_tab = await run(_snap(("page tab", "Stability", [])), _snap(("page tab", "Stability", ["selected"])), _png(), _png(50))
    assert only_tab == "page tab 'Stability' is selected now" and asked == []


async def test_only_a_picture_that_changed_is_looked_at_and_only_a_few_times(look):
    run, asked, state = look
    same = _snap(("push button", "Edit", []))
    assert await run(same, same, _png(), _png()) == "no visible change (the screenshots before and after are the same)"
    assert await run(same, same, _png(), _png(6)) == "no visible change (the screenshots before and after are the same)"  # a cursor
    assert asked == []
    assert await run(same, same, _png(), _png(50)) == "seen on the screenshot: the rocket is drawn shorter"
    assert asked == [((100, 100, 151, 151), "click tab 'Stability'")]
    state["change_looks"] = sa.CHANGE_LOOKS
    assert "the picture changed around 100,100" in await run(same, same, _png(), _png(50)) and len(asked) == 1
