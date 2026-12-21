"""`nightskill learn` understands typos, descriptions and links, and asks "did you mean ...?" in the terminal."""

from __future__ import annotations

from typing import Any

import pytest
from typer.testing import CliRunner

from nightskill import cli, lite, resolve

APPS = {
    "calculator": {"title": "Galculator", "kind": "desktop", "goal": "Learn the basic calculator"},
    "libreoffice-calc": {"title": "LibreOffice Calc", "kind": "desktop", "goal": "Learn the spreadsheet"},
    "todo": {"title": "Tasks (TodoMVC style web app)", "kind": "web", "goal": "Learn the task list web app"},
}


def test_exact_names_typos_and_words() -> None:
    assert resolve.score("calculator", "calculator", APPS["calculator"]) == 1.0
    assert resolve.score("Galculator", "calculator", APPS["calculator"]) == 1.0
    assert resolve.score("calculater", "calculator", APPS["calculator"]) >= 0.8
    assert resolve.score("calc", "libreoffice-calc", APPS["libreoffice-calc"]) >= 0.7
    assert resolve.score("photoshop", "calculator", APPS["calculator"]) < 0.6
    assert resolve.close_apps("calculater", APPS)[0][0] == "calculator"
    assert resolve.close_apps("task list", APPS, kind="web")[0][0] == "todo"
    assert resolve.close_apps("photoshop", APPS) == []
    assert resolve.is_url("https://x.org") and resolve.is_url("www.x.org") and not resolve.is_url("x")


@pytest.fixture
def apps(monkeypatch: pytest.MonkeyPatch) -> None:
    import nightskill.config as config

    monkeypatch.setattr(config, "load_apps_config", lambda: APPS)
    monkeypatch.setattr(cli, "_api_up", lambda: True)


