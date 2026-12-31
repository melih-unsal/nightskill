"""Testing generated tools.

1. The generated pytest file runs against a fresh sandbox slot (subprocess,
   JUnit XML parsed per test): this is what marks a tool verified.
2. Optional end-to-end test with the `claude` CLI, headless, with the generated
   MCP server configured. Skipped cleanly when `claude` is not installed.
"""

from __future__ import annotations

import asyncio
import json
import re
import os
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from nightskill.log import get_logger

log = get_logger(__name__)



def _plain(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9.]+", text.lower().replace(",", ""))).strip(" .")


def answer_matches(expect: str, answer: str) -> bool:
    """Whether the agent's answer holds the expected value, however it formats it ("New (3)" or "New: 3")."""
    want = _plain(expect)
    return bool(want) and f" {want} " in f" {_plain(answer).replace('. ', ' ')} "


def effects_file(server_dir: Path) -> Path:
    return server_dir / "tests" / "effects.jsonl"


def removed_rows(server_dir: Path) -> dict[str, str]:
    """Tools whose test saw rows disappear from the screen, with what was removed, read once: the file is gone after."""
    path = effects_file(server_dir)
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("tool"):
            out.setdefault(e["tool"], f"its test saw {e.get('removed', 1)} row(s) disappear, e.g. {str(e.get('example', ''))[:120]}")
    path.unlink()
    return out


def trace_file(server_dir: Path) -> Path:
    return server_dir / "tests" / "trace.jsonl"


def step_traces(server_dir: Path) -> dict[str, list[dict[str, Any]]]:
    """What each tool call of the tests did, step by step (written by ns_runtime), by test name, read once: the
    file is gone after, so a later round reads only its own calls. {} when no test wrote one."""
    path = trace_file(server_dir)
    out: dict[str, list[dict[str, Any]]] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict) and e.get("test"):
            out.setdefault(str(e["test"]), []).append(e)
    path.unlink(missing_ok=True)
    return out


def time_for(server_dir: Path, only: list[str] | None = None) -> float:
    """How long the tests of these tools may take: GIMP's 135 tools need far more than the 15 minutes of a small app."""
    try:
        n = len(only) if only else len(json.loads((server_dir / "tool_specs.json").read_text()))
    except (OSError, ValueError):
        n = 0
    return max(900.0, 90.0 * n)


async def run_pytest(server_dir: Path, sandbox_url: str, timeout: float | None = None,
                     on_test: Callable[[str], Awaitable[None]] | None = None,
                     only: list[str] | None = None, after: dict[str, Any] | None = None) -> dict[str, dict[str, Any]]:
    """Returns {test_name: {"passed": bool, "message": str}}. `on_test(name)` is awaited when a test starts.
    `only` runs just the tests of these tools (after a fix, the others need not run again). `after` is what each test does
    with the app before it starts (generation/other_screens.py)."""
    from nightskill.generation.pytest_progress import MARKER

    timeout = timeout or time_for(server_dir, only)
    tests = server_dir / "tests"
    with tempfile.TemporaryDirectory() as tmp:
        junit = Path(tmp) / "junit.xml"
        env = {**os.environ, "NIGHTSKILL_SANDBOX_URL": sandbox_url, "PYTHONDONTWRITEBYTECODE": "1",
               "PYTHONUNBUFFERED": "1", "NIGHTSKILL_DIRECT": "0",  # the tests are about the screen, which every tool can go back to
               "NIGHTSKILL_EFFECTS_FILE": str(effects_file(server_dir)),
               "NIGHTSKILL_TRACE_FILE": str(trace_file(server_dir)),
               "NIGHTSKILL_TEST_AFTER": json.dumps(after) if after else ""}
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "nightskill.generation.pytest_progress",
            f"--junitxml={junit}", str(tests), *(["-k", " or ".join(f"test_{n}_{i}" for n in only for i in (1, 2))] if only else []),
            cwd=str(tests), env=env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
        )
        lines: list[str] = []

        async def read() -> None:
            assert proc.stdout is not None
            async for raw in proc.stdout:
                line = raw.decode(errors="ignore")
                if line.startswith(MARKER):
                    if on_test is not None:
                        try:
                            await on_test(line[len(MARKER):].strip())
                        except Exception as exc:  # noqa: BLE001  (a progress label never fails the tests)
                            log.warning("on_test_failed", error=str(exc))
                    continue
                lines.append(line)
            await proc.wait()

        try:
            await asyncio.wait_for(read(), timeout=timeout)
        except TimeoutError:
            proc.kill()
            return {"__timeout__": {"passed": False, "message": f"pytest timed out after {timeout}s"}}
        out = "".join(lines).encode()
        log.info("generated_tests_ran", returncode=proc.returncode, tail=out.decode(errors="ignore")[-600:])
        if not junit.exists():
            return {"__error__": {"passed": False, "message": out.decode(errors="ignore")[-1500:]}}
        results: dict[str, dict[str, Any]] = {}
        for case in ET.parse(junit).getroot().iter("testcase"):
            name = case.get("name", "")
            failure = case.find("failure")
            error = case.find("error")
            bad = failure if failure is not None else error
            results[name] = {
                "passed": bad is None and case.find("skipped") is None,
                "message": (bad.get("message") or bad.text or "")[:6000] if bad is not None else "",
            }
        return results


