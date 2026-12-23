"""The CAPTCHA solver: the model half on a fake page, and both halves on a real browser with a fake model."""

from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import AIMessage

from nightskill.agents import captcha as C
from nightskill.config import get_settings
from nightskill.models.llm import CallContext


def _png(w: int = 120, h: int = 40) -> bytes:
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (w, h), "white").save(buf, format="PNG")
    return buf.getvalue()


def _answer(parsed: Any, cost: float = 0.001) -> tuple[AIMessage, Any]:
    msg = AIMessage(content="")
    msg.response_metadata["nightskill"] = {"cost_usd": cost}
    return msg, parsed


def _settings(monkeypatch: pytest.MonkeyPatch, **kw: Any) -> None:
    s = get_settings().model_copy(update=kw)
    monkeypatch.setattr(C, "get_settings", lambda: s)


def _ctx() -> CallContext:
    return CallContext(role="captcha", persist=False)


class FakePage:
    """A page whose CAPTCHAs change after each operation, as `script` says."""

    def __init__(self, finds: list[list[dict[str, Any]]]) -> None:
        self.finds, self.i, self.ops = finds, 0, []

    async def page_op(self, op: str, **kw: Any) -> dict[str, Any]:
        self.ops.append((op, kw))
        if op == "captcha_find":
            found = self.finds[min(self.i, len(self.finds) - 1)]
            self.i += 1
            return {"ok": True, "captchas": [dict(c) for c in found]}
        if op == "captcha_image":
            return {"ok": True, "png_b64": base64.b64encode(_png()).decode()}
        if op == "captcha_answer":
            return {"ok": True, "submitted": bool(kw.get("submit"))}
        return {"ok": True}


TEXT = {"id": "c1", "kind": "text", "box": [10, 10, 200, 60], "input_box": [10, 80, 200, 30], "field": "#code",
        "label": "Type the code", "submit": True, "submit_ok": True}


# Text CAPTCHAs ------------------------------------------------------------------------------------


async def test_a_wrong_reading_is_read_again_until_the_captcha_goes(monkeypatch) -> None:
    readings = iter(["W4RNG", "R1GHT"])

    async def fake_invoke(ctx, messages, schema=None, **kw):  # noqa: ANN001, ANN003
        assert ctx.role == "captcha" and ctx.vision and schema is C.TextReading
        return _answer(C.TextReading(text=next(readings), confidence=0.8))

    monkeypatch.setattr(C, "invoke", fake_invoke)
    moved = {**TEXT, "box": [10, 40, 200, 60], "input_box": [10, 110, 200, 30]}  # an error line pushed it down
    page = FakePage([[TEXT], [moved], []])
    res = await C.Solver(page, _ctx()).solve_page("https://example.org/")
    assert res["solved"] == 1 and res["calls"] == 2
    r = res["results"][0]
    assert r["status"] == "solved" and r["tries"] == ["W4RNG", "R1GHT"]
    answers = [kw for op, kw in page.ops if op == "captcha_answer"]
    assert [a["text"] for a in answers] == ["W4RNG", "R1GHT"] and all(a["submit"] for a in answers)


async def test_a_captcha_inside_a_larger_form_is_filled_but_not_submitted(monkeypatch) -> None:
    async def fake_invoke(ctx, messages, schema=None, **kw):  # noqa: ANN001, ANN003
        return _answer(C.TextReading(text="AB12C", confidence=0.9))

    monkeypatch.setattr(C, "invoke", fake_invoke)
    page = FakePage([[{**TEXT, "submit_ok": False}]])
    res = await C.Solver(page, _ctx()).solve_page()
    assert res["results"][0]["status"] == "answered"
    assert [kw["submit"] for op, kw in page.ops if op == "captcha_answer"] == [False]


async def test_attempts_and_spend_are_limited(monkeypatch) -> None:
    calls = []

    async def fake_invoke(ctx, messages, schema=None, **kw):  # noqa: ANN001, ANN003
        calls.append(1)
        return _answer(C.TextReading(text="NOPE", confidence=0.2), cost=0.02)

    monkeypatch.setattr(C, "invoke", fake_invoke)
    res = await C.Solver(FakePage([[TEXT]]), _ctx(), max_attempts=3, max_usd=1.0).solve_page()
    assert res["results"][0]["status"] == "failed" and len(calls) == 3
    calls.clear()
    res = await C.Solver(FakePage([[TEXT]]), _ctx(), max_attempts=5, max_usd=0.025).solve_page()
    assert res["results"][0]["status"] == "budget" and len(calls) == 1  # $0.02 spent: one more call (about $0.01) would pass $0.025


