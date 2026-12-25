"""Errors the user can act on: what happened, and what to do about it.

Every message nightskill prints for a failure has the same two parts:

    error  Cannot reach the nightskill API at http://localhost:8000.
    fix    Start it with `docker compose up`, or learn without Docker: nightskill learn URL --lite (or an app's name)

`Problem` carries both. `explain()` turns the exceptions people hit most (no API, no model key, a busy port, a
missing extra, a missing browser) into a Problem, so even an unexpected failure ends with a next step instead
of a traceback. Set NIGHTSKILL_DEBUG=1 to get the traceback as well.
"""

from __future__ import annotations

import errno
import os
import sys
from typing import Any

ISSUES = "https://github.com/melih-unsal/nightskill/issues"

# Modules that only come with an extra: a missing one names the pip command that adds it.
EXTRAS = {
    "langgraph": "server", "langchain": "server", "langchain_core": "server", "langchain_anthropic": "server",
    "langchain_openai": "server", "langchain_google_genai": "server", "sqlalchemy": "server", "psycopg": "server",
    "pgvector": "server", "fastapi": "server", "uvicorn": "server", "redis": "server", "hatchet_sdk": "server",
    "langfuse": "server", "fastembed": "server", "fastmcp": "lite",  # teach --mcp, which opens apps too
    "playwright": "lite", "pgserver": "lite", "pixeltable_pgserver": "lite", "fakeredis": "lite",
    "mss": "sandbox", "cryptography": "sandbox", "django": "demo",
    "uiautomation": "windows", "ApplicationServices": "macos", "Quartz": "macos",
}


class Problem(Exception):
    """A failure with its fix. str() is what happened, so old callers that print it still read well."""

    def __init__(self, what: str, fix: str = "", *, code: int = 1) -> None:
        super().__init__(what)
        self.what = what
        self.fix = fix
        self.code = code

    def __str__(self) -> str:  # what happened only: the fix is printed on its own line
        return self.what


def debug() -> bool:
    return os.environ.get("NIGHTSKILL_DEBUG", "").lower() in ("1", "true", "yes", "on")


def show(console: Any, what: str | BaseException, fix: str = "") -> None:
    """Prints a failure as two lines: what happened, and what to do."""
    if isinstance(what, BaseException):
        p = explain(what)
        what, fix = p.what, fix or p.fix
    from rich.markup import escape  # "nightskill[lite]" is text, not a style

    console.print(f"[red]error[/]  {escape(str(what))}", soft_wrap=True, highlight=False)
    if fix:
        console.print(f"[cyan]fix[/]    {escape(fix)}", soft_wrap=True, highlight=False)


def api_unreachable(url: str) -> Problem:
    return Problem(f"Cannot reach the nightskill API at {url}.",
                   "Start it with `docker compose up`, or learn without Docker: "
                   "nightskill learn URL --lite (or an app's name). If the API runs elsewhere, set NIGHTSKILL_API_URL.", code=2)


def http_problem(status: int, detail: str, path: str = "") -> Problem:
    """An error answer of the nightskill API, with the command that helps for that kind of answer."""
    detail = (detail or "").strip() or f"the API answered {status}"
    if status == 404:
        if "/runs/" in path:
            fix = "`nightskill runs` lists the runs and their ids."
        elif "/apps/" in path:
            fix = "`nightskill apps` lists the apps nightskill knows, `nightskill hub` the ones already learned."
        else:
            fix = "Check the name you typed; `nightskill --help` lists the commands."
    elif status in (401, 403):
        fix = "The API refused the request: check NIGHTSKILL_API_URL points at your own nightskill API."
    elif status == 402 or "budget" in detail.lower():
        fix = "Raise the budget with `nightskill budget RUN USD`, or NIGHTSKILL_GLOBAL_MAX_USD for all runs."
    elif status >= 500:
        fix = ("The API failed on its side: its log says why (`docker compose logs api`, or nightskill.log in the "
               "lite folder). Run with NIGHTSKILL_DEBUG=1 and open an issue if it keeps failing: " + ISSUES)
    else:
        fix = "Correct the request as the message says, then run the command again."
    return Problem(f"{detail} ({status})", fix)


