"""Windows (UI Automation) and macOS (AX) drivers, without Windows or macOS.

The platform parts that need the OS (COM, pyobjc) are thin; everything else,
key parsing, role mapping, the tree walk, selector resolution and the action
dispatch, is shared and runs here against a fake accessibility tree.
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from nightskill.drivers import mac_ax, windows_uia
from nightskill.drivers.base import Action
from nightskill.drivers.native import NativeDriver, NodeInfo, parse_key_combo, parse_key_sequence
from nightskill.sandbox import daemon, pool


# Keys -----------------------------------------------------------------------------
def test_key_combos_use_xdotool_syntax() -> None:
    assert parse_key_combo("Return") == [("special", "enter")]
    assert parse_key_combo("Escape") == [("special", "esc")]
    assert parse_key_combo("ctrl+s") == [("special", "ctrl"), ("char", "s")]
    assert parse_key_combo("cmd+shift+Z") == [("special", "cmd"), ("special", "shift"), ("char", "z")]
    assert parse_key_combo("KP_Add") == [("char", "+")]
    assert parse_key_combo("plus") == [("char", "+")]
    assert parse_key_combo("+") == [("char", "+")]
    assert parse_key_combo("ctrl++") == [("special", "ctrl"), ("char", "+")]
    assert parse_key_combo("A") == [("char", "A")]
    assert parse_key_combo("F5") == [("special", "f5")]
    assert parse_key_sequence("ctrl+a BackSpace") == [[("special", "ctrl"), ("char", "a")], [("special", "backspace")]]
    with pytest.raises(ValueError):
        parse_key_combo("NoSuchKey")


# Role mapping ----------------------------------------------------------------------
def test_uia_roles_and_states() -> None:
    assert windows_uia.map_role("ButtonControl") == "push button"
    assert windows_uia.map_role("ButtonControl", toggle=True) == "toggle button"
    assert windows_uia.map_role("MenuItemControl") == "menu item"
    assert windows_uia.map_role("MenuItemControl", in_menubar=True) == "menu"
    assert windows_uia.map_role("EditControl") == "text"
    assert windows_uia.map_role("PaneControl") == ""  # containers are walked through, not listed
    assert "TitleBarControl" in windows_uia.SKIP_SUBTREE  # never offer the window's close button
    st = windows_uia.node_states(enabled=False, focused=True, toggle_on=True, selected=None, expanded=False, editable=True)
    assert st == ["focused", "checked", "editable", "insensitive"]


def test_ax_roles_names_and_states() -> None:
    assert mac_ax.map_role("AXButton") == "push button"
    assert mac_ax.map_role("AXRadioButton", "AXTabButton") == "page tab"
    assert mac_ax.map_role("AXMenuBarItem") == "menu"
    assert mac_ax.map_role("AXTextArea") == "text"
    assert mac_ax.map_role("AXGroup") == ""
    assert mac_ax.ax_name({"AXTitle": "", "AXDescription": "Close tab"}) == "Close tab"
    assert "AXCloseButton" in mac_ax.WINDOW_CHROME
    assert mac_ax.ax_states("AXCheckBox", {"AXValue": 1, "AXEnabled": False}) == ["checked", "insensitive"]
    assert mac_ax.ax_states("AXMenuItem", {"AXMenuItemMarkChar": "✓"}) == ["checked"]
    assert "editable" in mac_ax.ax_states("AXTextField", {})


# Shared native driver on a fake tree ---------------------------------------------------
class FakeInput:
    def __init__(self) -> None:
        self.log: list[tuple] = []

    def press_keys(self, keys: str) -> None:
        self.log.append(("keys", keys))

    def type_text(self, text: str) -> None:
        self.log.append(("type", text))

    def click(self, x: int, y: int, count: int = 1) -> None:
        self.log.append(("click", x, y, count))

    def move(self, x: int, y: int) -> None:
        self.log.append(("move", x, y))

    def scroll(self, delta: int) -> None:
        self.log.append(("scroll", delta))


def node(role: str, name: str = "", bbox=(0, 0, 10, 10), kids=(), **kw: Any) -> dict[str, Any]:
    return {"info": NodeInfo(role=role, name=name, bbox=bbox, **kw), "kids": list(kids)}


class FakeNative(NativeDriver):
    name = "fake_native"
    platform = "macos"
    select_all = "cmd+a"

    def __init__(self, tree: dict[str, Any]) -> None:
        super().__init__(input_factory=FakeInput)
        self.tree = tree
        self.started = 0
        self.activated = 0
        self.pressed: list[str] = []

    def _start_app(self) -> None:
        self.started += 1

    def _stop_app(self) -> None:
        pass

    def _windows(self):  # noqa: ANN202
        return [("Untitled", self.tree, True), ("menu bar", node("", kids=[node("menu", "File", (0, 0, 40, 20))]), False)]

    def _children(self, n):  # noqa: ANN001, ANN202
        return n["kids"]

    def _info(self, n):  # noqa: ANN001, ANN202
        return n["info"]

    def _press(self, n):  # noqa: ANN001, ANN202
        self.pressed.append(n["info"].name)
        return True

    def _activate(self) -> None:
        self.activated += 1

    def _screen_size(self):  # noqa: ANN202
        return (1440, 900)


def make_tree() -> dict[str, Any]:
    return node(
        "",
        bbox=None,
        kids=[
            node("", skip_children=True, kids=[node("push button", "Close", (5, 5, 10, 10))]),  # window chrome
            node("text", "", (100, 100, 400, 300), states=["editable"], value="hello"),
            node("push button", "Bold", (10, 40, 20, 20)),
            node("push button", "Disabled", (40, 40, 20, 20), states=["insensitive"]),
            node("label", "Ready"),
            node("push button", "Offscreen", (5000, 5000, 20, 20)),  # outside the screen: no box, no action
            node("", hidden=True, kids=[node("menu item", "Hidden item", (10, 10, 50, 20))]),
            node("combo box", "Font", (300, 40, 80, 20)),
        ],
    )


@pytest.mark.asyncio
async def test_native_snapshot_walks_windows_and_menu_bar() -> None:
    drv = FakeNative(make_tree())
    drv.app = {"name": "textedit"}
    snap = await drv.snapshot()
    names = [(e.id, e.role, e.name) for e in snap.elements]
    assert ("e1", "text", "") in names
    assert any(n == "Bold" for _, _, n in names)
    assert any(n == "File" and r == "menu" for _, r, n in names)  # macOS menu bar listed as its own window
    assert not any(n in ("Close", "Hidden item", "Offscreen") for _, _, n in names)
    assert "Ready" in snap.texts
    assert snap.platform == "macos" and snap.screen == (1440, 900)
    assert snap.window_title == "Untitled" and "menu bar" in snap.windows
    assert "Disabled" not in [e.name for e in snap.actionable()]
    assert "cmd" in snap.compact()  # the agent is told shortcuts use cmd on macOS


@pytest.mark.asyncio
async def test_native_actions_use_real_input() -> None:
    drv = FakeNative(make_tree())
    drv.app = {"name": "textedit"}
    await drv.snapshot()
    r = await drv.act(Action(kind="click", selector={"role": "push button", "name": "Bold"}))
    assert r.ok and r.point == (20, 50)
    assert ("click", 20, 50, 1) in drv._input.log
    r = await drv.act(Action(kind="type", selector={"role": "text", "name": ""}, text="hi", clear=True))
    assert r.ok
    assert ("keys", "cmd+a BackSpace") in drv._input.log and ("type", "hi") in drv._input.log
    r = await drv.act(Action(kind="key", keys="cmd+s"))
    assert r.ok and drv.activated >= 1 and ("keys", "cmd+s") in drv._input.log
    r = await drv.act(Action(kind="click", selector={"role": "push button", "name": "Nope"}))
    assert not r.ok and "not found" in r.error
    # No box: the accessibility action (AXPress / Invoke) is used instead of the mouse.
    drv.app["click_mode"] = "action"
    r = await drv.act(Action(kind="click", selector={"role": "push button", "name": "Bold"}))
    assert r.ok and drv.pressed == ["Bold"]


@pytest.mark.asyncio
async def test_native_launch_starts_only_when_not_running() -> None:
    drv = FakeNative(make_tree())
    await drv.launch({"name": "textedit", "startup_timeout": 2})
    assert drv.started == 0  # windows already there: attach, do not start a second copy
    drv._windows = lambda: []  # type: ignore[method-assign]
    with pytest.raises(RuntimeError):
        await drv.launch({"name": "textedit", "startup_timeout": 0.5})
    assert drv.started == 1


# Daemon --------------------------------------------------------------------------------
def test_daemon_refuses_apps_of_another_platform(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(daemon, "host_platform", lambda: "linux")
    with pytest.raises(HTTPException) as exc:
        daemon.make_driver({"name": "notepad-windows", "kind": "desktop", "platform": "windows"})
    assert exc.value.status_code == 400 and "windows app" in exc.value.detail


def test_daemon_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NIGHTSKILL_DAEMON_TOKEN", "s3cret")
    monkeypatch.delenv("DISPLAY", raising=False)
    client = TestClient(daemon.create_app(101))
    assert client.get("/health").status_code == 401
    assert client.get("/health", headers={"X-Nightskill-Token": "wrong"}).status_code == 401
    r = client.get("/health", headers={"X-Nightskill-Token": "s3cret"})
    assert r.status_code == 200 and r.json()["platform"] == daemon.host_platform()


def test_daemon_health_needs_a_live_display(monkeypatch: pytest.MonkeyPatch) -> None:
    # A slot whose Xvfb died (for example a stale lock after a restart) must not look healthy.
    monkeypatch.delenv("NIGHTSKILL_DAEMON_TOKEN", raising=False)
    monkeypatch.setattr(daemon, "host_platform", lambda: "linux")
    monkeypatch.setenv("DISPLAY", ":987")
    r = TestClient(daemon.create_app(102)).get("/health")
    assert r.status_code == 503 and "not running" in r.json()["detail"]
    assert daemon.display_alive(None) and daemon.display_alive("host:0")


def test_daemon_checks_that_an_app_can_start(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(daemon, "host_platform", lambda: "linux")
    have = {"gsettings", "mousepad", "galculator"}
    monkeypatch.setattr(daemon.shutil, "which", lambda prog: f"/usr/bin/{prog}" if prog in have else None)
    assert daemon.missing_programs("gsettings set a b never; mousepad") == []
    assert daemon.missing_programs("FOO=1 exec libreoffice --calc && true") == ["libreoffice"]
    launch = 'if [ -e /opt/game/save ]; then cd /opt/game; mousepad -l; else libreoffice; fi'
    assert daemon.missing_programs(launch) == ["libreoffice"]
    assert daemon.check_app({"kind": "desktop", "launch": "galculator"})["available"]
    no = daemon.check_app({"kind": "desktop", "launch": "libreoffice --calc"})
    assert not no["available"] and "libreoffice not found" in no["reason"]
    assert daemon.check_app({"kind": "web", "url": "http://todoapp/"})["available"]
    assert "windows app" in daemon.check_app({"kind": "desktop", "platform": "windows", "launch": "notepad.exe"})["reason"]


# Pool ------------------------------------------------------------------------------------
def test_extra_slots_parse() -> None:
    slots = pool.parse_extra_slots("win1=http://host.docker.internal:7101, mac1=http://mac.local:7101/")
    assert [(s.name, s.api_url, s.vnc_url) for s in slots] == [
        ("win1", "http://host.docker.internal:7101", ""),
        ("mac1", "http://mac.local:7101", ""),
    ]
    assert pool.parse_extra_slots("") == []
    assert pool.app_platform({"kind": "web", "platform": "windows"}) == "web"
    assert pool.app_platform({"kind": "desktop", "platform": "macos"}) == "macos"
    assert pool.app_platform({"kind": "desktop"}) == "linux"


@pytest.mark.asyncio
async def test_pool_hands_out_slots_by_platform(monkeypatch: pytest.MonkeyPatch) -> None:
    linux = pool.Slot("slot1", 1, "http://desktop:7001", "http://vnc", "linux")
    win = pool.Slot("win1", 100, "http://win:7101", "", "unknown")
    platforms = {"slot1": "linux", "win1": "windows"}

    async def fake_health(slot: pool.Slot) -> bool:
        slot.platform = platforms[slot.name]
        return True

    monkeypatch.setattr(pool, "slot_health", fake_health)
    p = pool.SandboxPool([linux, win])
    assert (await p._take("windows")).name == "win1"
    assert (await p._take("linux")).name == "slot1"

    monkeypatch.setattr(pool, "NO_SLOT_TIMEOUT_S", 0.0)
    with pytest.raises(pool.NoSlotError, match="nightskill daemon"):
        await pool.SandboxPool([linux])._take("macos")


def test_daemon_reports_driver_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NIGHTSKILL_DAEMON_TOKEN", raising=False)

    class Broken:
        app: dict = {}

        async def launch(self, app):  # noqa: ANN001
            raise RuntimeError("App 'x' did not appear on the accessibility bus")

        async def close(self) -> None:
            pass

    monkeypatch.setattr(daemon, "make_driver", lambda app: Broken())
    client = TestClient(daemon.create_app(101), raise_server_exceptions=False)
    r = client.post("/launch", json={"app": {"name": "x", "kind": "web"}})
    assert r.status_code == 500 and "did not appear" in r.json()["detail"]


def test_a_windows_menu_item_is_named_without_its_keys(monkeypatch) -> None:
    """Notepad's menu says "Replace...", a tab and "Ctrl+H", as a real run on Windows showed."""
    from types import SimpleNamespace as NS

    node = NS(ControlTypeName="MenuItemControl", IsOffscreen=False, Name="Replace...\tCtrl+H", IsEnabled=True, HasKeyboardFocus=False,
              GetParentControl=lambda: NS(ControlTypeName="MenuControl"), BoundingRectangle=NS(left=0, top=0, right=9, bottom=9))
    drv = windows_uia.WindowsUIADriver(input_factory=FakeInput)
    monkeypatch.setattr(drv, "_auto", lambda: NS())
    monkeypatch.setattr(drv, "_pattern", lambda node, name: None)
    assert (drv._info(node).role, drv._info(node).name) == ("menu item", "Replace...")
