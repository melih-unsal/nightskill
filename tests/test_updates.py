"""After `pip install -U nightskill`, the apps learned before it get its runtime without any step of yours."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

import nightskill
from nightskill import cli
from nightskill.generation import install
from nightskill.runtime import ns_runtime as rt

OLD = '"""nightskill runtime for generated MCP servers."""\n\ndef run_tool(*a):\n    return "old"\n'


def learned(root: Path, app: str = "chat", runtime: str = OLD) -> Path:
    d = root / "outputs" / app / "mcp_server"
    d.mkdir(parents=True)
    (d / "ns_runtime.py").write_text(runtime)
    (d / "tool_specs.json").write_text("{}")
    (d / "server.py").write_text("import ns_runtime as rt\nprint(rt.VERSION, rt.run_tool.__module__, rt.HERE)\n")
    return d


@pytest.fixture()
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.delenv("NIGHTSKILL_AUTO_UPDATE")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    (tmp_path / "home" / ".codex").mkdir(parents=True)
    return tmp_path / "home"


def test_the_runtime_has_the_version_of_the_package() -> None:
    assert rt.VERSION == nightskill.__version__


def test_any_command_updates_the_apps_your_agents_use(home: Path, tmp_path: Path) -> None:
    new = install.RUNTIME.read_text()
    one, two, other = learned(tmp_path / "a b"), learned(tmp_path / "ş", "mail"), tmp_path / "x" / "mcp_server"
    other.mkdir(parents=True)
    (other / "ns_runtime.py").write_text("someone else's")
    (home / ".claude.json").write_text(json.dumps({"mcpServers": {
        "nightskill-chat": {"command": "python", "args": [str(one / "server.py")]},
        "other": {"command": "python", "args": [str(other / "server.py")]}}}))
    (home / ".codex" / "config.toml").write_text(f'[mcp_servers.nightskill-mail]\nargs = ["{(two / "server.py").as_posix()}"]\n')
    r = CliRunner().invoke(cli.app, ["version"])
    assert r.stdout.strip() == nightskill.__version__ and "Updated the tools of chat, mail" in r.stderr
    assert (one / "ns_runtime.py").read_text() == (two / "ns_runtime.py").read_text() == new
    assert (other / "ns_runtime.py").read_text() == "someone else's"
    assert "Updated" not in CliRunner().invoke(cli.app, ["version"]).output  # once


def test_a_server_renews_itself_when_it_starts(home: Path, tmp_path: Path) -> None:
    older = install.RUNTIME.read_text().replace(f'VERSION = "{rt.VERSION}"', 'VERSION = "0.8.8"', 1)
    newer_package = tmp_path / "site"
    (newer_package / "nightskill" / "runtime").mkdir(parents=True)
    (newer_package / "nightskill" / "__init__.py").write_text("")
    (newer_package / "nightskill" / "runtime" / "ns_runtime.py").write_text(
        older.replace('VERSION = "0.8.8"', 'VERSION = "0.8.10"', 1))
    d = learned(tmp_path, runtime=older)

    def start(**env: str) -> str:
        return subprocess.run([sys.executable, str(d / "server.py")], capture_output=True, text=True, check=True, cwd=tmp_path,
                              env={**os.environ, "PYTHONPATH": str(newer_package), **env}).stdout.strip()

    assert start(NIGHTSKILL_AUTO_UPDATE="0").startswith("0.8.8 ")
    assert start() == f"0.8.10 ns_runtime {d}"  # this session already, not the next one
    assert 'VERSION = "0.8.10"' in (d / "ns_runtime.py").read_text()
    assert not list(d.glob(".ns_runtime*"))


def test_what_is_never_replaced(home: Path, tmp_path: Path) -> None:
    newer = 'VERSION = "99.0"\n'
    d = learned(tmp_path, runtime=newer)
    assert not install.refresh_runtime(d.parent) and (d / "ns_runtime.py").read_text() == newer

    hub = learned(tmp_path / "checkout")
    (hub.parent.parent / "hub.json").write_text('{"apps": [{"name": "chat"}]}')
    mine = learned(tmp_path / "checkout", "mine")
    assert not install.refresh_runtime(hub.parent) and (hub / "ns_runtime.py").read_text() == OLD
    assert install.refresh_runtime(mine.parent)