async def test_denied_hosts_and_the_off_switch(monkeypatch) -> None:
    async def never(*a, **k):  # noqa: ANN002, ANN003
        raise AssertionError("no model call")

    monkeypatch.setattr(C, "invoke", never)
    _settings(monkeypatch, captcha_deny="mybank.example, .gov")
    for url in ("https://online.mybank.example/login", "https://mybank.example/", "https://tax.service.gov/"):
        res = await C.Solver(FakePage([[TEXT]]), _ctx()).solve_page(url)
        assert res["skipped"].startswith("host in") and res["solved"] == 0
    assert not C.denied("https://notmybank.example/")
    _settings(monkeypatch, captcha_solver="off")
    assert not C.enabled()
    assert (await C.Solver(FakePage([[TEXT]]), _ctx()).solve_page())["found"] is False
    assert await C.has_captcha(FakePage([[TEXT]])) is False


async def test_checkbox_mode_only_ticks_boxes(monkeypatch) -> None:
    async def never(*a, **k):  # noqa: ANN002, ANN003
        raise AssertionError("no model call")

    monkeypatch.setattr(C, "invoke", never)
    _settings(monkeypatch, captcha_solver="checkbox")
    box = {"id": "c2", "kind": "turnstile", "box": [100, 200, 24, 24], "checked": False}
    page = FakePage([[TEXT, box], [{**box, "checked": True}]])
    res = await C.Solver(page, _ctx()).solve_page()
    by_kind = {r["kind"]: r["status"] for r in res["results"]}
    assert by_kind == {"turnstile": "solved", "text": "skipped"}
    assert ("click_point", {"x": 112, "y": 212, "human": True}) in page.ops  # a CAPTCHA gets the hand


# Image puzzles ------------------------------------------------------------------------------------


