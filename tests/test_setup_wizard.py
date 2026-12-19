"""One command from nothing to tools in a coding agent: init, learn --connect and doctor --fix."""

from __future__ import annotations

import shutil
import stat
from pathlib import Path
from typing import Any

import httpx
import pytest
from typer.testing import CliRunner

from nightskill import cli, lite
from nightskill import setup_wizard as wiz

ROOT = Path(__file__).resolve().parent.parent


def test_set_env_replaces_and_appends_and_keeps_the_rest(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("# keys\nANTHROPIC_API_KEY=\nOTHER=1\n")
    wiz.set_env(env, {"ANTHROPIC_API_KEY": "sk-ant-1", "OLLAMA_BASE_URL": "http://localhost:11434/v1"})
    assert env.read_text() == "# keys\nANTHROPIC_API_KEY=sk-ant-1\nOTHER=1\nOLLAMA_BASE_URL=http://localhost:11434/v1\n"
    assert stat.S_IMODE(env.stat().st_mode) == 0o600
    wiz.set_env(env, {"OTHER": "two words"})
    assert 'OTHER="two words"' in env.read_text()
    assert wiz.read_env(env)["OTHER"] == "two words"


def test_found_keys_looks_in_the_environment_and_the_file(monkeypatch: pytest.MonkeyPatch) -> None:
    for p in wiz.PROVIDERS.values():
        monkeypatch.delenv(p["env"], raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    assert wiz.found_keys({"ANTHROPIC_API_KEY": "y", "GOOGLE_API_KEY": ""}) == {"anthropic": ".env", "openai": "environment"}


def test_a_key_is_checked_by_listing_models() -> None:
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        return httpx.Response(200 if req.headers.get("x-api-key") == "good" else 401, json={})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert wiz.check_key("anthropic", "good", client) == (True, "the key works")
    assert wiz.check_key("anthropic", "bad", client) == (False, "the provider refused the key")
    assert seen[0].url.path == "/v1/models" and seen[0].headers["anthropic-version"]
    openai = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200 if r.headers["authorization"] == "Bearer k" else 401)))
    assert wiz.check_key("openai", "k", openai)[0]


def test_the_first_thing_to_ask_comes_from_the_first_tool() -> None:
    tools = [{"name": "todo_add", "description": "Add a new task to the list by its title. Returns the list."}]
    assert wiz.example_prompt("todo", "Tasks", tools) == "In Tasks, add a new task to the list by its title"
    said = wiz.example_prompt("chat", "Chat (web)", [{"name": "chat_open", "description": "Opens a chat by name."}])
    assert said == "In Chat, open a chat by name"  # what a person would ask, without naming the tools
    assert "Tasks" in wiz.example_prompt("todo", "Tasks", [])


@pytest.fixture
def env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "nightskill.env"
    monkeypatch.setenv("NIGHTSKILL_ENV_FILE", str(path))
    for p in wiz.PROVIDERS.values():
        monkeypatch.delenv(p["env"], raising=False)
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-set")  # the search step has its own tests (test_research.py)
    monkeypatch.setattr(lite, "chromium_installed", lambda: True)
    monkeypatch.setattr(wiz, "ollama_running", lambda *a, **k: False)
    return path