def e2e_case(app_name: str, spec: Any) -> tuple[str, str]:
    """The headless Claude task for one verified tool and the text its answer must contain."""
    from nightskill.generation.specs import ToolSpec, test_args

    t = spec if isinstance(spec, ToolSpec) else ToolSpec.model_validate(spec)
    case = t.tests[0]
    expect = case.expect_equals or case.expect_contains or ""
    task = (f"Use the nightskill-{app_name} MCP tools to do this: {t.description} "
            f"Arguments: {json.dumps(test_args(t, case))}. Reply with the result only.")
    return task, expect


async def claude_e2e(app_name: str, server_dir: Path, sandbox_url: str, task: str, expect: str,
                     timeout: float = 240, max_budget_usd: float = 0.15) -> dict[str, Any]:
    """Run `claude -p` headless with the generated server and check the answer."""
    from nightskill.config import get_settings

    if not get_settings().claude_e2e:
        return {"status": "skipped", "reason": "turned off (NIGHTSKILL_CLAUDE_E2E=false)"}
    claude = shutil.which("claude")
    if not claude:
        return {"status": "skipped", "reason": "the `claude` CLI is not installed on this machine"}
    server_name = f"nightskill-{app_name}"
    # A check of the tools, not a user: no policy stops it and nothing goes to the audit log.
    server_env = {"NIGHTSKILL_SANDBOX_URL": sandbox_url, "NIGHTSKILL_POLICY": "off"}
    cfg = {"mcpServers": {server_name: {
        "command": sys.executable, "args": [str(server_dir / "server.py")], "env": server_env,
    }}}
    with tempfile.TemporaryDirectory() as tmp:
        cfg_path = Path(tmp) / "mcp.json"
        cfg_path.write_text(json.dumps(cfg))
        cmd = [
            claude, "-p", task, "--mcp-config", str(cfg_path), "--strict-mcp-config",
            "--allowedTools", f"mcp__{server_name}__*", "--output-format", "json", "--model", "haiku",
            "--max-budget-usd", str(max_budget_usd),
        ]
        env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY",)}  # use the CLI's own login
        proc = await asyncio.create_subprocess_exec(*cmd, cwd=tmp, env=env, stdout=asyncio.subprocess.PIPE,
                                                    stderr=asyncio.subprocess.PIPE)
        try:
            out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except TimeoutError:
            proc.kill()
            return {"status": "failed", "reason": f"claude timed out after {timeout}s", "task": task}
    text = out.decode(errors="ignore")
    try:
        data = json.loads(text)
        if isinstance(data, list):  # "verbose" is on in Claude Code: every message, the result last
            data = data[-1] if data else {}
        answer = str(data.get("result", ""))
        cost = data.get("total_cost_usd")
    except json.JSONDecodeError:
        answer, cost = text[-2000:], None
    ok = proc.returncode == 0 and answer_matches(expect, answer)
    return {
        "status": "passed" if ok else "failed",
        "task": task,
        "expected": expect,
        "answer": answer[:1000],
        "claude_cost_usd": cost,
        "reason": "" if ok else (err.decode(errors="ignore")[-500:] or "expected value not found in the answer"),
    }
