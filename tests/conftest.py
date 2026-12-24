"""Shared fixtures.

Unit tests need nothing. Tests marked `db` use the stack's PostgreSQL
(`docker compose up postgres redis`, host port 5439) and create a throwaway
`nightskill_test` database; they are skipped when it is not reachable.
`llm` tests call a real model and only run with NIGHTSKILL_RUN_LLM_TESTS=1.
`sandbox` tests need the desktop container (`docker compose up desktop`).
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="nightskill-tests-"))
PG_ADMIN = os.environ.get("NIGHTSKILL_TEST_PG_ADMIN", "postgresql://postgres:postgres@localhost:5439/postgres")
# Another name lets a second checkout run the suite at the same time.
TEST_DB = os.environ.get("NIGHTSKILL_TEST_DB", "nightskill_test")
TEST_DB_URL = f"postgresql+psycopg://nightskill:nightskill@localhost:5439/{TEST_DB}"

# Must happen before nightskill.config is imported anywhere.
os.environ.update({
    "NIGHTSKILL_DATABASE_URL": TEST_DB_URL,
    "NIGHTSKILL_REDIS_URL": os.environ.get("NIGHTSKILL_TEST_REDIS_URL", "redis://:nightskill@localhost:6380/15"),
    "NIGHTSKILL_QUEUE_BACKEND": "inline",
    "NIGHTSKILL_DATA_DIR": str(_TMP / "data"),
    "NIGHTSKILL_OUTPUTS_DIR": str(_TMP / "outputs"),
    "NIGHTSKILL_AUTO_UPDATE": "0",  # nor the apps your agents use (tests/test_updates.py)
    "NIGHTSKILL_AUTOSTART": "0",  # a test that needs a daemon starts it (tests/test_autostart.py)
    "NIGHTSKILL_EMBEDDING_PROVIDER": "hash",
    "NIGHTSKILL_EMBEDDING_DIM": "1024",
    "LANGFUSE_PUBLIC_KEY": "",
    "LANGFUSE_SECRET_KEY": "",
    # Runs in tests do not read about the app on the web first (tests/test_research.py turns it on).
    "NIGHTSKILL_RESEARCH": "false",
    "NIGHTSKILL_SEARCH_PROVIDER": "none",
    # A snapshot in a test does not OCR the screen of the machine it runs on (tests/test_position_check.py turns
    # the check on).
    "NIGHTSKILL_POSITION_CHECK": "0",
})

import pytest  # noqa: E402

from nightskill.memory.embeddings import HashEmbedder, set_embedder  # noqa: E402

set_embedder(HashEmbedder(1024))


def _pg_available() -> bool:
    try:
        import psycopg

        with psycopg.connect(PG_ADMIN, connect_timeout=2, autocommit=True) as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:  # noqa: BLE001
        return False


def pytest_collection_modifyitems(config, items):  # noqa: ANN001
    run_llm = os.environ.get("NIGHTSKILL_RUN_LLM_TESTS") == "1"
    pg = None
    for item in items:
        if "llm" in item.keywords and not run_llm:
            item.add_marker(pytest.mark.skip(reason="set NIGHTSKILL_RUN_LLM_TESTS=1 to call a real model"))
        # The `db` mark, or the `db` fixture used without it (usefixtures("db")): both need PostgreSQL.
        if "db" in item.keywords or "db" in getattr(item, "fixturenames", ()):
            pg = _pg_available() if pg is None else pg
            if not pg:
                item.add_marker(pytest.mark.skip(reason="PostgreSQL on localhost:5439 not reachable (docker compose up postgres)"))


@pytest.fixture(scope="session")
async def db():
    """A fresh nightskill_test database with the schema."""
    import psycopg

    with psycopg.connect(PG_ADMIN, autocommit=True) as conn:
        conn.execute(f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{TEST_DB}'")
        conn.execute(f'DROP DATABASE IF EXISTS "{TEST_DB}"')
        conn.execute(f'CREATE DATABASE "{TEST_DB}" OWNER nightskill')
    with psycopg.connect(PG_ADMIN.rsplit("/", 1)[0] + f"/{TEST_DB}", autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    from nightskill.db.engine import init_db

    await init_db()
    yield TEST_DB_URL


@pytest.fixture
def fake_llm(monkeypatch):
    """Replace model calls with canned structured outputs, by role."""
    from langchain_core.messages import AIMessage

    answers: dict[str, object] = {}
    calls: list[str] = []

    async def fake_invoke(ctx, messages, *, tools=None, schema=None, router=None, **kw):  # noqa: ANN001, ARG001
        calls.append(ctx.role)
        value = answers.get(ctx.role)
        parsed = value(messages, schema) if callable(value) else value
        raw = AIMessage(content="ok")
        raw.response_metadata["nightskill"] = {"cost_usd": 0.0, "model": "FAKE.SMALL", "trace_url": None}
        return raw, parsed

    import nightskill.agents.orchestrator as orch
    import nightskill.agents.research as research
    import nightskill.agents.subagent as sub
    import nightskill.memory.l0 as l0
    import nightskill.memory.l2 as l2
    import nightskill.memory.pages as pages
    import nightskill.models.llm as llm

    for mod in (llm, l0, l2, pages, orch, sub, research):
        monkeypatch.setattr(mod, "invoke", fake_invoke)
    fake_invoke.answers = answers  # type: ignore[attr-defined]
    fake_invoke.calls = calls  # type: ignore[attr-defined]
    return fake_invoke


def _chromium_installed() -> bool:
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            return Path(p.chromium.executable_path).exists()
    except Exception:  # noqa: BLE001 - no Playwright, or no browser for it
        return False


_CHROMIUM: bool | None = None


def needs_chromium() -> None:
    """Skip a test that drives a real browser where Playwright's Chromium is not installed (as in CI)."""
    global _CHROMIUM
    if _CHROMIUM is None:
        _CHROMIUM = _chromium_installed()
    if not _CHROMIUM:
        pytest.skip("Playwright's Chromium is not installed (python -m playwright install chromium)")


@pytest.fixture
def chromium() -> None:
    needs_chromium()


@pytest.fixture(autouse=True)
def _no_system_packages(monkeypatch: pytest.MonkeyPatch) -> None:
    """`doctor --fix` in a test never installs packages on this computer (the fixed library of Java apps)."""
    from nightskill import java_bridge

    monkeypatch.setattr(java_bridge, "_out", lambda *cmd: "")