def test_init_checks_the_key_and_saves_it(env_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    checked: list[tuple[str, str]] = []
    monkeypatch.setattr(wiz, "check_key", lambda p, k, client=None: checked.append((p, k)) or (True, "the key works"))
    monkeypatch.setenv("NIGHTSKILL_INIT_KEY", "sk-test-123")
    res = CliRunner().invoke(cli.app, ["init"], input="1\n")
    assert res.exit_code == 0, res.output
    assert checked == [("anthropic", "sk-test-123")]
    assert "ANTHROPIC_API_KEY=sk-test-123" in env_file.read_text()
    assert "sk-test-123" not in res.output  # never printed
    assert "nightskill learn https://your.app --lite --connect" in res.output and "nightskill demo" in res.output


def test_init_refuses_a_bad_key_and_keeps_the_file(env_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(wiz, "check_key", lambda p, k, client=None: (False, "the provider refused the key"))
    monkeypatch.setenv("NIGHTSKILL_INIT_KEY", "nope")
    res = CliRunner().invoke(cli.app, ["init", "--provider", "openai"])
    assert res.exit_code == 1 and "refused the key" in res.output and "platform.openai.com" in res.output
    assert not env_file.exists()


def test_init_with_a_key_already_set_asks_nothing(env_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "set")
    monkeypatch.setattr(wiz, "check_key", lambda *a, **k: pytest.fail("no key to check"))
    res = CliRunner().invoke(cli.app, ["init", "--yes"])
    assert res.exit_code == 0, res.output
    assert "Anthropic (Claude) key found in the environment" in res.output and not env_file.exists()


def test_doctor_fix_creates_what_is_missing(env_file: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill.config import _base_settings

    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path / "d"))
    monkeypatch.setenv("NIGHTSKILL_OUTPUTS_DIR", str(tmp_path / "o"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    _base_settings.cache_clear()
    try:
        res = CliRunner().invoke(cli.app, ["doctor", "--local"])
        assert res.exit_code == 1 and "no   data folder" in res.output and "nightskill doctor --fix" in res.output
        res = CliRunner().invoke(cli.app, ["doctor", "--local", "--fix", "--yes"])
        assert res.exit_code == 0, res.output
        assert (tmp_path / "d").is_dir() and (tmp_path / "o").is_dir() and "fixed" in res.output
        assert "ok   model provider" in res.output and "ok   browser (Chromium)" in res.output
    finally:
        _base_settings.cache_clear()


def test_doctor_and_learn_agree_on_the_model_provider(env_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill.models import router

    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    monkeypatch.setattr(wiz, "ollama_running", lambda *a, **k: True)  # Ollama runs, nightskill is not set up for it
    assert router.get_router(reload=True).enabled_providers() == []
    check = wiz.provider_check()
    assert not check.ok and "not set up to use it" in check.detail and check.fix == "nightskill init --provider ollama"
    with pytest.raises(lite.LiteError) as err:
        lite.run_lite("todo", lite.LiteOptions())
    assert "not set up to use it" in str(err.value) and "nightskill init --provider ollama" in err.value.fix
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    check = wiz.provider_check()
    assert check.ok and "anthropic" in check.detail
    router.get_router(reload=True)


def test_doctor_without_the_docker_stack_packages_checks_this_machine(env_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import sys

    monkeypatch.setitem(sys.modules, "nightskill.sandbox.pool", None)  # pip install "nightskill[demo]": no redis
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    res = CliRunner().invoke(cli.app, ["doctor"])
    assert res.exception is None or isinstance(res.exception, SystemExit), res.output
    assert "skip Docker stack" in " ".join(res.output.split()) and "ok   model provider" in res.output


def test_doctor_says_once_that_no_role_has_a_model(env_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    monkeypatch.delenv("VLLM_BASE_URL", raising=False)
    res = CliRunner().invoke(cli.app, ["providers"])
    out = " ".join(res.output.split())
    assert out.count("no role has a model") == 1 and "explorer" not in out  # not one row per role
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    res = CliRunner().invoke(cli.app, ["providers"])
    assert "explorer" in res.output and "no role has a model" not in res.output


def _outputs(tmp_path: Path) -> Path:
    out = tmp_path / "outputs"
    shutil.copytree(ROOT / "outputs" / "todo", out / "todo", ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    return out


def test_learn_lite_connect_installs_the_skills_and_says_what_to_ask(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = _outputs(tmp_path)
    skills = tmp_path / "skills"
    monkeypatch.setenv("NIGHTSKILL_CLAUDE_SKILLS_DIR", str(skills))
    monkeypatch.setenv("PATH", str(tmp_path))  # no `claude` here: the command is printed
    monkeypatch.setattr(lite, "run_lite", lambda target, opts, console: {
        "status": "done", "app": "todo", "outputs": str(out / "todo"), "verified": ["todo_add"]})
    res = CliRunner().invoke(cli.app, ["learn", "todo", "--lite", "--connect", "claude", "--yes", "--no-browser"])
    assert res.exit_code == 0, res.output
    assert (skills / "todo-add" / "SKILL.md").exists()
    assert "claude mcp add -s user nightskill-todo" in res.output
    assert "Nothing to start" in res.output and "nightskill daemon" not in res.output
    assert "NIGHTSKILL_DATA_DIR=" in res.output  # the tools find the sign-ins from any folder
    assert "def ensure_daemon" in (out / "todo" / "mcp_server" / "ns_runtime.py").read_text()  # an older one is renewed
    assert 'Try it: claude "In Tasks, add a new task' in res.output


def test_learn_connect_waits_for_the_run_and_skips_a_failed_one(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill.config import get_settings

    shutil.copytree(ROOT / "outputs" / "todo", get_settings().outputs_dir / "todo", dirs_exist_ok=True)
    monkeypatch.setenv("NIGHTSKILL_CLAUDE_SKILLS_DIR", str(tmp_path / "skills"))
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr(cli.time, "sleep", lambda s: None)
    status = {"value": "done"}

    def fake(method: str, path: str, **kw: Any) -> Any:
        if method == "POST":
            return {"id": "todo-1", "budget_usd": 0.5}
        return {"run": {"id": "todo-1", "status": status["value"], "cost_usd": 0.2, "budget_usd": 0.5}, "groups": []}

    monkeypatch.setattr(cli, "_req", fake)
    res = CliRunner().invoke(cli.app, ["learn", "todo", "--detach", "--connect", "claude", "--yes", "--no-browser"])
    assert res.exit_code == 0, res.output  # --connect follows the run even with --detach
    assert (tmp_path / "skills" / "todo-list" / "SKILL.md").exists() and "Try it" in res.output
    status["value"] = "failed"
    shutil.rmtree(tmp_path / "skills")
    res = CliRunner().invoke(cli.app, ["learn", "todo", "--connect", "claude", "--yes", "--no-browser"])
    assert not (tmp_path / "skills").exists() and "Try it" not in res.output


def test_connect_rejects_an_unknown_agent() -> None:
    res = CliRunner().invoke(cli.app, ["learn", "todo", "--lite", "--connect", "vim"])
    assert res.exit_code == 2 and "unknown agent 'vim'" in res.output
