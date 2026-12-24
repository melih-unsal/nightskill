"""The parts of "one command from nothing to tools in your coding agent":

    nightskill init                                   pick a model provider, check the key, get the browser
    nightskill learn https://app --lite --connect claude
                                                      learn, test, copy the skills and register the MCP server
    nightskill doctor --fix                           repair what is missing (browser, folders, .env, models)

Nothing here sends a key anywhere but to its own provider, and only to list its models (a free call) to check
that the key works. Keys go into the .env file nightskill reads (readable by you only), never into a log.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
from pathlib import Path
from typing import Any, Callable

import httpx

# provider -> (key variable, models endpoint, how the key is sent)
PROVIDERS: dict[str, dict[str, str]] = {
    "anthropic": {"label": "Anthropic (Claude)", "env": "ANTHROPIC_API_KEY", "url": "https://api.anthropic.com/v1/models",
                  "header": "x-api-key", "where": "https://console.anthropic.com/settings/keys"},
    "openai": {"label": "OpenAI", "env": "OPENAI_API_KEY", "url": "https://api.openai.com/v1/models",
               "header": "Authorization", "where": "https://platform.openai.com/api-keys"},
    "google": {"label": "Google (Gemini)", "env": "GOOGLE_API_KEY",
               "url": "https://generativelanguage.googleapis.com/v1beta/models", "header": "x-goog-api-key",
               "where": "https://aistudio.google.com/apikey"},
}
OLLAMA_URL = "http://localhost:11434"


def env_file() -> Path:
    """The .env file nightskill reads: NIGHTSKILL_ENV_FILE, else .env in the checkout or the current folder."""
    from nightskill.config import ROOT

    return Path(os.environ.get("NIGHTSKILL_ENV_FILE", ROOT / ".env"))


def read_env(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    from dotenv import dotenv_values

    return {k: v for k, v in dotenv_values(path, interpolate=False).items() if v is not None}


def set_env(path: Path, values: dict[str, str]) -> Path:
    """Sets `values` in the .env file: a line that sets one of them is replaced, the rest is kept. The file is made
    readable by its owner only, since it holds keys."""
    lines = path.read_text().splitlines() if path.exists() else []
    left = dict(values)
    out = []
    for line in lines:
        m = re.match(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=", line)
        if m and m.group(1) in left:
            out.append(f"{m.group(1)}={_quote(left.pop(m.group(1)))}")
        else:
            out.append(line)
    out += [f"{k}={_quote(v)}" for k, v in left.items()]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out) + "\n")
    path.chmod(stat.S_IRUSR | stat.S_IWUSR)
    return path


def _quote(value: str) -> str:
    return value if re.fullmatch(r"[A-Za-z0-9_\-./:@+=,]*", value) else '"' + value.replace('"', '\\"') + '"'


def found_keys(file_values: dict[str, str] | None = None) -> dict[str, str]:
    """provider -> where its key was found ("environment" or ".env")."""
    file_values = file_values or {}
    out = {}
    for name, p in PROVIDERS.items():
        if os.environ.get(p["env"]):
            out[name] = "environment"
        elif file_values.get(p["env"]):
            out[name] = ".env"
    return out


def found_search_keys(file_values: dict[str, str] | None = None) -> dict[str, str]:
    """search provider -> where its key was found ("environment" or ".env")."""
    from nightskill.search import PROVIDERS as SEARCH

    file_values = file_values or {}
    out = {}
    for name, p in SEARCH.items():
        for var in p["env"]:
            if os.environ.get(var):
                out[name] = "environment"
                break
            if file_values.get(var):
                out[name] = ".env"
                break
    return out


def ollama_running(url: str = OLLAMA_URL, client: httpx.Client | None = None) -> bool:
    try:
        c = client or httpx.Client(timeout=2)
        return c.get(f"{url}/api/tags").status_code == 200
    except httpx.HTTPError:
        return False


def check_key(provider: str, key: str, client: httpx.Client | None = None) -> tuple[bool, str]:
    """Whether the key works, by listing the provider's models (free). (ok, what the provider said)."""
    p = PROVIDERS[provider]
    value = f"Bearer {key}" if p["header"] == "Authorization" else key
    headers = {p["header"]: value}
    if provider == "anthropic":
        headers["anthropic-version"] = "2023-06-01"
    try:
        c = client or httpx.Client(timeout=15)
        r = c.get(p["url"], headers=headers)
    except httpx.HTTPError as exc:
        return False, f"could not reach {httpx.URL(p['url']).host} ({type(exc).__name__})"
    if r.status_code == 200:
        return True, "the key works"
    if r.status_code in (401, 403):
        return False, "the provider refused the key"
    return False, f"the provider answered {r.status_code}"


def agents_installed() -> list[str]:
    from nightskill.generation.install import AGENTS, agent_path

    return [a for a in AGENTS if agent_path(a, "home").exists()]