def test_a_typo_asks_did_you_mean_and_starts_the_pick(apps: None, monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[tuple[str, str, Any]] = []
    monkeypatch.setattr(cli, "_req", lambda m, p, **kw: sent.append((m, p, kw.get("json"))) or {"id": "c1", "budget_usd": 0.5})
    res = CliRunner().invoke(cli.app, ["learn", "calculater", "--detach", "--no-browser"], input="1\n")
    assert res.exit_code == 0, res.output
    assert "Did you mean:" in res.output and "1) calculator (Galculator)" in res.output
    assert sent == [("POST", "/api/runs", {"app": "calculator", "budget_usd": None, "goal": None})]


def test_saying_no_to_every_match_asks_the_app_finder(apps: None, monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[tuple[str, str, Any]] = []

    def fake(method: str, path: str, **kw: Any) -> Any:
        sent.append((method, path, kw.get("json")))
        if path == "/api/apps/find":
            return {"status": "confirm", "query": "a paint program", "message": "Did you mean Pinta? Install it with apt?",
                    "candidates": [{"key": "apt:pinta", "source": "apt", "title": "Pinta", "package": "pinta",
                                    "install": True, "description": "simple drawing program"},
                                   {"key": "apt:kolourpaint", "source": "apt", "title": "KolourPaint",
                                    "package": "kolourpaint", "install": True}]}
        if path == "/api/apps/accept":
            assert kw["timeout"] >= 600  # an apt install takes minutes
            return {"name": "pinta", "title": "Pinta"}
        return {"id": "pinta-1", "budget_usd": 0.5}

    monkeypatch.setattr(cli, "_req", fake)
    res = CliRunner().invoke(cli.app, ["learn", "a paint program", "--detach", "--no-browser"], input="2\n")
    assert res.exit_code == 0, res.output
    assert "1) Pinta [install with apt (pinta)]: simple drawing program" in res.output
    assert [p for _, p, _ in sent] == ["/api/apps/find", "/api/apps/accept", "/api/runs"]
    assert sent[1][2]["candidate"]["package"] == "kolourpaint" and sent[2][2]["app"] == "pinta"


def test_nothing_is_installed_without_a_yes(apps: None, monkeypatch: pytest.MonkeyPatch) -> None:
    paths: list[str] = []

    def fake(method: str, path: str, **kw: Any) -> Any:
        paths.append(path)
        return {"status": "confirm", "message": "Did you mean Pinta?",
                "candidates": [{"source": "apt", "title": "Pinta", "package": "pinta", "install": True}]}

    monkeypatch.setattr(cli, "_req", fake)
    res = CliRunner().invoke(cli.app, ["learn", "paint", "--detach"], input="n\n")
    assert res.exit_code == 1 and "Nothing was started" in res.output and paths == ["/api/apps/find"]


def test_no_match_says_how_to_name_the_app(apps: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "_req", lambda m, p, **kw: {"status": "not_found", "message": "Nothing in apt matches.",
                                                         "candidates": []})
    res = CliRunner().invoke(cli.app, ["learn", "xyzzy", "--detach"])
    assert res.exit_code == 1
    assert "error  Nothing in apt matches." in res.output and "nightskill apps" in res.output


def test_lite_mode_matches_without_the_api(apps: None, monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill import app_lookup

    seen: dict[str, Any] = {}

    async def no_web(q: str, use_model: bool = True) -> list:
        return []

    monkeypatch.setattr(app_lookup, "desktop_candidates", lambda q, entries=None, limit=3: [])
    monkeypatch.setattr(app_lookup, "web_candidates", no_web)
    monkeypatch.setattr(cli, "_req", lambda *a, **k: pytest.fail("lite mode must not call an API"))
    monkeypatch.setattr(lite, "run_lite", lambda target, opts, console: seen.update(target=target) or {"status": "done"})
    res = CliRunner().invoke(cli.app, ["learn", "task list", "--lite", "--no-browser", "--yes"])
    assert res.exit_code == 1  # "task list" scores 0.7: --yes takes only a sure match, and there is no input
    res = CliRunner().invoke(cli.app, ["learn", "task list", "--lite", "--no-browser"], input="1\n")
    assert res.exit_code == 0, res.output
    assert seen["target"] == "todo"
    res = CliRunner().invoke(cli.app, ["learn", "nothing-like-it", "--lite"])
    assert res.exit_code == 1 and "no app named 'nothing-like-it'" in res.output and "https://" in res.output


def test_lite_offers_the_app_installed_here_and_the_web_app(apps: None, monkeypatch: pytest.MonkeyPatch,
                                                           tmp_path: Any) -> None:
    from nightskill import app_lookup

    entry = {"desktop_id": "slack", "name": "Slack", "generic_name": "", "comment": "Team communication",
             "launch": "slack", "program": "slack", "categories": [], "keywords": [], "wm_class": "Slack"}

    async def web(q: str, use_model: bool = True) -> list:
        return [{"kind": "web", "title": "Slack", "url": "https://app.slack.com", "login": True}]

    seen: dict[str, Any] = {}
    saved: dict[str, Any] = {}
    monkeypatch.setattr(app_lookup, "installed_here", lambda: [entry])
    monkeypatch.setattr(app_lookup, "web_candidates", web)
    monkeypatch.setattr(app_lookup, "apt_candidates", lambda q: [])  # this computer's apt has a "slack" package
    import nightskill.config as config

    monkeypatch.setattr(config, "save_user_app", lambda name, spec: saved.update({name: spec}))
    monkeypatch.setattr(lite, "run_lite", lambda target, opts, console: seen.update(target=target) or {"status": "done"})
    monkeypatch.setattr(lite, "app_kind", lambda target: "web")
    res = CliRunner().invoke(cli.app, ["learn", "slack", "--lite", "--no-browser"], input="2\n")
    assert res.exit_code == 0, res.output
    assert "1) Slack, the app installed on this computer (slack)" in res.output
    assert "2) Slack on the web: https://app.slack.com (you will be asked to sign in)" in res.output
    assert seen["target"] == "https://app.slack.com"
    res = CliRunner().invoke(cli.app, ["learn", "slack", "--lite", "--no-browser"], input="1\n")
    assert res.exit_code == 0, res.output
    assert seen["target"] == "slack" and saved["slack"]["kind"] == "desktop" and saved["slack"]["process"] == "slack"
    res = CliRunner().invoke(cli.app, ["learn", "slack", "--lite", "--no-browser"], input="n\n")
    assert res.exit_code == 1 and "Nothing was started." in res.output
    res = CliRunner().invoke(cli.app, ["learn", "slack", "--lite", "--no-browser"], input="maybe\n2\n")
    assert res.exit_code == 0 and "Type a number from 1 to 2, or n for none." in res.output
    assert seen["target"] == "https://app.slack.com"
    res = CliRunner().invoke(cli.app, ["learn", "slack", "--lite", "--no-browser"], input="y\n")
    assert res.exit_code == 0 and seen["target"] == "slack"  # a yes takes the first


def test_without_the_api_learn_says_how_to_do_it_without_docker(apps: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "_api_up", lambda: False)
    res = CliRunner().invoke(cli.app, ["learn", "slack"])
    assert res.exit_code == 1 and "nightskill learn slack --lite" in res.output


def test_find_lists_matches_without_starting_anything(apps: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "_req", lambda *a, **k: pytest.fail("an exact name needs no app finder"))
    res = CliRunner().invoke(cli.app, ["find", "calculator"])
    assert res.exit_code == 0 and "calculator (Galculator)  match 100%" in res.output
    assert "nightskill learn calculator" in res.output


def test_find_answers_from_the_known_apps_when_the_api_is_not_running(apps: None, monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    def down(*a: Any, **k: Any) -> Any:
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "get", down)
    monkeypatch.setattr(cli, "_req", lambda *a, **k: pytest.fail("no app finder without the API"))
    res = CliRunner().invoke(cli.app, ["find", "calculater"])
    assert res.exit_code == 0 and "calculator (Galculator)" in res.output
    assert "Start it with: nightskill learn calculator" in res.output and "error" not in res.output


def test_a_name_without_its_version_is_almost_exact():
    """`nightskill learn gimp --yes` takes the installed gimp-2.10 without asking: --yes picks only a match of 0.9 or
    more, and the program's name without its version number is one."""
    from nightskill.resolve import score

    assert score("gimp", "gimp-2.10", {"title": "GNU Image Manipulation Program"}) >= 0.9
    # The second run: the app is saved as gimp-2-10, and `learn gimp --yes` takes it again without asking.
    assert score("gimp", "gimp-2-10", {"title": "GNU Image Manipulation Program"}) >= 0.9
    assert score("python", "python3.12", {}) >= 0.9
    assert score("gimp", "gimp", {}) == 1.0
    assert score("2", "gimp-2.10", {}) < 0.7


def test_learn_takes_the_app_saved_under_its_versioned_name_without_asking(monkeypatch):
    # A second `learn gimp` listed gimp-2-10 next to apt packages and asked "Did you mean".
    from nightskill import app_lookup, cli
    from nightskill.sandbox import daemon

    monkeypatch.setattr("nightskill.lite.host_platform", lambda: "linux")
    monkeypatch.setattr(daemon, "missing_programs", lambda launch: [])

    def no_search(*a, **k):  # noqa: ANN002, ANN003, ANN202
        raise AssertionError("searched although the app is known")

    for f in ("desktop_candidates", "web_candidates", "apt_candidates"):
        monkeypatch.setattr(app_lookup, f, no_search)
    apps = {"gimp-2-10": {"title": "GNU Image Manipulation Program", "kind": "desktop", "platform": "linux",
                          "launch": "gimp-2.10"}}
    assert cli._resolve_lite("gimp", apps, yes=False) == "gimp-2-10"
