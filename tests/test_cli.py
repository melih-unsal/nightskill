from typer.testing import CliRunner

from nightskill import cli

runner = CliRunner()


def test_help_lists_the_main_commands():
    out = runner.invoke(cli.app, ["--help"]).output
    for cmd in ("learn", "pause", "resume", "step", "stop", "providers", "install-skills", "hello", "test", "doctor"):
        assert cmd in out


def test_version_and_apps():
    assert runner.invoke(cli.app, ["version"]).output.strip() == "0.9.15"
    assert runner.invoke(cli.app, ["--version"]).output.strip() == "0.9.15"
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
    res = runner.invoke(cli.app, ["install-skills", "calculator", "--agent", "nope"], input="y\n")
    assert res.exit_code == 2 and "claude, codex, cursor, gemini, copilot, openclaw" in res.output
    res = runner.invoke(cli.app, ["install-skills", "calculator", "--agent", "codex", "--target", str(tmp_path / "s")], input="n\n")
    assert res.exit_code == 1 and "Codex" in res.output and not (tmp_path / "s").exists()


def test_install_skills_asks_first(tmp_path):
    res = runner.invoke(cli.app, ["install-skills", "calculator", "--target", str(tmp_path / "skills")], input="n\n")
    assert res.exit_code == 1 and not (tmp_path / "skills").exists()


def test_connecting_openclaw_again_replaces_the_entry(monkeypatch):
    """`openclaw mcp add` refuses a name it has; its Gateway may be running, so it is told not to probe."""
    import subprocess
    from types import SimpleNamespace

    saved: dict[str, list[str]] = {}
    ran: list[str] = []

    def fake_run(args, **kw):  # noqa: ANN001, ANN003, ARG001
        ran.append(args[2])
        name = next(a for a in args if a.startswith("nightskill-"))
        if args[2] == "unset":
            del saved[name]
        elif name in saved:
            return SimpleNamespace(returncode=1, stdout="", stderr=f'MCP server "{name}" already exists.')
        else:
            saved[name] = args
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr("shutil.which", lambda cli_name: f"/usr/bin/{cli_name}")
    for path in ("/a/server.py", "/b b/server.py"):
        assert cli._register_mcp("todo", "openclaw", path, yes=True)
    assert cli._register_mcp("book", "openclaw", "/c/server.py", yes=True)
    assert ran == ["add", "add", "unset", "add", "add"] and set(saved) == {"nightskill-todo", "nightskill-book"}
    add = saved["nightskill-todo"]
    assert add[add.index("--arg") + 1] == "/b b/server.py" and "--no-probe" in add
    assert "NIGHTSKILL_SANDBOX_URL=http://localhost:7001" in add and int(add[add.index("--timeout") + 1]) >= 120


def test_install_from_the_hub_into_every_agent_here(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr("shutil.which", lambda cli_name: None)  # no agent's own command: it prints them
    res = runner.invoke(cli.app, ["install", "homebank", "--agent", "all", "--yes"])
    assert res.exit_code == 1 and "OpenClaw is installed here" in res.output.replace("\n", " ")
    (tmp_path / ".openclaw").mkdir()
    (tmp_path / ".codex").mkdir()
    res = runner.invoke(cli.app, ["install", "homebank", "--agent", "all", "--yes"])
    assert res.exit_code == 0, res.output
    assert "openclaw mcp add nightskill-homebank" in res.output and "codex mcp add nightskill-homebank" in res.output
    assert [p.name for p in (tmp_path / ".openclaw" / "skills").iterdir()] == ["nightskill-homebank"]
    assert len(list((tmp_path / ".agents" / "skills").iterdir())) >= 12  # Codex gets a skill per tool
    assert runner.invoke(cli.app, ["install", "homebank", "--agent", "nope"]).exit_code == 2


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