def example_prompt(app: str, title: str, tools: list[dict[str, Any]]) -> str:
    """A first thing to ask the coding agent, from the app's first tool: shows the tools are there."""
    title = re.sub(r"\s*\(.*\)$", "", title)
    if not tools:
        return f"What can you do in {title} with the nightskill-{app} tools?"
    first = (tools[0].get("description") or tools[0].get("name") or "").split(". ")[0].rstrip(".")
    verb, _, rest = first.partition(" ")
    if verb.endswith("s") and not verb.endswith("ss"):  # "Opens a chat" -> "open a chat", "Searches" -> "search"
        verb = verb[:-2] if verb.endswith(("sses", "shes", "ches", "xes")) else verb[:-1]
    return f"In {title}, {verb[:1].lower()}{verb[1:]} {rest}".strip()


# doctor --fix -------------------------------------------------------------------------------------------


class Check:
    """One thing doctor looks at: ok, or a problem with its fix (and maybe a function that applies it)."""

    def __init__(self, name: str, ok: bool, detail: str = "", fix: str = "",
                 apply: Callable[[], str] | None = None) -> None:
        self.name, self.ok, self.detail, self.fix, self.apply = name, ok, detail, fix, apply


def provider_check() -> Check:
    """Whether a run can call a model: the same test `nightskill learn` makes before it starts (the providers the
    router enables), so doctor never says ok to a setup that learn then refuses."""
    try:
        from nightskill.models.router import get_router

        enabled = get_router(reload=True).enabled_providers()
    except Exception as exc:  # noqa: BLE001 - a broken models.yaml is a finding, not a crash
        return Check("model provider", False, f"the model settings cannot be read: {exc}"[:200], "run `nightskill init`")
    if enabled:
        return Check("model provider", True, ", ".join(enabled))
    if ollama_running():
        return Check("model provider", False, "Ollama runs here, but nightskill is not set up to use it",
                     "nightskill init --provider ollama")
    return Check("model provider", False, "none found",
                 "run `nightskill init` to set a key (ANTHROPIC_API_KEY, OPENAI_API_KEY or GOOGLE_API_KEY), or start "
                 "Ollama and run `nightskill init --provider ollama`")


def local_checks() -> list[Check]:
    """What a run on this machine needs, whatever the mode: a model, folders, the browser, the .env file."""
    from nightskill.config import ROOT, get_settings

    s = get_settings()
    checks: list[Check] = [provider_check()]
    for label, folder in (("data folder", Path(s.data_dir)), ("outputs folder", Path(s.outputs_dir))):
        ok = folder.is_dir() and os.access(folder, os.W_OK)
        checks.append(Check(label, ok, str(folder), f"create it: mkdir -p {folder}",
                            (lambda f=folder: (f.mkdir(parents=True, exist_ok=True), f"created {f}")[1])))
    example = ROOT / ".env.example"
    if example.exists() and not env_file().exists():
        checks.append(Check(".env file", False, f"{env_file()} does not exist", f"cp {example} {env_file()}",
                            lambda: (shutil.copy(example, env_file()), env_file().chmod(0o600),
                                     f"copied {example.name} to {env_file()}")[2]))
    checks.append(_browser_check())
    from nightskill import java_bridge as J

    if version := J.old():
        checks.append(Check("Java apps", False, f"{J.PACKAGES[0]} {version} {J.WHY}",
                            f"install version {'.'.join(map(str, J.FIXED))} of it (Ubuntu's package, with sudo apt-get)"
                            if J.can_update() else "this system has no newer version of it: a newer release of it does",
                            J.update if J.can_update() else None))
    try:
        from nightskill.models.router import get_router

        for problem in get_router().local_model_problems():
            model = re.search(r"ollama pull (\S+)", problem)
            run = (lambda m=model.group(1): _run(["ollama", "pull", m])) if model and shutil.which("ollama") else None
            checks.append(Check("local model", False, problem.split(":")[1].strip() if ":" in problem else problem,
                                problem.rsplit(": ", 1)[-1], run))
    except Exception:  # noqa: BLE001 - doctor reports, it never fails on a check
        pass
    return checks


def _browser_check() -> Check:
    try:
        from nightskill.lite import chromium_installed, ensure_chromium
    except ImportError:  # pragma: no cover - lite has no import time dependencies
        return Check("browser", False, "", 'pip install "nightskill[lite]"')
    try:
        ok = chromium_installed()
    except Exception:  # noqa: BLE001 - Playwright missing (a LiteError) or broken
        return Check("browser (Playwright)", False, "Playwright is not installed", 'pip install "nightskill[lite]"')

    def install() -> str:
        from rich.console import Console

        ensure_chromium(Console())
        return "installed Chromium for Playwright"

    return Check("browser (Chromium)", ok, "installed" if ok else "missing", "python -m playwright install chromium",
                 install)


def _run(cmd: list[str]) -> str:
    import subprocess

    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError((done.stderr or done.stdout).strip()[-300:] or f"{cmd[0]} failed")
    return " ".join(cmd) + ": done"
