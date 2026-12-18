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


def test_lite_mode_matches_web_apps_only_and_without_the_api(apps: None, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}
    monkeypatch.setattr(cli, "_req", lambda *a, **k: pytest.fail("lite mode must not call an API"))
    monkeypatch.setattr(lite, "run_lite", lambda target, opts, console: seen.update(target=target) or {"status": "done"})
    res = CliRunner().invoke(cli.app, ["learn", "task list", "--lite", "--no-browser", "--yes"])
    assert res.exit_code == 1  # "task list" scores 0.7: --yes takes only a sure match, and there is no input
    res = CliRunner().invoke(cli.app, ["learn", "task list", "--lite", "--no-browser"], input="1\n")
    assert res.exit_code == 0, res.output
    assert seen["target"] == "todo"
    res = CliRunner().invoke(cli.app, ["learn", "nothing-like-it", "--lite"])
    assert res.exit_code == 1 and "unknown web app" in res.output and "todo" in res.output


def test_find_lists_matches_without_starting_anything(apps: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli, "_req", lambda *a, **k: pytest.fail("an exact name needs no app finder"))
    res = CliRunner().invoke(cli.app, ["find", "calculator"])
    assert res.exit_code == 0 and "calculator (Galculator)  match 100%" in res.output
    assert "nightskill learn calculator" in res.output