def missing_module(name: str) -> Problem:
    top = (name or "").split(".")[0]
    extra = EXTRAS.get(top)
    if extra:
        return Problem(f"This command needs {top}, which is not installed.",
                       f'pip install "nightskill[{extra}]"')
    return Problem(f"The Python module {top or name} is missing.", f"pip install {top or name}")


def explain(exc: BaseException) -> Problem:
    """What happened and what to do, for any exception."""
    if isinstance(exc, Problem):
        return exc
    name = type(exc).__name__
    text = str(exc).strip()
    first = text.splitlines()[0][:300] if text else ""
    try:
        import httpx

        if isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout)):
            url = ""
            req = getattr(exc, "_request", None)
            if req is not None:
                url = f"{req.url.scheme}://{req.url.host}" + (f":{req.url.port}" if req.url.port else "")
            return Problem(f"Cannot connect to {url or 'a nightskill service'} ({name}).",
                           "Check that it runs (`nightskill doctor` checks every service) and that the address is "
                           "right.", code=2)
        if isinstance(exc, httpx.TimeoutException):
            return Problem(f"A nightskill service did not answer in time ({name}).",
                           "It may be busy or stuck: `nightskill doctor` checks every service. Try again in a minute.")
        if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in (429, 502, 503, 504) \
                and exc.request.url.host.endswith(("github.com", "githubusercontent.com")):
            return Problem(f"{exc.request.url.host} is busy ({exc.response.status_code}).",
                           "This is on GitHub's side. Run the same command again in a minute.")
    except ImportError:  # pragma: no cover - httpx is a core dependency
        pass
    if name == "NoProviderAvailable" or "no model provider" in text.lower():
        return Problem(first or "No model provider is set up.",
                       "Set a model key, for example `export ANTHROPIC_API_KEY=...` (or OPENAI_API_KEY, "
                       "GOOGLE_API_KEY), or run a local model with Ollama. See docs/models.md.")
    if name == "BudgetExceeded":
        return Problem(first or "The budget is spent.",
                       "Raise it with --budget for one run, or NIGHTSKILL_GLOBAL_MAX_USD for all runs together.")
    if isinstance(exc, ModuleNotFoundError):
        return missing_module(exc.name or first)
    if "Executable doesn't exist" in text or "playwright install" in text:
        return Problem("The browser Playwright drives is not installed.", "python -m playwright install chromium")
    if isinstance(exc, PermissionError):
        return Problem(f"No permission: {first}", "Check who owns that file or folder, or pick another one "
                       "with NIGHTSKILL_DATA_DIR / NIGHTSKILL_OUTPUTS_DIR.")
    if isinstance(exc, FileNotFoundError):
        return Problem(first or "A file is missing.", "Check the path. Outputs of an app exist after its first "
                       "run: nightskill learn APP (or nightskill install APP from the hub).")
    if isinstance(exc, OSError) and exc.errno in (errno.EADDRINUSE, getattr(errno, "WSAEADDRINUSE", -1)):
        return Problem(f"A port is already in use: {first}", "Stop what runs there, or pick another port with the "
                       "command's --port option.")
    if isinstance(exc, OSError) and exc.errno == errno.ENOSPC:
        return Problem("The disk is full.", "Free some space (old runs live in the data folder), then try again.")
    return Problem(f"{name}: {first}" if first else name,
                   f"Run again with NIGHTSKILL_DEBUG=1 to see where it failed, and open an issue with that output if "
                   f"it looks like a bug: {ISSUES}")


def run_cli(main: Any, console: Any) -> None:
    """Runs the command line, and turns an uncaught exception into the two line message (and its exit code)."""
    try:
        main()
    except SystemExit:
        raise
    except KeyboardInterrupt:
        console.print("stopped")
        sys.exit(130)
    except Exception as exc:  # noqa: BLE001 - the last place to explain a failure
        if debug():
            raise
        p = explain(exc)
        show(console, p.what, p.fix)
        sys.exit(p.code)
