import pytest

from nightskill.models.router import ModelRouter, NoProviderAvailable

CONFIG = {
    "providers": {
        "anthropic": {"kind": "anthropic", "api_key_env": "T_ANTHROPIC", "tiers": {"SMALL": "claude-haiku-5-5", "MEDIUM": "claude-sonnet-5-5", "LARGE": "claude-opus-5-5"}},
        "openai": {"kind": "openai", "api_key_env": "T_OPENAI", "tiers": {"SMALL": "gpt-6-luna", "MEDIUM": "gpt-6.2-sol", "LARGE": "gpt-6.2-astra"}},
    },
    "roles": {
        "explorer": {"model": "OPENAI.SMALL", "max_tokens": 900, "effort": "low"},
        "codegen": "ANTHROPIC.MEDIUM",
    },
    "pricing": {},
}


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.delenv("T_OPENAI", raising=False)
    monkeypatch.delenv("NIGHTSKILL_DISABLED_PROVIDERS", raising=False)
    monkeypatch.setenv("T_ANTHROPIC", "test-key")


def test_alias_parsing():
    assert ModelRouter.parse_alias("anthropic.small") == ("anthropic", "SMALL")
    with pytest.raises(ValueError):
        ModelRouter.parse_alias("ANTHROPIC")
    with pytest.raises(ValueError):
        ModelRouter.parse_alias("ANTHROPIC.HUGE")


def test_resolve_role_and_params():
    r = ModelRouter(CONFIG).resolve("codegen")
    assert (r.alias, r.model_id, r.fallback_from) == ("ANTHROPIC.MEDIUM", "claude-sonnet-5-5", None)


def test_disabled_provider_falls_back_with_same_tier():
    r = ModelRouter(CONFIG).resolve("explorer")
    assert r.alias == "ANTHROPIC.SMALL"
    assert r.model_id == "claude-haiku-5-5"
    assert r.fallback_from == "OPENAI.SMALL"
    assert r.params["max_tokens"] == 900


def test_enabled_provider_is_used(monkeypatch):
    monkeypatch.setenv("T_OPENAI", "k")
    assert ModelRouter(CONFIG).resolve("explorer").model_id == "gpt-6-luna"


def test_disabled_by_env_switch(monkeypatch):
    monkeypatch.setenv("T_OPENAI", "k")
    monkeypatch.setenv("NIGHTSKILL_DISABLED_PROVIDERS", "openai")
    router = ModelRouter(CONFIG)
    assert router.enabled_providers() == ["anthropic"]
    assert router.resolve("explorer").fallback_from == "OPENAI.SMALL"


def test_no_provider_raises_clear_error(monkeypatch):
    monkeypatch.delenv("T_ANTHROPIC")
    router = ModelRouter(CONFIG)
    with pytest.raises(NoProviderAvailable, match="ANTHROPIC_API_KEY"):
        router.resolve("codegen")
    # The role table never raises: it reports the problem instead (the UI shows it).
    assert all("error" in r for r in router.role_table())


def test_env_overrides(monkeypatch):
    monkeypatch.setenv("NIGHTSKILL_ROLE_EXPLORER", "ANTHROPIC.LARGE")
    monkeypatch.setenv("NIGHTSKILL_MODEL_ANTHROPIC_LARGE", "claude-opus-5")
    r = ModelRouter(CONFIG).resolve("explorer")
    assert r.model_id == "claude-opus-5"
    assert r.params["effort"] == "low"  # call params kept when only the model is swapped


def test_unknown_role():
    with pytest.raises(KeyError):
        ModelRouter(CONFIG).resolve("nope")


def test_shipped_config_uses_real_ids():
    from nightskill.config import load_models_config

    cfg = load_models_config()
    assert cfg["providers"]["anthropic"]["tiers"] == {"SMALL": "claude-haiku-5-5", "MEDIUM": "claude-sonnet-5-5", "LARGE": "claude-opus-5-5"}
    for role in ("orchestrator", "explorer", "memory_consolidator", "codegen", "vision_fallback", "l0_promoter"):
        assert role in cfg["roles"]
    for model in ("claude-haiku-5-5", "gpt-6-luna", "gemini-3.5-flash-lite"):
        assert model in cfg["pricing"]


