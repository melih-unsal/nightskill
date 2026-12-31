"""Settings and YAML config loading.

All runtime knobs come from environment variables (optionally from a `.env`
file) with the `NIGHTSKILL_` prefix. Model routing lives in
`config/models.yaml`, target apps in `config/apps.yaml`. Values edited in the
Settings page of the UI are stored in `<data_dir>/settings_overrides.yaml` and
applied on top.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_SOURCE = Path(__file__).resolve().parent.parent
# A checkout (or an image that copies it) keeps config/ and data/ next to the package. Installed from PyPI the
# package sits in site-packages: then config/, data/ and .env are read from the folder nightskill runs in.
INSTALLED = _SOURCE.name in ("site-packages", "dist-packages")
ROOT = Path.cwd() if INSTALLED else _SOURCE


def _default_config_dir() -> Path:
    """config/ of the checkout or of the folder nightskill runs in, else the copy shipped in the wheel."""
    here = ROOT / "config"
    bundled = Path(__file__).resolve().parent / "_config"
    if not (here / "models.yaml").exists() and (bundled / "models.yaml").exists():
        return bundled
    return here


def _load_dotenv() -> None:
    env_file = Path(os.environ.get("NIGHTSKILL_ENV_FILE", ROOT / ".env"))
    if env_file.exists():
        # interpolate=True lets a .env line reference a shell variable, for
        # example ANTHROPIC_API_KEY=${MY_PROJECT_KEY}, so secrets stay out of files.
        load_dotenv(env_file, override=False, interpolate=True)


_load_dotenv()


def _alias(name: str, default: Any) -> Any:
    """Accept both NAME and NIGHTSKILL_NAME (the spec names some vars without prefix)."""
    return Field(default, validation_alias=AliasChoices(name, f"NIGHTSKILL_{name}", name.lower()))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="NIGHTSKILL_", extra="ignore", populate_by_name=True)

    # Infrastructure. Defaults target the ports docker compose exposes on the host.
    database_url: str = "postgresql+psycopg://nightskill:nightskill@localhost:5439/nightskill"
    redis_url: str = "redis://:nightskill@localhost:6380/0"
    queue_backend: str = "hatchet"  # hatchet | celery | inline
    data_dir: Path = ROOT / "data"
    outputs_dir: Path = ROOT / "outputs"
    config_dir: Path = _default_config_dir()
    # Lite mode (`nightskill learn URL --lite`, nightskill/lite.py): one process, embedded Postgres,
    # in-memory Redis, inline queue, a local browser slot. Set by the launcher, not by hand.
    lite: bool = False
    log_file: str = ""  # write the JSON logs here instead of stdout (lite mode keeps the terminal for progress)

    # Public URLs printed in logs and used by the UI and CLI.
    api_url: str = "http://localhost:8000"
    ui_url: str = "http://localhost:5173"
    grafana_url: str = "http://localhost:3001"
    public_host: str = "localhost"

    # Sandbox desktop pool.
    sandbox_host: str = "localhost"
    desktop_slots: int = 2
    sandbox_api_base_port: int = 7000
    sandbox_vnc_base_port: int = 6080
    sandbox_screen: str = "1280x800"
    # Extra slots served by `nightskill daemon` on Windows or macOS machines (or more Linux hosts):
    # comma separated name=url pairs, e.g. "win1=http://host.docker.internal:7101".
    # Each daemon reports its platform; apps go to a slot of their own platform.
    extra_slots: str = ""
    daemon_token: str = ""  # sent as X-Nightskill-Token when set

    # Agents.
    max_parallel_agents: int = 2
    max_steps_per_group: int = 40
    action_delay_s: float = 0.6
    max_replans: int = 2
    # Before a run clicks anything: read about the app on the web and look at its first screen (agents/research.py).
    research: bool = True
    # Before exploring a whole app: open every menu once and list it, with a look at the main window (agents/survey.py).
    survey: bool = True
    # ... then open the form behind every row of its trees, lists and tables (Edit, Properties) and try each field, in a
    # throwaway copy: each form becomes one tool without a model call (agents/forms.py).
    forms: bool = True

    # Cost control.
    max_run_usd: float = 0.50
    global_max_usd: float = 4.50  # hard stop over all runs ever recorded in the database
    # Access agent (agents/access.py): gets a web app past certificate errors, bot checks and overlays.
    access_max_usd: float = 0.03  # model spend per page it handles
    # CAPTCHA solver (agents/captcha.py): a vision model reads text CAPTCHAs, picks the tiles of image puzzles
    # and ticks "I am not a robot" boxes, so a check on the page does not stop a run.
    captcha_solver: str = "full"  # full | checkbox (only tick boxes) | off
    captcha_max_attempts: int = 3  # tries for one CAPTCHA (a new picture after a wrong answer is a new try)
    captcha_max_usd: float = 0.10  # model spend for one page's CAPTCHAs
    captcha_deny: str = ""  # comma separated host suffixes where CAPTCHAs are never solved (bank.example,.gov)
    # Saved browser sessions (nightskill/sessions.py): a site's logins exported from your Chrome start the sandbox
    # browser there as you. On by default; off on the Settings page or with NIGHTSKILL_BROWSER_SESSIONS=false.
    browser_sessions: bool = True
    # The browser's mouse moves and clicks the way a person's does (drivers/human_mouse.py): curved paths, Fitts's
    # law timing, a spot on the button rather than its center, a held press. auto: only where it matters (a site
    # with a bot detection script, a CAPTCHA, a saved login), direct and faster elsewhere. always | off.
    human_mouse: str = "auto"
    # Log in to an app whose first page asks for it (agents/login.py): with the login saved for the site on the
    # Settings page, or asking you for it and for a 2FA code. Off: runs explore such an app logged out.
    site_login: bool = True

    # Memory.
    l0_min_occurrences: int = _alias("L0_MIN_OCCURRENCES", 3)
    l0_min_confidence: float = _alias("L0_MIN_CONFIDENCE", 0.8)
    l0_auto_approve_confidence: float = _alias("L0_AUTO_APPROVE_CONFIDENCE", 0.93)
    l0_max_tokens: int = _alias("L0_MAX_TOKENS", 600)
    l1_max_tokens: int = _alias("L1_MAX_TOKENS", 1200)
    l2_batch_size: int = 80  # L3 rows per consolidation call: bigger batches mean fewer, cheaper calls
    embedding_provider: str = "local"  # local | voyage | hash
    embedding_model: str = "Qwen/Qwen3-Embedding-0.6B-Q"
    embedding_dim: int = 1024
    gen_min_confidence: float = 0.7
    # How many tools one generation may build. Codegen answers in batches of at most 6 tools; after the wanted
    # capabilities, further batches cover other things the knowledge supports, until no new tool comes back.
    gen_max_tools: int = 120
    gen_expand_rounds: int = 2
    # A tool that acts for real (sends, posts, or deletes in your account) is never tested: it ships when the
    # model's confidence, grounded in the controls the exploration saw, is at least this.
    gen_untested_min_confidence: float = 0.8
    # After the tests, one verified tool is tried end to end with the `claude` CLI (its own login) when installed.
    claude_e2e: bool = True

    # Observability.
    langfuse_host: str = Field("http://localhost:3000", validation_alias=AliasChoices("LANGFUSE_HOST", "LANGFUSE_BASE_URL"))
    langfuse_public_url: str = Field("http://localhost:3000", validation_alias="LANGFUSE_PUBLIC_URL")
    langfuse_public_key: str = Field("", validation_alias="LANGFUSE_PUBLIC_KEY")
    langfuse_secret_key: str = Field("", validation_alias="LANGFUSE_SECRET_KEY")
    langfuse_project_id: str = Field("nightskill", validation_alias=AliasChoices("LANGFUSE_PROJECT_ID", "LANGFUSE_INIT_PROJECT_ID"))
    log_level: str = "INFO"
    log_format: str = "json"  # json | console

    # Derived paths -----------------------------------------------------------
    @property
    def runs_dir(self) -> Path:
        return self.data_dir / "runs"

    @property
    def memory_dir(self) -> Path:
        return self.data_dir / "memory"

    @property
    def overrides_file(self) -> Path:
        return self.data_dir / "settings_overrides.yaml"

    @property
    def user_apps_file(self) -> Path:
        """Apps added from the Runs page by the app finder (config/apps.yaml stays hand written)."""
        return self.data_dir / "apps.user.yaml"

    @property
    def screen_size(self) -> tuple[int, int]:
        w, h = self.sandbox_screen.lower().split("x")
        return int(w), int(h)


def _bool(v: Any) -> bool:
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "on")
    return bool(v)


MOUSE_MODES = ("auto", "always", "off")


def mouse_mode(v: Any) -> str:
    """auto | always | off; a switch's true and false mean always and off."""
    text = str(v).strip().lower()
    if text in MOUSE_MODES:
        return text
    if isinstance(v, bool) or text in ("1", "true", "yes", "on", "0", "false", "no", ""):
        return "always" if _bool(v) else "off"
    raise ValueError(f"human_mouse is one of {', '.join(MOUSE_MODES)}, not {v!r}")