def _grid(n: int = 9, prompt: str = "Select all images with buses") -> dict[str, Any]:
    cols = 3 if n == 9 else 4
    size = 300 // cols
    tiles = [[50 + (i % cols) * size, 150 + (i // cols) * size, size - 4, size - 4] for i in range(n)]
    return {"id": "c3", "kind": "recaptcha_grid", "box": [40, 60, 320, 480], "prompt": prompt, "errors": [],
            "tiles": tiles, "verify": [280, 500, 80, 30]}


async def test_a_grid_puzzle_clicks_the_tiles_the_model_names_then_verifies(monkeypatch) -> None:
    prompts = []

    async def fake_invoke(ctx, messages, schema=None, **kw):  # noqa: ANN001, ANN003
        assert schema is C.GridPick
        prompts.append(messages[-1].content[-1]["text"])
        return _answer(C.GridPick(target="buses", tiles=[1, 5, 9, 12]))  # 12 does not exist: dropped

    monkeypatch.setattr(C, "invoke", fake_invoke)
    anchor = {"id": "c1", "kind": "recaptcha_checkbox", "box": [20, 20, 28, 28], "checked": True}
    page = FakePage([[_grid()], [anchor]])
    res = await C.Solver(page, _ctx()).solve_page()
    assert res["results"][0]["status"] == "solved"
    clicks = [(kw["x"], kw["y"]) for op, kw in page.ops if op == "click_point"]
    g = _grid()
    centers = [(int(t[0] + t[2] / 2), int(t[1] + t[3] / 2)) for t in (g["tiles"][0], g["tiles"][4], g["tiles"][8])]
    assert clicks == [*centers, (320, 515)]  # three tiles, then Verify
    assert "buses" in prompts[0] and "9 tiles" in prompts[0] and "3 per row" in prompts[0]


async def test_a_dynamic_grid_is_looked_at_again_until_no_tile_matches(monkeypatch) -> None:
    picks = iter([[2, 4], [4], []])

    async def fake_invoke(ctx, messages, schema=None, **kw):  # noqa: ANN001, ANN003
        return _answer(C.GridPick(target="cars", tiles=next(picks)))

    monkeypatch.setattr(C, "invoke", fake_invoke)
    g = _grid(prompt="Select all images with cars Click verify once there are none left")
    page = FakePage([[g], [g], [g], []])
    res = await C.Solver(page, _ctx()).solve_page()
    assert res["results"][0]["status"] == "solved" and res["calls"] == 3
    clicks = [(kw["x"], kw["y"]) for op, kw in page.ops if op == "click_point"]
    assert len(clicks) == 4  # tiles 2 and 4, tile 4 again (a new picture), then Verify


async def test_a_box_that_opens_a_puzzle_solves_the_puzzle(monkeypatch) -> None:
    async def fake_invoke(ctx, messages, schema=None, **kw):  # noqa: ANN001, ANN003
        return _answer(C.GridPick(target="hydrants", tiles=[3]))

    monkeypatch.setattr(C, "invoke", fake_invoke)
    box = {"id": "c1", "kind": "recaptcha_checkbox", "box": [20, 20, 28, 28], "checked": False}
    page = FakePage([[box], [box, _grid()], [{**box, "checked": True}]])
    res = await C.Solver(page, _ctx()).solve_page()
    r = res["results"][0]
    assert r["status"] == "solved" and r["kind"] == "recaptcha_grid" and r["via"] == "recaptcha_checkbox"


async def test_another_puzzle_is_answered_with_points_in_page_pixels(monkeypatch) -> None:
    async def fake_invoke(ctx, messages, schema=None, **kw):  # noqa: ANN001, ANN003
        assert schema is C.PointsAnswer
        return _answer(C.PointsAnswer(instruction="click the dogs", points=[C.Point(x=10, y=20)], submit=C.Point(x=100, y=30)))

    monkeypatch.setattr(C, "invoke", fake_invoke)
    challenge = {"id": "c4", "kind": "image_challenge", "box": [300, 100, 120, 40], "vendor": "hcaptcha"}
    page = FakePage([[challenge], []])
    res = await C.Solver(page, _ctx()).solve_page()
    assert res["results"][0]["status"] == "solved"
    clicks = [(kw["x"], kw["y"]) for op, kw in page.ops if op == "click_point"]
    assert clicks == [(310, 120), (400, 130)]  # the 120x40 picture is the 120x40 frame at (300, 100)


def test_tiles_are_numbered_on_the_picture() -> None:
    from PIL import Image

    g = _grid(16)
    b64 = C.numbered_grid(_png(320, 480), g["box"], g["tiles"])
    img = Image.open(io.BytesIO(base64.b64decode(b64)))
    assert img.size == (320, 480)
    assert img.getpixel((g["tiles"][0][0] - 40 + 4, g["tiles"][0][1] - 60 + 4)) == (0, 0, 0)  # the label's box
    assert C.grid_cols(g["tiles"]) == 4 and C.grid_cols(_grid(9)["tiles"]) == 3


async def test_a_solver_error_never_stops_a_run(monkeypatch) -> None:
    async def broken(*a, **k):  # noqa: ANN002, ANN003
        raise RuntimeError("model down")

    monkeypatch.setattr(C, "invoke", broken)
    res = await C.solve_page(FakePage([[TEXT]]), _ctx())
    assert res["solved"] == 0 and "model down" in res["error"]


# A real browser on the CAPTCHA lab ----------------------------------------------------------------


pw = pytest.importorskip("playwright.async_api")


@pytest.fixture
async def lab_browser():
    from nightskill.demo.captcha_lab import serve
    from nightskill.drivers.browser import BrowserDriver

    srv, lab = serve(0, seed=7)
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    drv = BrowserDriver(headless=True)
    try:
        await drv.launch({"name": "lab", "kind": "web", "url": base + "/"})
    except Exception as exc:  # noqa: BLE001
        srv.shutdown()
        pytest.skip(f"no browser: {exc}")
    yield drv, lab, base
    await drv.close()
    srv.shutdown()


async def _code_on_screen(drv: Any, lab: Any) -> str:
    """The code of the picture the page shows (a browser can load a page twice: the lab then holds two codes)."""
    return lab.codes[await drv.page.input_value("input[name=cid]")]


async def test_the_browser_finds_the_lab_captcha_and_a_right_reading_opens_the_site(lab_browser, monkeypatch) -> None:
    drv, lab, base = lab_browser
    found = (await drv.page_op("captcha_find"))["captchas"]
    assert [c["kind"] for c in found] == ["text"]
    c = found[0]
    assert c["submit_ok"] and c["box"][2] == 260 and c["field"] == "#captcha-answer"
    png = base64.b64decode((await drv.page_op("captcha_image", id=c["id"]))["png_b64"])
    assert png[:4] == b"\x89PNG"

    readings = iter(["ZZZZZ", None])  # first wrong, then what the picture says

    async def fake_invoke(ctx, messages, schema=None, **kw):  # noqa: ANN001, ANN003
        text = next(readings) or await _code_on_screen(drv, lab)
        return _answer(C.TextReading(text=text.lower(), confidence=0.9))

    monkeypatch.setattr(C, "invoke", fake_invoke)
    res = await C.Solver(drv, _ctx()).solve_page(base + "/")
    assert res["results"][0]["status"] == "solved" and len(res["results"][0]["tries"]) == 2
    assert drv.page.url.endswith("/members") and "Verified" in await drv.page.inner_text("h1")
    assert [e["ok"] for e in lab.log] == [False, True]


async def test_the_lab_signup_form_gets_the_code_but_is_left_to_the_agent(lab_browser, monkeypatch) -> None:
    drv, lab, base = lab_browser
    await drv.page.goto(base + "/signup")
    found = (await drv.page_op("captcha_find"))["captchas"]
    assert len(found) == 1 and not found[0]["submit_ok"]  # name and email are still empty

    code = await _code_on_screen(drv, lab)

    async def fake_invoke(ctx, messages, schema=None, **kw):  # noqa: ANN001, ANN003
        return _answer(C.TextReading(text=code, confidence=0.9))

    monkeypatch.setattr(C, "invoke", fake_invoke)
    res = await C.Solver(drv, _ctx()).solve_page()
    assert res["results"][0]["status"] == "answered"
    assert drv.page.url.endswith("/signup") and lab.log == []
    assert await drv.page.input_value("input[name=captcha_code]") == code


async def test_a_page_without_a_captcha_finds_none(lab_browser) -> None:
    drv, _, base = lab_browser
    await drv.page.goto(base + "/members")
    assert (await drv.page_op("captcha_find"))["captchas"] == []
    assert not await C.has_captcha(drv)


def test_explorers_of_web_apps_get_the_tool_unless_the_solver_is_off(monkeypatch) -> None:
    from nightskill.agents import subagent as S
    from nightskill.agents import tools as T

    state = {"group": {"tools": ["click"]}, "app_spec": {"kind": "web"}}
    assert "solve_captcha" in S._tools(state) and T.TOOLS["solve_captcha"].cost == "expensive"
    assert "solve_captcha" not in S._tools({"group": {"tools": ["click"]}, "app_spec": {"kind": "desktop"}})
    _settings(monkeypatch, captcha_solver="off")
    assert "solve_captcha" not in S._tools(state)


async def test_a_puzzle_that_closes_with_its_box_empty_is_not_solved_and_the_box_is_ticked_again(monkeypatch) -> None:
    async def fake_invoke(ctx, messages, schema=None, **kw):  # noqa: ANN001, ANN003
        return _answer(C.GridPick(target="bus", tiles=[1]))

    monkeypatch.setattr(C, "invoke", fake_invoke)
    box = {"id": "c1", "kind": "recaptcha_checkbox", "box": [20, 20, 28, 28], "checked": False}
    # tick -> puzzle -> verify closes it, box still empty (refused) -> tick again -> ticked at once
    page = FakePage([[box], [box, _grid()], [box], [box], [{**box, "checked": True}]])
    res = await C.Solver(page, _ctx()).solve_page()
    assert res["results"][0]["status"] == "solved" and res["results"][0]["kind"] == "recaptcha_checkbox"
    ticks = [kw for op, kw in page.ops if op == "click_point" and (kw["x"], kw["y"]) == (34, 34)]
    assert len(ticks) == 2


# The solver in a saved tool's runtime: a CAPTCHA on the page is answered before the steps, as in learn and teach ----------


def _tool_runtime(monkeypatch: pytest.MonkeyPatch, page: dict[str, Any], web: bool = True) -> Any:
    from nightskill.runtime import ns_runtime as rt

    monkeypatch.setattr(rt, "_web_app", web)
    monkeypatch.setattr(rt, "_captcha_runs", {})
    monkeypatch.setattr(rt, "snapshot", lambda: dict(page))
    return rt


def test_a_tool_on_a_web_page_answers_its_captcha_with_the_solver(monkeypatch) -> None:
    page = {"platform": "web", "url": "https://shop.example/login#top", "human_check": ""}
    rt = _tool_runtime(monkeypatch, page)
    asked = []

    async def has(driver) -> bool:
        return True

    async def solve(driver, ctx, url="", **kw):
        asked.append((ctx.role, url))
        return {"found": True, "solved": 1, "results": []}

    monkeypatch.setattr(C, "has_captcha", has)
    monkeypatch.setattr(C, "solve_page", solve)
    assert rt.solve_captchas() is True
    assert asked == [("captcha", "https://shop.example/login")] and rt._captcha_runs == {"https://shop.example/login": 1}


def test_a_desktop_tool_takes_no_snapshot_and_no_solver(monkeypatch) -> None:
    rt = _tool_runtime(monkeypatch, {"platform": "linux", "url": ""}, web=False)

    def snap() -> dict[str, Any]:
        raise AssertionError("a desktop step took a snapshot for the solver")

    monkeypatch.setattr(rt, "snapshot", snap)
    assert rt.solve_captchas() is False


def test_a_page_the_tool_solver_failed_on_twice_is_left_alone(monkeypatch) -> None:
    rt = _tool_runtime(monkeypatch, {"platform": "web", "url": "https://shop.example/"})
    calls = []

    async def has(driver) -> bool:
        return True

    async def solve(driver, ctx, url="", **kw):
        calls.append(url)
        return {"found": True, "solved": 0, "results": []}

    monkeypatch.setattr(C, "has_captcha", has)
    monkeypatch.setattr(C, "solve_page", solve)
    assert [rt.solve_captchas() for _ in range(3)] == [True, True, False]
    assert len(calls) == rt.CAPTCHA_TRIES


def test_a_tool_that_got_through_gets_through_again_the_next_time(monkeypatch) -> None:
    rt = _tool_runtime(monkeypatch, {"platform": "web", "url": "https://shop.example/"})
    there = {"captcha": True, "right": True}

    async def has(driver) -> bool:
        return there["captcha"]

    async def solve(driver, ctx, url="", **kw):
        there["captcha"] = not there["right"]
        return {"found": True, "solved": 1, "results": []}

    monkeypatch.setattr(C, "has_captcha", has)
    monkeypatch.setattr(C, "solve_page", solve)
    for _ in range(5):  # the same server, day after day
        there["captcha"] = True
        assert rt.solve_captchas() is True
    there.update(captcha=True, right=False)  # still there after the answer: a failure, whatever the solver says
    assert [rt.solve_captchas() for _ in range(3)] == [True, True, False]


def test_the_small_model_reads_captchas() -> None:
    import yaml

    roles = yaml.safe_load((Path(__file__).parents[1] / "config" / "models.yaml").read_text())["roles"]
    assert roles["captcha"]["model"].endswith(".SMALL")


def test_a_check_the_solver_answers_is_gone_when_the_tool_asks_for_a_person(monkeypatch) -> None:
    from nightskill.runtime import ns_runtime as rt

    pages = [{"platform": "web", "url": "https://shop.example/", "human_check": "Prove your humanity"},
             {"platform": "web", "url": "https://shop.example/", "human_check": ""}]
    monkeypatch.setattr(rt, "_web_app", True)
    monkeypatch.setattr(rt, "_captcha_runs", {})
    monkeypatch.setattr(rt, "snapshot", lambda: pages.pop(0) if len(pages) > 1 else pages[0])
    monkeypatch.setattr(rt, "solve_captchas", lambda: True)
    assert rt.human_check() == ""


def test_a_check_the_solver_cannot_answer_is_still_handed_to_the_person(monkeypatch) -> None:
    from nightskill.runtime import ns_runtime as rt

    page = {"platform": "web", "url": "https://shop.example/", "human_check": "Prove your humanity"}
    monkeypatch.setattr(rt, "_web_app", True)
    monkeypatch.setattr(rt, "snapshot", lambda: dict(page))
    monkeypatch.setattr(rt, "solve_captchas", lambda: False)
    assert "prove that a person is there" in rt.human_check()
