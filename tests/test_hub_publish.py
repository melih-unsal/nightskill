"""The hub: search it, check a download against its checksum, and share an app as a pull request."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from nightskill import hub
from nightskill.cli import app as cli

ROOT = Path(__file__).resolve().parent.parent


def _copy(app: str, dest: Path) -> Path:
    shutil.copytree(ROOT / "outputs" / app, dest / app, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"),
                    dirs_exist_ok=True)
    return dest / app


def test_search_finds_apps_by_name_typo_task_and_what_they_are() -> None:
    index = json.loads((ROOT / "outputs" / hub.INDEX).read_text())
    assert hub.search("regex", index)[0]["app"]["name"] == "regex101"
    assert hub.search("libreofice writer", index)[0]["app"]["name"] == "libreoffice-writer"
    word = hub.search("word count", index)
    assert {r["app"]["name"] for r in word[:2]} == {"abiword", "libreoffice-writer"}
    assert "abiword_word_count" in word[0]["tools"] + word[1]["tools"]
    assert "libreoffice-calc" in [r["app"]["name"] for r in hub.search("spreadsheet", index)]
    assert hub.search("zzqx nothing", index) == []


def test_every_file_has_a_checksum_in_the_index() -> None:
    index = json.loads((ROOT / "outputs" / hub.INDEX).read_text())
    for e in index["apps"]:
        assert set(e["sha256"]) == set(e["files"])
        f = e["files"][0]
        assert e["sha256"][f] == hub.sha256(ROOT / "outputs" / e["name"] / f)


def test_a_download_that_does_not_match_its_checksum_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    files = ["report.md", "mcp_server/server.py", "mcp_server/tool_specs.json"]
    index = {"apps": [{"name": "todo", "files": files, "sha256": {"report.md": "0" * 64}}]}
    monkeypatch.setattr(hub, "repo_outputs", lambda: None)
    monkeypatch.setattr(hub, "load_index", lambda: index)

    def transport(req: httpx.Request) -> httpx.Response:
        rel = req.url.path.split("/todo/", 1)[1]
        return httpx.Response(200, content=b"changed on the way" if rel == "report.md" else (ROOT / "outputs/todo" / rel).read_bytes())

    real = httpx.Client
    monkeypatch.setattr(hub.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(transport), **kw))
    with pytest.raises(ValueError, match="checksum"):
        hub.fetch("todo", tmp_path)
    index["apps"][0]["sha256"]["report.md"] = __import__("hashlib").sha256(b"changed on the way").hexdigest()
    assert (hub.fetch("todo", tmp_path) / "report.md").read_bytes() == b"changed on the way"
    index["apps"][0]["files"] = ["../escape.txt"]
    with pytest.raises(ValueError, match="outside"):
        hub.fetch("todo", tmp_path)


def test_check_refuses_secrets_missing_parts_and_untested_apps(tmp_path: Path) -> None:
    app = _copy("todo", tmp_path)
    assert hub.check(app) == []
    (app / "mcp_server" / "failures.jsonl").write_text('{"tool": "todo_add"}\n')
    assert "mcp_server/failures.jsonl" not in hub._files(app)  # what happened on one machine stays there
    (app / "notes.txt").write_text("my key sk-ant-api03-" + "x" * 40)
    (app / "session.json").write_text('{"storage_state": {"cookies": []}}')
    problems = hub.check(app)
    assert any("notes.txt holds an Anthropic API key" in p for p in problems)
    assert any("session.json holds a saved browser session" in p for p in problems)
    shutil.rmtree(app / "mcp_server" / "tests")
    assert "mcp_server/tests has no tests" in hub.check(app)
    (app / "report.md").unlink()
    assert hub.check(app) == ["report.md is missing"]


class FakeGitHub:
    """Stands in for `gh` and `git`: records the commands, clones a local copy of the hub."""

    def __init__(self, hub_copy: Path, login: str = "ada") -> None:
        self.hub_copy = hub_copy
        self.login = login
        self.calls: list[list[str]] = []

    def __call__(self, cmd: list[str], cwd: Path | None) -> str:
        self.calls.append(cmd)
        if cmd[:3] == ["gh", "api", "user"]:
            return self.login
        if cmd[:2] == ["git", "clone"]:
            shutil.copytree(self.hub_copy, Path(cmd[-1]))
        if cmd[:3] == ["gh", "api", "repos/melih-unsal/nightskill/pulls"]:
            return "https://github.com/melih-unsal/nightskill/pull/99"
        return ""


def _hub_copy(tmp_path: Path) -> Path:
    repo = tmp_path / "upstream"
    (repo / "config").mkdir(parents=True)
    shutil.copy(ROOT / "config" / "apps.yaml", repo / "config" / "apps.yaml")
    _copy("calculator", repo / "outputs")
    return repo


def test_publish_opens_a_pull_request_from_the_users_fork(tmp_path: Path) -> None:
    gh = FakeGitHub(_hub_copy(tmp_path))
    mine = _copy("todo", tmp_path / "mine")
    res = hub.publish("todo", mine, run=gh, workdir=tmp_path / "work", note="tried on TodoMVC 1.2")
    assert res["url"].endswith("/pull/99") and res["login"] == "ada" and not res["updated"]
    clone = tmp_path / "work" / "hub"
    index = json.loads((clone / "outputs" / hub.INDEX).read_text())
    assert {e["name"] for e in index["apps"]} == {"calculator", "todo"}
    assert (clone / "outputs" / "todo" / "mcp_server" / "server.py").exists()
    # REST calls only: `gh repo fork` and `gh pr create` are refused where only the API is allowed
    assert ["gh", "api", "-X", "POST", "repos/melih-unsal/nightskill/forks", "--silent"] in gh.calls
    assert not any(c[:2] == ["gh", "pr"] or c[:2] == ["gh", "repo"] for c in gh.calls)
    push = next(c for c in gh.calls if c[:2] == ["git", "push"])
    assert push[3] == "https://github.com/ada/nightskill.git" and push[4].startswith("HEAD:hub/todo-")
    pr = next(c for c in gh.calls if c[:3] == ["gh", "api", "repos/melih-unsal/nightskill/pulls"])
    body = next(a for a in pr if a.startswith("body="))
    assert "`todo_add`" in body and "tried on TodoMVC 1.2" in body and "head=ada:hub/todo-" in " ".join(pr)


class RealGit(FakeGitHub):
    """Runs git itself, but for clone and push: what goes into the commit is what git really stages."""

    def __call__(self, cmd: list[str], cwd: Path | None) -> str:
        if cmd[0] == "git" and cmd[1] not in ("clone", "push"):
            self.calls.append(cmd)
            return __import__("subprocess").run(cmd, cwd=cwd, check=True, capture_output=True, text=True).stdout
        return super().__call__(cmd, cwd)


def test_a_new_app_is_in_the_commit_though_the_hub_ignores_outputs(tmp_path: Path) -> None:
    """The hub's .gitignore hides outputs/* but for the apps it lists: `git add -A outputs` left a new app out, and
    the pull request added it to the index only."""
    import subprocess

    upstream = _hub_copy(tmp_path)
    (upstream / ".gitignore").write_text("__pycache__/\noutputs/*\n!outputs/.gitkeep\n!outputs/calculator/\n"
                                         "!outputs/hub.json\n*.log\n")
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com"]
    subprocess.run(["git", "init", "-q", "-b", "main", str(upstream)], check=True)
    subprocess.run(["git", "add", "-A"], cwd=upstream, check=True)
    subprocess.run([*git, "commit", "-q", "-m", "hub"], cwd=upstream, check=True)
    gh = RealGit(upstream)
    mine = _copy("todo", tmp_path / "mine")
    (mine / "mcp_server" / "__pycache__").mkdir(exist_ok=True)
    (mine / "mcp_server" / "__pycache__" / "server.cpython-312.pyc").write_bytes(b"x")
    hub.publish("todo", mine, run=gh, workdir=tmp_path / "work")
    clone = tmp_path / "work" / "hub"
    files = subprocess.run(["git", "show", "--name-only", "--format=", "HEAD"], cwd=clone, check=True,
                           capture_output=True, text=True).stdout.split()
    assert "outputs/todo/mcp_server/server.py" in files and "outputs/todo/report.md" in files
    assert "outputs/hub.json" in files and ".gitignore" in files
    assert not any("__pycache__" in f for f in files)
    lines = (clone / ".gitignore").read_text().splitlines()
    assert lines.index("!outputs/todo/") == lines.index("!outputs/hub.json") + 1 and lines[-1] == "*.log"


def test_the_hubs_owner_publishes_from_a_branch_of_the_hub(tmp_path: Path) -> None:
    """The owner cannot fork their own repository: the branch goes to the hub and the pull request comes from it."""
    gh = FakeGitHub(_hub_copy(tmp_path), login="melih-unsal")
    res = hub.publish("todo", _copy("todo", tmp_path / "mine"), run=gh, workdir=tmp_path / "work")
    assert res["url"].endswith("/pull/99") and res["login"] == "melih-unsal"
    assert not any("forks" in " ".join(c) for c in gh.calls)
    push = next(c for c in gh.calls if c[:2] == ["git", "push"])
    assert push[3] == "https://github.com/melih-unsal/nightskill.git"


def test_publish_refuses_a_folder_with_a_secret_before_any_command(tmp_path: Path) -> None:
    gh = FakeGitHub(_hub_copy(tmp_path))
    mine = _copy("todo", tmp_path / "mine")
    (mine / "report.md").write_text("token ghp_" + "a" * 36)
    with pytest.raises(ValueError, match="GitHub token"):
        hub.publish("todo", mine, run=gh, workdir=tmp_path / "work")
    assert gh.calls == []


def test_the_cli_searches_and_checks_before_publishing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill import config

    res = CliRunner().invoke(cli, ["hub", "search", "word", "count"])
    assert res.exit_code == 0 and "abiword_word_count" in res.output
    res = CliRunner().invoke(cli, ["hub", "search", "zzqx"])
    assert res.exit_code == 1 and "nightskill learn" in res.output
    res = CliRunner().invoke(cli, ["hub"])
    assert res.exit_code == 0 and "learned apps, ready to install" in res.output
    monkeypatch.setattr(config._base_settings(), "outputs_dir", tmp_path / "outputs")  # not the one tests share
    _copy("todo", tmp_path / "outputs")
    res = CliRunner().invoke(cli, ["hub", "publish", "todo", "--dry-run"])
    assert res.exit_code == 0 and "6 verified tools" in res.output and "no secrets found" in res.output
    monkeypatch.setenv("PATH", str(tmp_path))  # no gh here
    res = CliRunner().invoke(cli, ["hub", "publish", "todo", "--yes"])
    assert res.exit_code == 1 and "cli.github.com" in res.output
    res = CliRunner().invoke(cli, ["hub", "publish", "nope"])
    assert res.exit_code == 1 and "nightskill learn nope" in res.output


def test_every_app_in_the_hub_passes_the_publish_check() -> None:
    # A pull request that adds an app to outputs/ runs this in CI: no secrets, every part there, tests included.
    for d in sorted((ROOT / "outputs").iterdir()):
        if (d / "mcp_server" / "tool_specs.json").exists():
            assert hub.check(d) == [], d.name


def test_a_download_waits_when_github_is_busy_and_leaves_no_half_app(tmp_path, monkeypatch):
    real, asked, waited, broken = httpx.Client, [], [], []

    def answer(request):
        if str(request.url).startswith(hub.PAGES):  # the docs site does not have it either
            return httpx.Response(404)
        asked.append(request.url.path)
        if broken and request.url.path.endswith("tool_specs.json"):
            return httpx.Response(404)
        if len(asked) == 1:
            return httpx.Response(429, headers={"retry-after": "7"})
        return httpx.Response(503) if len(asked) == 2 else httpx.Response(
            200, content=(ROOT / "outputs/todo" / request.url.path.split("/todo/", 1)[1]).read_bytes())

    files = ["mcp_server/server.py", "mcp_server/tool_specs.json"]
    monkeypatch.setattr(hub, "repo_outputs", lambda: None)
    monkeypatch.setattr(hub, "entry", lambda name: {"name": name, "files": files})
    monkeypatch.setattr(hub.time, "sleep", waited.append)
    monkeypatch.setattr(hub.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(answer), **kw))
    out = hub.fetch("todo", tmp_path / "one")
    assert waited == [7, 2] and all((out / f).exists() for f in files)
    broken.append(True)
    with pytest.raises(httpx.HTTPStatusError):
        hub.fetch("todo", tmp_path / "two")
    assert not (tmp_path / "two").exists()