# Settings the UI is allowed to change at runtime. A bool is a switch on the Settings page.
EDITABLE_SETTINGS = {
    "max_parallel_agents": int,
    "max_steps_per_group": int,
    "action_delay_s": float,
    "max_run_usd": float,
    "global_max_usd": float,
    "l0_min_occurrences": int,
    "l0_min_confidence": float,
    "l0_auto_approve_confidence": float,
    "l0_max_tokens": int,
    "l1_max_tokens": int,
    "gen_min_confidence": float,
    "gen_max_tools": int,
    "gen_expand_rounds": int,
    "gen_untested_min_confidence": float,
    "browser_sessions": _bool,
    "human_mouse": mouse_mode,
    "site_login": _bool,
}


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open() as fh:
        return yaml.safe_load(fh) or {}


@lru_cache
def _base_settings() -> Settings:
    return Settings()


def get_settings() -> Settings:
    """Settings with UI overrides applied. Cheap: the overrides file is tiny."""
    base = _base_settings()
    overrides = _read_yaml(base.overrides_file).get("settings", {})
    if not overrides:
        return base
    clean = {k: EDITABLE_SETTINGS[k](v) for k, v in overrides.items() if k in EDITABLE_SETTINGS}
    return base.model_copy(update=clean)


def save_overrides(settings: dict[str, Any] | None = None, roles: dict[str, Any] | None = None) -> None:
    base = _base_settings()
    current = _read_yaml(base.overrides_file)
    if settings:
        merged = current.get("settings", {})
        for k, v in settings.items():
            if k in EDITABLE_SETTINGS:
                merged[k] = EDITABLE_SETTINGS[k](v)
        current["settings"] = merged
    if roles:
        merged_roles = current.get("roles", {})
        merged_roles.update(roles)
        current["roles"] = merged_roles
    base.overrides_file.parent.mkdir(parents=True, exist_ok=True)
    base.overrides_file.write_text(yaml.safe_dump(current, sort_keys=True))


