"""ModelRouter: resolves roles and tier aliases (e.g. ANTHROPIC.SMALL) to chat models.

Rules:
* Code refers only to roles or aliases, never to model ids.
* A provider without credentials (or without a reachable local endpoint) is
  disabled. It never raises because a key is missing.
* A role that points to a disabled provider falls back to the same tier of the
  first enabled provider, and a warning is logged.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from nightskill.config import load_models_config
from nightskill.log import get_logger

# Roles that send a screenshot: a provider with a `vision_model` answers them with that model, not the tier's.
VISION_ROLES = ("vision_fallback", "vision_locate", "captcha", "access", "home_reader", "teacher")
# Roles added after a release: used when the models.yaml in the folder nightskill runs in predates them.
BUILTIN_ROLES: dict[str, dict[str, Any]] = {
    "task_explorer": {"model": "ANTHROPIC.SMALL", "max_tokens": 3000, "effort": "low"},
    "researcher": {"model": "ANTHROPIC.SMALL", "max_tokens": 8000, "effort": "low", "thinking": "disabled"},
    "home_reader": {"model": "ANTHROPIC.SMALL", "max_tokens": 3000, "effort": "low", "thinking": "disabled"},
    "task_planner": {"model": "ANTHROPIC.SMALL", "max_tokens": 3000, "effort": "low"},
    "task_codegen": {"model": "ANTHROPIC.SMALL", "max_tokens": 16000, "effort": "low"},
    "demonstrator": {"model": "ANTHROPIC.SMALL", "max_tokens": 3000, "effort": "low"},
    "teacher": {"model": "ANTHROPIC.SMALL", "max_tokens": 4000, "effort": "low"},
    "assistant": {"model": "ANTHROPIC.SMALL", "max_tokens": 3000, "effort": "low"},
    "page_writer": {"model": "ANTHROPIC.SMALL", "max_tokens": 3500, "effort": "low", "thinking": "disabled"},
}

log = get_logger(__name__)

TIERS = ("SMALL", "MEDIUM", "LARGE")
ROLES = (
    "orchestrator",
    "explorer",
    "task_explorer",
    "state_labeler",
    "memory_consolidator",
    "l0_promoter",
    "codegen",
    "task_codegen",
    "verifier",
    "vision_fallback",
    "vision_locate",
    "app_finder",
    "access",
    "captcha",
)


class NoProviderAvailable(RuntimeError):
    """Raised only when a model is actually needed and no provider is enabled."""


@dataclass
class ResolvedModel:
    requested: str  # what the caller asked for: a role or an alias
    alias: str  # the alias actually used, e.g. ANTHROPIC.SMALL
    provider: str
    tier: str
    model_id: str
    kind: str
    params: dict[str, Any] = field(default_factory=dict)
    fallback_from: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "requested": self.requested,
            "alias": self.alias,
            "provider": self.provider,
            "tier": self.tier,
            "model_id": self.model_id,
            "kind": self.kind,
            "params": self.params,
            "fallback_from": self.fallback_from,
        }


_endpoint_cache: dict[str, tuple[float, bool, str]] = {}


def _endpoint_reachable(base_url: str, ttl: float = 30.0) -> tuple[bool, str]:
    now = time.time()
    cached = _endpoint_cache.get(base_url)
    if cached and now - cached[0] < ttl:
        return cached[1], cached[2]
    try:
        r = httpx.get(base_url.rstrip("/") + "/models", timeout=1.5)
        ok = r.status_code < 500
        reason = "endpoint reachable" if ok else f"endpoint returned {r.status_code}"
    except Exception as exc:  # noqa: BLE001 - any failure means "not reachable"
        ok, reason = False, f"endpoint not reachable ({type(exc).__name__})"
    _endpoint_cache[base_url] = (now, ok, reason)
    return ok, reason


def served_models(base_url: str) -> list[str] | None:
    """The model ids an OpenAI-compatible server (Ollama, vLLM) serves, or None when it does not answer."""
    try:
        r = httpx.get(base_url.rstrip("/") + "/models", timeout=3)
        r.raise_for_status()
        return [str(m.get("id")) for m in r.json().get("data", [])]
    except Exception:  # noqa: BLE001 - not reachable or not a model list: nothing to compare
        return None


def _is_served(model: str, served: list[str]) -> bool:
    return model in served or (":" not in model and f"{model}:latest" in served)


class ModelRouter:
    def __init__(self, config: dict[str, Any] | None = None) -> None:
        self.config = config if config is not None else load_models_config()
        self.providers: dict[str, dict[str, Any]] = self.config.get("providers", {})
        self.roles: dict[str, Any] = self.config.get("roles", {})
        self.pricing: dict[str, dict[str, float]] = self.config.get("pricing", {})

    # Provider status -------------------------------------------------------
    def _credentials(self, name: str) -> dict[str, Any]:
        p = self.providers[name]
        creds: dict[str, Any] = {}
        if "api_key_env" in p:
            creds["api_key"] = os.environ.get(p["api_key_env"], "").strip()
        if "base_url_env" in p:
            creds["base_url"] = os.environ.get(p["base_url_env"], "").strip()
        return creds

    def provider_status(self, name: str) -> dict[str, Any]:
        p = self.providers[name]
        creds = self._credentials(name)
        kind = p.get("kind", name)
        disabled = {x.strip().lower() for x in os.environ.get("NIGHTSKILL_DISABLED_PROVIDERS", "").split(",") if x.strip()}
        if name in disabled:
            enabled, reason = False, "disabled by NIGHTSKILL_DISABLED_PROVIDERS"
        elif kind == "openai_compatible":
            if not creds.get("base_url"):
                enabled, reason = False, f"{p.get('base_url_env')} is not set"
            else:
                enabled, reason = _endpoint_reachable(creds["base_url"])
        else:
            enabled = bool(creds.get("api_key"))
            reason = "API key found" if enabled else f"{p.get('api_key_env')} is not set"
        return {
            "name": name,
            "kind": kind,
            "enabled": enabled,
            "reason": reason,
            "tiers": {t: self.model_id(name, t) for t in TIERS},
        }

    def all_provider_status(self) -> list[dict[str, Any]]:
        return [self.provider_status(n) for n in self.providers]

    def enabled_providers(self) -> list[str]:
        return [n for n in self.providers if self.provider_status(n)["enabled"]]

    # Resolution ------------------------------------------------------------
    def model_id(self, provider: str, tier: str) -> str:
        env = os.environ.get(f"NIGHTSKILL_MODEL_{provider.upper()}_{tier}")
        return env or self.providers[provider]["tiers"][tier]

    def role_spec(self, role: str) -> dict[str, Any]:
        raw = os.environ.get(f"NIGHTSKILL_ROLE_{role.upper()}")
        if raw is None and role == "task_codegen":
            # A model you chose for codegen (a local one, say) also writes the tools of the tasks you ask for.
            raw = os.environ.get("NIGHTSKILL_ROLE_CODEGEN")
            theirs = self.roles.get("codegen")
            alias = theirs.get("model") if isinstance(theirs, dict) else theirs
            if raw is None and role not in self.roles and alias and alias != "ANTHROPIC.MEDIUM":
                raw = theirs
        raw = raw or self.roles.get(role)
        if raw is None and role in BUILTIN_ROLES:  # a models.yaml from before the role existed
            raw = BUILTIN_ROLES[role]
        if raw is None:
            raise KeyError(f"Unknown role '{role}'. Known roles: {', '.join(self.roles)}")
        if isinstance(raw, str):
            spec = {"model": raw}
            base = self.roles.get(role)
            if isinstance(base, dict):  # env var only swaps the model, keep the call params
                spec = {**base, "model": raw}
            return spec
        return dict(raw)

    @staticmethod
    def parse_alias(alias: str) -> tuple[str, str]:
        try:
            provider, tier = alias.split(".")
        except ValueError as exc:
            raise ValueError(f"Bad model alias '{alias}', expected PROVIDER.TIER") from exc
        tier = tier.upper()
        if tier not in TIERS:
            raise ValueError(f"Bad tier '{tier}' in '{alias}', expected one of {TIERS}")
        return provider.lower(), tier

    def resolve(self, role_or_alias: str) -> ResolvedModel:
        if "." in role_or_alias:
            spec: dict[str, Any] = {"model": role_or_alias}
        else:
            spec = self.role_spec(role_or_alias)
        provider, tier = self.parse_alias(spec["model"])
        params = {k: v for k, v in spec.items() if k != "model"}
        fallback_from = None
        if provider not in self.providers or not self.provider_status(provider)["enabled"]:
            enabled = self.enabled_providers()
            if not enabled:
                raise NoProviderAvailable(
                    "No model provider is available. Set at least one of ANTHROPIC_API_KEY, OPENAI_API_KEY, "
                    "GOOGLE_API_KEY, or start a local model with --profile ollama / --profile vllm."
                )
            fallback_from = spec["model"]
            provider = enabled[0]
            log.warning("model_fallback", requested=spec["model"], using=f"{provider.upper()}.{tier}", role=role_or_alias)
        kind = self.providers[provider].get("kind", provider)
        model_id = self.model_id(provider, tier)
        if role_or_alias in VISION_ROLES and self.providers[provider].get("vision_model"):
            model_id = self.providers[provider]["vision_model"]
        return ResolvedModel(
            requested=role_or_alias,
            alias=f"{provider.upper()}.{tier}",
            provider=provider,
            tier=tier,
            model_id=model_id,
            kind=kind,
            params=params,
            fallback_from=fallback_from,
        )

    def role_table(self) -> list[dict[str, Any]]:
        rows = []
        for role in self.roles:
            spec = self.role_spec(role)
            try:
                resolved = self.resolve(role)
                rows.append({"role": role, "configured": spec["model"], **resolved.as_dict()})
            except NoProviderAvailable as exc:
                rows.append({"role": role, "configured": spec["model"], "error": str(exc)})
        return rows

    def local_model_problems(self, served: Any = served_models) -> list[str]:
        """Models that roles use on a local server (Ollama, vLLM) but the server does not have.

        A missing model fails only when a role calls it, often late in a run: the vision model, for example, is
        called only when a page has no usable text. Checked up front, the fix is one `ollama pull`.
        """
        need: dict[tuple[str, str], list[str]] = {}
        for r in self.role_table():
            p = r.get("provider")
            if p and self.providers[p].get("kind") == "openai_compatible":
                need.setdefault((p, r["model_id"]), []).append(r["role"])
        problems, lists = [], {}
        for (p, model), roles in need.items():
            if p not in lists:
                lists[p] = served(self._credentials(p)["base_url"])
            if lists[p] is None or _is_served(model, lists[p]):
                continue
            fix = f"ollama pull {model}" if p == "ollama" else f"serve {model} there or set NIGHTSKILL_MODEL_{p.upper()}_*"
            problems.append(f"{p}: {model} is missing (used by {', '.join(roles)}): {fix}")
        return problems

    # Chat model construction ---------------------------------------------
    def chat_model(self, resolved: ResolvedModel, **overrides: Any) -> Any:
        params = {**resolved.params, **overrides}
        creds = self._credentials(resolved.provider)
        max_tokens = int(params.get("max_tokens", 1024))
        if resolved.kind == "anthropic":
            from langchain_anthropic import ChatAnthropic

            kwargs: dict[str, Any] = {
                "model": resolved.model_id,
                "api_key": creds["api_key"],
                "max_tokens": max_tokens,
                "max_retries": 3,
                "timeout": max(90, max_tokens // 80),  # a long answer needs the time to be written
            }
            if params.get("thinking") == "disabled":
                kwargs["thinking"] = {"type": "disabled"}
            elif params.get("thinking") == "adaptive":
                kwargs["thinking"] = {"type": "adaptive"}
            if params.get("effort"):
                kwargs["output_config"] = {"effort": params["effort"]}
            return ChatAnthropic(**kwargs)
        if resolved.kind == "openai":
            from langchain_openai import ChatOpenAI

            kwargs = {"model": resolved.model_id, "api_key": creds["api_key"], "max_tokens": max_tokens, "max_retries": 3}
            if params.get("effort") and self.providers[resolved.provider].get("supports_effort"):
                kwargs["reasoning_effort"] = params["effort"]
            return ChatOpenAI(**kwargs)
        if resolved.kind == "gemini":
            from langchain_google_genai import ChatGoogleGenerativeAI

            return ChatGoogleGenerativeAI(
                model=resolved.model_id, google_api_key=creds["api_key"], max_output_tokens=max_tokens, max_retries=3
            )
        if resolved.kind == "openai_compatible":
            from langchain_openai import ChatOpenAI

            # LangChain sends the limit as `max_completion_tokens`. vLLM reads it, Ollama ignores it
            # (a 20 token limit gave 1096 tokens), so the classic `max_tokens` goes along too.
            body: dict[str, Any] = {"max_tokens": max_tokens}
            if params.get("thinking") == "disabled":
                # Hybrid local models (Qwen3 and similar) think by default and spend the whole token
                # budget on it. vLLM and SGLang read chat_template_kwargs, Ollama reads reasoning_effort.
                body["chat_template_kwargs"] = {"enable_thinking": False}
                body["reasoning_effort"] = "none"
            kwargs = {
                "model": resolved.model_id,
                "base_url": creds["base_url"],
                "api_key": creds.get("api_key") or "local",
                "max_tokens": max_tokens,
                "max_retries": 2,
                "extra_body": body,
            }
            return ChatOpenAI(**kwargs)
        raise ValueError(f"Unknown provider kind '{resolved.kind}'")


_router: ModelRouter | None = None


def get_router(reload: bool = False) -> ModelRouter:
    """Router for the current models.yaml. Runs call this with reload=True at start."""
    global _router
    if _router is None or reload:
        _router = ModelRouter()
    return _router