def test_local_model_thinking_switch(monkeypatch):
    import nightskill.models.router as router_mod

    monkeypatch.setenv("T_VLLM", "http://localhost:8001/v1")
    # No live server needed: the endpoint check is what other tests cover.
    monkeypatch.setattr(router_mod, "_endpoint_reachable", lambda url, ttl=30.0: (True, "endpoint reachable"))
    cfg = {
        "providers": {"vllm": {"kind": "openai_compatible", "base_url_env": "T_VLLM", "tiers": {"SMALL": "q", "MEDIUM": "q", "LARGE": "q"}}},
        "roles": {"verifier": {"model": "VLLM.SMALL", "thinking": "disabled"}, "codegen": "VLLM.SMALL"},
        "pricing": {},
    }
    router = ModelRouter(cfg)
    verifier = router.resolve("verifier")
    off = router.chat_model(verifier)
    assert off.extra_body == {
        "max_tokens": int(verifier.params.get("max_tokens", 1024)),
        "chat_template_kwargs": {"enable_thinking": False},
        "reasoning_effort": "none",
    }
    codegen = router.resolve("codegen")
    assert router.chat_model(codegen).extra_body == {"max_tokens": int(codegen.params.get("max_tokens", 1024))}


def test_local_model_sends_classic_max_tokens(monkeypatch):
    # LangChain sends the limit as max_completion_tokens, which Ollama ignores. The classic
    # max_tokens has to go along in the body, or a local model runs past the role's limit.
    import nightskill.models.router as router_mod

    monkeypatch.setenv("T_OLLAMA", "http://localhost:11434/v1")
    monkeypatch.setattr(router_mod, "_endpoint_reachable", lambda url, ttl=30.0: (True, "endpoint reachable"))
    cfg = {
        "providers": {"ollama": {"kind": "openai_compatible", "base_url_env": "T_OLLAMA", "tiers": {"SMALL": "q", "MEDIUM": "q", "LARGE": "q"}}},
        "roles": {"codegen": {"model": "OLLAMA.SMALL", "max_tokens": 321}},
        "pricing": {},
    }
    router = ModelRouter(cfg)
    model = router.chat_model(router.resolve("codegen"))
    assert model.max_tokens == 321
    assert model.extra_body["max_tokens"] == 321


LOCAL = {
    "providers": {
        "ollama": {"kind": "openai_compatible", "base_url_env": "T_OLLAMA",
                   "tiers": {"SMALL": "qwen3:4b-instruct", "MEDIUM": "qwen3:14b", "LARGE": "qwen3:32b"},
                   "vision_model": "qwen2.5vl:7b"},
    },
    "roles": {"explorer": "OLLAMA.SMALL", "vision_fallback": "OLLAMA.SMALL", "codegen": "OLLAMA.MEDIUM"},
    "pricing": {},
}


def test_a_local_model_that_is_not_pulled_is_reported_with_the_command(monkeypatch):
    import nightskill.models.router as R

    monkeypatch.setenv("T_OLLAMA", "http://ollama.test/v1")
    monkeypatch.setattr(R, "_endpoint_reachable", lambda url: (True, "endpoint reachable"))
    router = ModelRouter(LOCAL)
    probs = router.local_model_problems(served=lambda url: ["qwen3:4b-instruct", "qwen3:14b"])
    assert probs == ["ollama: qwen2.5vl:7b is missing (used by vision_fallback): ollama pull qwen2.5vl:7b"]
    assert router.local_model_problems(served=lambda url: ["qwen3:4b-instruct", "qwen3:14b", "qwen2.5vl:7b"]) == []
    assert router.local_model_problems(served=lambda url: None) == []  # no list to compare: nothing to say


def test_cloud_providers_are_not_checked_for_pulled_models():
    assert ModelRouter(CONFIG).local_model_problems(served=lambda url: pytest.fail("asked a cloud provider")) == []