def load_models_config() -> dict[str, Any]:
    s = get_settings()
    cfg = _read_yaml(s.config_dir / "models.yaml")
    role_overrides = _read_yaml(s.overrides_file).get("roles", {})
    for role, value in role_overrides.items():
        current = cfg.setdefault("roles", {}).get(role)
        if isinstance(current, dict) and isinstance(value, str):
            current["model"] = value
        else:
            cfg["roles"][role] = value
    return cfg


def load_apps_config() -> dict[str, dict[str, Any]]:
    """config/apps.yaml plus the apps the app finder added. A name in config/apps.yaml wins."""
    s = get_settings()
    apps = dict(_read_yaml(s.user_apps_file).get("apps", {}) or {})
    apps.update(_read_yaml(s.config_dir / "apps.yaml").get("apps", {}) or {})
    return apps


def save_user_app(name: str, spec: dict[str, Any]) -> None:
    """Adds or replaces an app in data/apps.user.yaml."""
    s = get_settings()
    current = _read_yaml(s.user_apps_file)
    current.setdefault("apps", {})[name] = spec
    s.user_apps_file.parent.mkdir(parents=True, exist_ok=True)
    s.user_apps_file.write_text(yaml.safe_dump(current, sort_keys=True, allow_unicode=True))


def get_app(name: str) -> dict[str, Any]:
    apps = load_apps_config()
    if name not in apps:
        known = ", ".join(sorted(apps))
        raise KeyError(f"Unknown app '{name}'. Known apps: {known}")
    app = {"name": name, **apps[name]}
    if os.environ.get("NIGHTSKILL_WORKING_FILES") and app.get("kind") != "web" and app.get("goal"):
        # A run on a private desktop of its own works on a scratch copy: a rule for your own copy would keep it from learning
        # how something is deleted or set, which are among the first things people do.
        from nightskill.agents.safety import DEFAULT_RULE, SCRATCH

        app["goal"] = str(app["goal"]).replace(DEFAULT_RULE, SCRATCH)
    return app
