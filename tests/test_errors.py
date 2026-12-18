"""Every failure the command line prints says what happened and what to do."""

from __future__ import annotations

import errno
import io

import httpx
import pytest
from rich.console import Console
from typer.testing import CliRunner

from nightskill import errors
from nightskill.cli import app as cli


def _printed(fn) -> str:  # noqa: ANN001
    buf = io.StringIO()
    fn(Console(file=buf, width=200, color_system=None))
    return buf.getvalue()


def test_a_problem_prints_as_two_lines_what_and_fix() -> None:
    out = _printed(lambda c: errors.show(c, "the port is busy", "pick another one with --port"))
    assert out.splitlines() == ["error  the port is busy", "fix    pick another one with --port"]
    p = errors.Problem("what", "fix", code=3)
    assert str(p) == "what" and p.fix == "fix" and p.code == 3


@pytest.mark.parametrize(("exc", "what", "fix"), [
    (ModuleNotFoundError("No module named 'playwright'", name="playwright"), "playwright", 'nightskill[lite]'),
    (ModuleNotFoundError("No module named 'langgraph'", name="langgraph"), "langgraph", 'nightskill[server]'),
    (OSError(errno.EADDRINUSE, "Address already in use"), "port", "--port"),
    (OSError(errno.ENOSPC, "No space left on device"), "disk is full", "Free some space"),
    (FileNotFoundError("outputs/x/skills"), "outputs/x/skills", "nightskill learn"),
    (RuntimeError("Executable doesn't exist at /root/.cache/ms-playwright/chromium"), "browser", "playwright install"),
    (ValueError("strange"), "ValueError: strange", "NIGHTSKILL_DEBUG=1"),
])
def test_common_failures_are_explained_with_a_next_step(exc: BaseException, what: str, fix: str) -> None:
    p = errors.explain(exc)
    assert what in p.what and fix in p.fix


def test_an_unreachable_service_and_a_missing_model_key_name_the_fix() -> None:
    req = httpx.Request("GET", "http://localhost:8000/api/runs")
    p = errors.explain(httpx.ConnectError("refused", request=req))
    assert "localhost:8000" in p.what and "nightskill doctor" in p.fix and p.code == 2

    class NoProviderAvailable(Exception):
        pass

    assert "ANTHROPIC_API_KEY" in errors.explain(NoProviderAvailable("no provider for SMALL")).fix


@pytest.mark.parametrize(("status", "path", "fix"), [
    (404, "/api/runs/x", "nightskill runs"),
    (404, "/api/apps/x/skills", "nightskill apps"),
    (500, "/api/runs", "docker compose logs api"),
    (400, "/api/runs", "Correct the request"),
])
def test_api_answers_get_the_command_that_helps(status: int, path: str, fix: str) -> None:
    p = errors.http_problem(status, "nope", path)
    assert p.what == f"nope ({status})" and fix in p.fix


def test_the_cli_says_how_to_start_the_api_when_it_is_down(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NIGHTSKILL_API_URL", "http://127.0.0.1:9")  # nothing listens on the discard port
    res = CliRunner().invoke(cli, ["runs"])
    assert res.exit_code == 2
    assert "error  Cannot reach the nightskill API at http://127.0.0.1:9" in res.output
    assert "fix" in res.output and "--lite" in res.output and "Traceback" not in res.output


def test_the_cli_turns_an_api_error_into_what_and_fix(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake(method: str, url: str, **kw: object) -> httpx.Response:
        return httpx.Response(404, json={"detail": "run nope not found"}, request=httpx.Request(method, url))

    monkeypatch.setattr(httpx, "request", fake)
    res = CliRunner().invoke(cli, ["status", "nope"])
    assert res.exit_code == 1
    assert "error  run nope not found (404)" in res.output and "nightskill runs" in res.output


def test_an_unknown_agent_and_a_missing_server_say_what_to_do(tmp_path, monkeypatch) -> None:  # noqa: ANN001
    res = CliRunner().invoke(cli, ["install-skills", "calculator", "--agent", "vim"])
    assert res.exit_code == 2 and "unknown agent 'vim'" in res.output and "claude" in res.output
    res = CliRunner().invoke(cli, ["test", "no-such-app"])
    assert res.exit_code == 1 and "nightskill learn no-such-app" in res.output


def test_an_unexpected_exception_ends_with_a_fix_not_a_traceback(monkeypatch: pytest.MonkeyPatch) -> None:
    buf = io.StringIO()
    console = Console(file=buf, width=200, color_system=None)

    def boom() -> None:
        raise ModuleNotFoundError("No module named 'fakeredis'", name="fakeredis")

    monkeypatch.delenv("NIGHTSKILL_DEBUG", raising=False)
    with pytest.raises(SystemExit) as done:
        errors.run_cli(boom, console)
    assert done.value.code == 1
    assert "fakeredis" in buf.getvalue() and 'pip install "nightskill[lite]"' in buf.getvalue()
    monkeypatch.setenv("NIGHTSKILL_DEBUG", "1")
    with pytest.raises(ModuleNotFoundError):
        errors.run_cli(boom, console)
