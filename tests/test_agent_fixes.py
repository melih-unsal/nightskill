"""Fixes found by running nightskill on complex web apps (crates.io, GitLab, Excalidraw)."""

from __future__ import annotations

import pytest

from nightskill.agents import orchestrator as orch
from nightskill.agents import subagent as sa
from nightskill.drivers.base import Element, Snapshot


def _snap(platform: str, elements: list[Element] | None = None) -> Snapshot:
    return Snapshot(app="x", driver="browser" if platform == "web" else "atspi", platform=platform,
                    window_title="Page", elements=elements or [])


def _state(start: str = "start", cur: str = "here") -> dict:
    return {"cur_hash": cur, "start_hash": start, "escape_tried": [], "app": "x", "todo": []}


class _Rt:
    def __init__(self, snap: Snapshot) -> None:
        self.snapshot = snap


async def test_backtrack_goes_back_a_page_on_the_web_and_presses_escape_on_the_desktop() -> None:
    state = {**_state(), "app_spec": {"url": "https://crates.io/", "kind": "web"}}
    page = _snap("web")
    page.url = "https://crates.io/crates/serde"
    web = await sa._navigation(state, _Rt(page), {})
    desk = await sa._navigation(state, _Rt(_snap("linux")), {})
    assert web["pending"]["keys"] == "alt+Left"
    assert desk["pending"]["keys"] == "Escape"
    # a whiteboard never leaves its first page: there is nothing to go back to
    board = _snap("web")
    board.url = "http://localhost:8091/"
    one_page = await sa._navigation({**_state(), "app_spec": {"url": "http://localhost:8091/"}}, _Rt(board), {})
    assert one_page["pending"]["keys"] == "Escape"


def test_a_group_that_repeats_an_earlier_topic_is_recognised() -> None:
    earlier = [{"title": "README headings and folder listing, signed out",
                "objective": "Read the README headings and list the folder files of gitlab-runner"},
               {"title": "Merge requests list: search, filters and sorting",
                "objective": "Search merge requests, filter by state and sort them"}]
    assert orch.repeats_earlier("Verify README headings and file tree on gitlab-runner",
                                "Verify the README headings and the folder listing of gitlab-runner, read-only", earlier)
    assert orch.repeats_earlier("Verify README and folder listing signed out", "Check README and folder listing", earlier)
    assert not orch.repeats_earlier("Issue detail: open one issue and read title and state",
                                    "Open one issue and read its title and state", earlier)
    assert not orch.repeats_earlier("Pull requests list and filters", "List pull requests and filter them", earlier)
    assert not orch.repeats_earlier("Merge requests sort and state tabs",
                                    "Use the sort options and the Open/Merged/Closed tabs of merge requests", earlier)


async def test_a_launch_that_fails_once_is_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    slept = []

    async def no_sleep(s: float) -> None:
        slept.append(s)

    monkeypatch.setattr(orch.asyncio, "sleep", no_sleep)

    class Flaky:
        calls = 0

        async def launch(self, app: dict) -> None:
            self.calls += 1
            if self.calls < 2:
                raise RuntimeError("net::ERR_CONNECTION_RESET")

    d = Flaky()
    await orch._launch_with_retries(d, {"name": "web"}, "slot1")
    assert d.calls == 2 and slept == [orch.LAUNCH_BACKOFF_S[0]]

    class Broken:
        async def launch(self, app: dict) -> None:
            raise RuntimeError("not installed")

    with pytest.raises(orch.AppLaunchError, match="could not start 'web' in slot1: not installed"):
        await orch._launch_with_retries(Broken(), {"name": "web"}, "slot1")


def test_speculative_danger_flags_are_recognised() -> None:
    assert sa.SPECULATIVE_RX.search("main menu may contain Clear canvas and Reset")
    assert sa.SPECULATIVE_RX.search("Actions dropdown might trigger pipelines")
    assert not sa.SPECULATIVE_RX.search("Log in with GitHub signs in externally")


def test_known_dangerous_controls_on_the_screen_are_listed_for_the_model() -> None:
    els = [Element(id="e1", role="button", name="Log in with GitHub", actions=["click"], path="h0/b0"),
           Element(id="e2", role="link", name="Docs", actions=["click"], path="h0/a0")]
    assert sa._dangerous_here(_snap("web", els), {("button", "Log in with GitHub")}) == "button 'Log in with GitHub'"
    assert sa._dangerous_here(_snap("web", els), set()) == ""


def test_a_page_of_another_site_or_an_error_page_is_off_the_app() -> None:
    app = {"url": "https://crates.io/", "kind": "web"}

    def at(url: str, platform: str = "web") -> Snapshot:
        s = _snap(platform)
        s.url = url
        return s

    assert not sa.off_app(at("https://crates.io/crates/serde"), app)
    assert sa.off_app(at("https://docs.rs/serde"), app)
    assert sa.off_app(at("chrome-error://chromewebdata/"), app)
    assert not sa.off_app(at("about:blank"), app)
    assert not sa.off_app(at("https://docs.rs/serde"), {**app, "allow_external_links": True})
    assert not sa.off_app(at("", "linux"), app)


def test_a_list_entry_is_found_by_the_data_it_starts_with():
    from nightskill.drivers.base import resolve_selector

    els = [Element(id="e1", role="link", name="rails-i18n 8.1.2 Locale data 150,326,387", path="a0"),
           Element(id="e2", role="link", name="rails 8.1.4.1 Full-stack web application framework. 831,370,423", path="a1"),
           Element(id="e3", role="button", name="Delete all", path="b0")]
    assert resolve_selector(els, {"role": "link", "name": "rails"}).id == "e2"
    assert resolve_selector(els, {"role": "link", "name": "rail"}) is None  # a whole word, not a part of one
    assert resolve_selector(els, {"role": "button", "name": "Delete"}) is None  # never a button


def test_a_counted_tab_is_found_by_its_name():
    from nightskill.drivers.base import resolve_selector

    els = [Element(id="e1", role="link", name="3832 Dependants", path="a0"),
           Element(id="e2", role="link", name="Dependencies", path="a1")]
    assert resolve_selector(els, {"role": "link", "name": "Dependants"}).id == "e1"


def test_a_tab_with_a_count_after_its_name_is_found():
    from nightskill.drivers.base import resolve_selector

    els = [Element(id="e1", role="tab", name="Open 120", path="t0"), Element(id="e2", role="tab", name="Merged 999+", path="t1"),
           Element(id="e3", role="tab", name="Closed (4)", path="t2")]
    assert resolve_selector(els, {"role": "tab", "name": "Merged"}).id == "e2"
    assert resolve_selector(els, {"role": "tab", "name": "Closed"}).id == "e3"
    assert resolve_selector(els, {"role": "tab", "name": "All"}) is None
