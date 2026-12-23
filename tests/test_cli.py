from typer.testing import CliRunner

from nightskill import cli

runner = CliRunner()


def test_help_lists_the_main_commands():
    out = runner.invoke(cli.app, ["--help"]).output
    for cmd in ("learn", "pause", "resume", "step", "stop", "providers", "install-skills", "hello", "test", "doctor"):
        assert cmd in out


def test_version_and_apps():
    assert runner.invoke(cli.app, ["version"]).output.strip() == "0.9.13"
    assert runner.invoke(cli.app, ["--version"]).output.strip() == "0.9.13"
    assert "learn" in runner.invoke(cli.app, []).output  # no arguments: the help, as before
    assert "calculator" in runner.invoke(cli.app, ["apps"]).output


def test_learn_posts_a_run_and_opens_the_live_page(monkeypatch):
    sent, opened = [], []
    monkeypatch.setattr(cli, "_req", lambda m, p, **kw: sent.append((m, p, kw)) or {"id": "calc-1", "budget_usd": 0.5})
    monkeypatch.setattr(cli.webbrowser, "open", lambda url, new=0: opened.append(url))
    monkeypatch.setattr(cli, "_resolve_app", lambda q, **kw: q)  # the config files below "do not exist" either
    monkeypatch.setattr(cli.Path, "exists", lambda self: False)  # not inside a container
    monkeypatch.delenv("NIGHTSKILL_NO_BROWSER", raising=False)
    res = runner.invoke(cli.app, ["learn", "calculator", "--budget", "0.2", "--detach"])
    assert res.exit_code == 0, res.output
    assert sent[0][:2] == ("POST", "/api/runs") and sent[0][2]["json"]["budget_usd"] == 0.2
    assert opened == ["http://localhost:5173/live/calc-1"]


def test_unreachable_api_gives_a_helpful_error(monkeypatch):
    monkeypatch.setenv("NIGHTSKILL_API_URL", "http://127.0.0.1:9")
    res = runner.invoke(cli.app, ["runs"])
    assert res.exit_code == 2 and "docker compose up" in res.output


def test_install_skills_for_another_agent(tmp_path):
    res = runner.invoke(cli.app, ["install-skills", "calculator", "--agent", "cursor"], input="y\n")
    assert res.exit_code == 2 and "claude, codex, cursor, gemini, copilot" in res.output
    res = runner.invoke(cli.app, ["install-skills", "calculator", "--agent", "codex", "--target", str(tmp_path / "s")], input="n\n")
    assert res.exit_code == 1 and "Codex" in res.output and not (tmp_path / "s").exists()


def test_install_skills_asks_first(tmp_path):
    res = runner.invoke(cli.app, ["install-skills", "calculator", "--target", str(tmp_path / "skills")], input="n\n")
    assert res.exit_code == 1 and not (tmp_path / "skills").exists()


def test_connecting_claude_registers_for_every_folder_and_again_replaces_it(monkeypatch):
    import subprocess
    from types import SimpleNamespace

    registered: dict[str, str] = {}
    ran: list[list[str]] = []

    def fake_run(args, **kw):  # noqa: ANN001, ANN003, ARG001 - `claude mcp add/remove` with a user scope
        ran.append(args)
        name = next(a for a in args if a.startswith("nightskill-"))
        if args[2] == "remove":
            registered.pop(name, None)
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        assert args[3:5] == ["-s", "user"]  # not the folder `learn --connect` happened to run in
        if name in registered:
            return SimpleNamespace(returncode=1, stdout="", stderr=f"MCP server {name} already exists in user config")
        registered[name] = args[-1]
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr("shutil.which", lambda cli_name: f"/usr/bin/{cli_name}")
    assert cli._register_mcp("todo", "claude", "/a/server.py", yes=True)
    assert cli._register_mcp("todo", "claude", "/b/server.py", yes=True)  # the second time: no error
    assert registered == {"nightskill-todo": "/b/server.py"}
    assert [a[2] for a in ran] == ["add", "add", "remove", "add"]
