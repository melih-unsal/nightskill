"""The browser's mouse moves and clicks the way a person's does (drivers/human_mouse.py)."""

from __future__ import annotations

import math
import random

import pytest

from nightskill.config import EDITABLE_SETTINGS, _base_settings, mouse_mode
from nightskill.drivers import human_mouse as hm


def test_the_path_curves_slows_at_both_ends_and_lands_exactly() -> None:
    rng = random.Random(7)
    pts = hm.path((100, 100), (700, 400), rng=rng)
    assert pts[-1][:2] == (700, 400)
    assert len(pts) >= 10
    # Not a ruler line: some point is well off the straight line from start to end.
    dx, dy = 600, 300
    off = max(abs(dy * (x - 100) - dx * (y - 100)) / math.hypot(dx, dy) for x, y, _ in pts)
    assert off > 10
    # Slow start and end, fast middle (ignoring an overshoot's way back).
    steps = [math.dist(pts[i][:2], pts[i + 1][:2]) for i in range(len(pts) - 1)][:20]
    assert max(steps) > 3 * steps[0]


def test_far_and_small_takes_longer_than_near_and_big() -> None:
    rng = random.Random(1)
    near = sum(hm.duration_s(80, 120, random.Random(1)) for _ in range(20))
    far = sum(hm.duration_s(900, 12, random.Random(1)) for _ in range(20))
    assert far > 2 * near
    assert hm.path((5, 5), (6, 5), rng=rng) == [(6, 5, 0.0)]


def test_it_lands_on_the_button_not_on_its_center_pixel() -> None:
    rng = random.Random(3)
    box = (100, 200, 120, 32)
    spots = [hm.point_in(box, rng) for _ in range(200)]
    assert all(100 < x < 220 and 200 < y < 232 for x, y in spots)
    assert sum(1 for x, y in spots if (round(x), round(y)) == (160, 216)) < 10
    assert len({(round(x), round(y)) for x, y in spots}) > 50


def test_a_scroll_turns_the_wheel_a_notch_at_a_time() -> None:
    steps = hm.wheel_steps(-360, random.Random(2))
    assert [n for n, _ in steps] == [-100, -100, -100, -60]


def test_auto_by_default_and_a_choice_on_the_settings_page() -> None:
    assert _base_settings().human_mouse == "auto"
    assert EDITABLE_SETTINGS["human_mouse"] is mouse_mode
    assert [mouse_mode(v) for v in ("auto", "ALWAYS", "off", True, "false")] == ["auto", "always", "off", "always", "off"]
    with pytest.raises(ValueError):
        mouse_mode("sometimes")


def test_bot_detection_cookies_are_recognised() -> None:
    assert hm.watchers_in(["_abck", "session", "_px3", "cf_clearance"]) == ["akamai", "perimeterx", "cloudflare"]
    assert hm.watchers_in(["session", "csrftoken"]) == []


pytest.importorskip("playwright.async_api")

PAGE = """<html><body style="margin:0">
<button id="b" style="position:absolute;left:900px;top:600px;width:140px;height:40px">Go</button>
<script>
WATCHER
window.log = [];
for (const k of ["mousemove", "mousedown", "mouseup", "click"])
  addEventListener(k, e => log.push([k, e.clientX, e.clientY, performance.now(), e.isTrusted]), true);
</script></body></html>"""


async def _driver(human: bool | str, watcher: str = "", session: bool = False):
    from nightskill.drivers.base import Action
    from nightskill.drivers.browser import BrowserDriver

    drv = BrowserDriver(headless=True, profile_dir="", cdp_url="", human_mouse=human)
    try:
        app = {"name": "t", "kind": "web", "url": "data:text/html," + PAGE.replace("WATCHER", watcher).replace("#", "%23")}
        if session:
            app["storage_state"] = {"cookies": [], "origins": []}
        await drv.launch(app)
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"no browser: {exc}")
    res = await drv.act(Action(kind="click", selector={"role": "button", "name": "Go"}))
    assert res.ok, res.error
    log = await drv.page.evaluate("() => log")
    await drv.close()
    return log


async def test_a_click_travels_to_a_spot_on_the_button_and_holds_the_press() -> None:
    log = await _driver(True)
    moves = [e for e in log if e[0] == "mousemove"]
    down = next(e for e in log if e[0] == "mousedown")
    up = next(e for e in log if e[0] == "mouseup")
    assert len(moves) >= 8  # the hand travelled
    assert all(e[4] for e in log)  # real input events, not synthetic ones
    assert 900 <= down[1] <= 1040 and 600 <= down[2] <= 640
    assert (down[1], down[2]) == (moves[-1][1], moves[-1][2])  # no jump between the last move and the press
    assert up[3] - down[3] >= 40  # the button was held, not tapped in the same millisecond
    assert any(e[0] == "click" for e in log)


async def test_switched_off_the_click_goes_straight_to_the_button() -> None:
    log = await _driver(False)
    assert len([e for e in log if e[0] == "mousemove"]) <= 2
    assert any(e[0] == "click" for e in log)


def _moves(log: list) -> int:
    return len([e for e in log if e[0] == "mousemove"])


async def test_auto_moves_straight_where_nothing_watches() -> None:
    log = await _driver("auto")
    assert _moves(log) <= 2 and any(e[0] == "click" for e in log)


async def test_auto_turns_the_hand_on_where_a_bot_detection_script_is_on_the_page() -> None:
    log = await _driver("auto", watcher="window.bmak = {};")  # Akamai Bot Manager's sensor
    assert _moves(log) >= 8


async def test_auto_uses_the_hand_with_a_saved_login() -> None:
    log = await _driver("auto", session=True)
    assert _moves(log) >= 8
