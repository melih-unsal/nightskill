"""`nightskill demo`: the packaged CRM, its options and the MCP registration command."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from nightskill import cli
from nightskill.demo import run as demo


def test_the_crm_ships_inside_the_package() -> None:
    for rel in ("manage.py", "settings.py", "urls.py", "crm/models.py", "crm/admin.py",
                "crm/management/commands/seed.py", "crm/migrations/0001_initial.py"):
        assert (demo.CRM_DIR / rel).exists(), rel


def test_demo_keeps_its_data_out_of_the_working_folder(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("NIGHTSKILL_DEMO_DIR", raising=False)
    assert demo.home(demo.DemoOptions()) == Path.home() / ".nightskill"
    monkeypatch.setenv("NIGHTSKILL_DEMO_DIR", str(tmp_path))
    assert demo.home(demo.DemoOptions()) == tmp_path
    env = demo.crm_env(tmp_path)
    assert env["ACME_SEED_DB"] == str(tmp_path / "seed.sqlite3") and env["DJANGO_SETTINGS_MODULE"] == "settings"


def test_demo_names_the_missing_extra(monkeypatch) -> None:
    real = __import__

    def fake(name, *a, **kw):  # noqa: ANN001, ANN002, ANN003
        if name == "django":
            raise ImportError(name)
        return real(name, *a, **kw)

    monkeypatch.setattr("builtins.__import__", fake)
    with pytest.raises(demo.DemoError, match="django") as err:
        demo.check_extras()
    assert 'nightskill[demo]' in err.value.fix


def test_demo_registers_the_server_with_this_python(tmp_path: Path, monkeypatch) -> None:
    out = tmp_path / "outputs" / "admin-panel"
    (out / "mcp_server").mkdir(parents=True)
    calls = []
    monkeypatch.setattr("nightskill.hub.fetch", lambda name, dest_root=None: out)
    monkeypatch.setattr("nightskill.generation.install.install", lambda *a, **kw: {"installed": [1, 2], "target": "x"})
    monkeypatch.setattr(demo.shutil, "which", lambda name: "/usr/bin/claude")
    monkeypatch.setattr(demo.subprocess, "run", lambda cmd, **kw: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0))
    opts = demo.DemoOptions(data_dir=tmp_path)
    _, shown, registered = demo.install_tools(opts, demo.Console(quiet=True))
    assert registered and calls[0][:3] == ["claude", "mcp", "remove"]
    add = calls[1]
    assert add[:5] == ["claude", "mcp", "add", "-s", "user"] and "NIGHTSKILL_APP_URL=http://127.0.0.1:8091/admin/" in add
    assert add[-2] == demo.sys.executable and add[-1].endswith("server.py") and "claude mcp add" in shown


def test_demo_command_reports_problems_without_a_traceback(monkeypatch) -> None:
    def boom(opts, console):  # noqa: ANN001, ARG001
        raise demo.DemoError("port 8091 is in use")

    monkeypatch.setattr(demo, "run_demo", boom)
    res = CliRunner().invoke(cli.app, ["demo", "--headless"])
    assert res.exit_code == 1 and "port 8091 is in use" in res.output


def test_the_demo_says_to_wait_before_anything_slow(monkeypatch, tmp_path):
    """Claude Code opened before the tools are registered never sees them, so the first line says to wait, before the
    browser download, and "Ready" comes only after the tools are installed."""
    import io

    from rich.console import Console

    import nightskill.lite as lite

    out = io.StringIO()
    seen: dict[str, str] = {}

    class Proc:
        def poll(self):  # noqa: ANN202
            return 0  # ends the demo's loop

        returncode = 0

    monkeypatch.setattr(demo, "check_extras", lambda: None)
    monkeypatch.setattr(demo, "check_port", lambda *a: None)
    monkeypatch.setattr(demo, "home", lambda opts: tmp_path)
    monkeypatch.setattr(lite, "ensure_chromium", lambda console: seen.update(download=out.getvalue()))
    monkeypatch.setattr(demo, "seed_crm", lambda *a: None)
    monkeypatch.setattr(demo, "start_crm", lambda *a: Proc())
    monkeypatch.setattr(demo, "start_daemon", lambda *a: Proc())
    monkeypatch.setattr(demo, "wait_http", lambda *a: None)
    monkeypatch.setattr(demo.time, "sleep", lambda s: None)

    def install(opts, console):  # noqa: ANN001, ANN202
        seen["install"] = out.getvalue()
        return tmp_path, "claude mcp add", True

    monkeypatch.setattr(demo, "install_tools", install)
    with pytest.raises(demo.DemoError):
        demo.run_demo(demo.DemoOptions(), Console(file=out, width=300))
    assert "Start Claude Code only after" in seen["download"]
    assert "Now ask Claude Code" not in seen["install"]
    assert "Ready. Now ask Claude Code" in out.getvalue()


def test_the_demo_says_how_to_try_it_with_an_agent_and_without_one() -> None:
    opts = demo.DemoOptions()
    with_agent, without = ("\n".join(demo.ready(opts, "claude mcp add x [y]", r)) for r in (True, False))
    assert f'claude "{demo.QUESTION}"' in with_agent and "claude mcp add x" not in with_agent
    assert " ".join(demo.TRY) in without and r"claude mcp add x \[y]" in without
    assert all("job save leads" in t and "run leads" in t for t in (with_agent, without))


def test_skills_are_installed_after_claude_code_made_its_folder(tmp_path: Path, monkeypatch) -> None:
    done = []
    monkeypatch.setattr("nightskill.hub.fetch", lambda name, dest_root=None: tmp_path / "admin-panel")
    monkeypatch.setattr("nightskill.generation.install.install",
                        lambda *a, **kw: done.append("skills") or {"installed": [1], "target": "x"})
    monkeypatch.setattr(demo.shutil, "which", lambda name: "/usr/bin/claude")
    monkeypatch.setattr(demo.subprocess, "run", lambda cmd, **kw: done.append(cmd[2]) or subprocess.CompletedProcess(cmd, 0))
    demo.install_tools(demo.DemoOptions(data_dir=tmp_path), demo.Console(quiet=True))
    assert done == ["remove", "add", "skills"]


def test_a_browser_that_does_not_start_stops_with_the_command_that_repairs_it(monkeypatch) -> None:
    from nightskill import lite

    ran = []
    installed = iter([False, True, True])
    monkeypatch.setattr(lite, "chromium_installed", lambda: next(installed))
    monkeypatch.setattr(lite, "chromium_problem", lambda: "")
    monkeypatch.setattr(lite.subprocess, "run", lambda cmd, **kw: ran.append(cmd) or subprocess.CompletedProcess(cmd, 0))
    lite.ensure_chromium(demo.Console(quiet=True))
    assert ran[0][-2:] == ["--no-shell", "chromium"]
    monkeypatch.setattr(lite, "chromium_problem", lambda: "libnss3.so is missing")
    with pytest.raises(lite.LiteError, match="libnss3.so is missing") as err:
        lite.ensure_chromium(demo.Console(quiet=True))
    assert len(ran) == 1 and "install-deps chromium" in err.value.fix


def test_a_bare_container_hears_which_package_it_lacks(monkeypatch) -> None:
    """Playwright's own Node.js needs libatomic, which ubuntu:24.04 and python:3.12-slim do not have."""
    from types import SimpleNamespace

    from nightskill import lite

    said = "node: error while loading shared libraries: libatomic.so.1: cannot open shared object file: No such file or directory"
    monkeypatch.setattr(lite.subprocess, "run", lambda cmd, **kw: SimpleNamespace(returncode=127, stdout="", stderr=said))
    monkeypatch.setattr(lite.os, "geteuid", lambda: 0, raising=False)
    with pytest.raises(lite.LiteError) as err:
        lite.chromium_installed()
    assert "libatomic.so.1 is missing" in str(err.value)
    assert "`apt-get update && apt-get install -y libatomic1 && " in err.value.fix and "install-deps chromium`" in err.value.fix
    monkeypatch.setattr(lite.os, "geteuid", lambda: 1000, raising=False)
    assert lite.system_packages("libatomic1").count("sudo ") == 3  # a container has no sudo, a person has one
