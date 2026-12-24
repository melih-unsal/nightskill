import httpx
import pytest

from nightskill.api.main import app, banner

pytestmark = [pytest.mark.db]


@pytest.fixture
async def client(db, monkeypatch):
    queued = []

    class Q:
        name = "test"

        async def enqueue(self, task, payload):  # noqa: ANN001
            queued.append((task, payload))
            return f"t{len(queued)}"

    from nightskill.queue import base

    monkeypatch.setattr(base, "_queue", Q())
    monkeypatch.setattr(base, "get_queue", lambda backend=None: base._queue)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    from nightskill.models.router import get_router

    get_router(reload=True)
    from nightskill.sandbox import pool

    missing = {"libreoffice-calc"}  # as if the desktop image was built without LibreOffice

    async def fake_availability(apps):  # noqa: ANN001
        return {n: {"available": n not in missing, "reason": "not installed in the sandbox" if n in missing else ""} for n in apps}

    monkeypatch.setattr(pool, "apps_availability", fake_availability)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        c.queued = queued  # type: ignore[attr-defined]
        yield c


def test_banner_lists_every_url():
    text = banner()
    for part in ("Control room", "Langfuse", "Grafana", "5173", "3000", "3001"):
        assert part in text


async def test_health_and_apps(client):
    assert (await client.get("/api/health")).json()["ok"] is True
    apps = {a["name"]: a for a in (await client.get("/api/apps")).json()}
    assert {"calculator", "texteditor", "todo"} <= set(apps)
    assert apps["calculator"]["available"] and not apps["libreoffice-calc"]["available"]


async def test_runs_of_apps_the_sandbox_cannot_start_are_refused(client):
    r = await client.post("/api/runs", json={"app": "libreoffice-calc", "budget_usd": 0.05})
    assert r.status_code == 400 and "not installed" in r.json()["detail"]
    assert client.queued == []


async def test_app_finder_endpoints(client, monkeypatch):
    from nightskill.agents import app_finder as af

    async def fake_find(query):  # noqa: ANN001
        if query == "boom":
            raise af.FinderError("no Linux sandbox slot is running")
        return af.FindResult(status="confirm", query=query, message="Did you mean Gnumeric?",
                             candidates=[af.Candidate(key="apt:gnumeric", source="apt", title="Gnumeric",
                                                      package="gnumeric", install=True)])

    accepted = []

    async def fake_accept(c):  # noqa: ANN001
        accepted.append(c)
        return {"name": "gnumeric", "kind": "desktop", "launch": "gnumeric"}

    monkeypatch.setattr(af, "find", fake_find)
    monkeypatch.setattr(af, "accept", fake_accept)
    res = (await client.post("/api/apps/find", json={"query": "a spreadsheet"})).json()
    assert res["status"] == "confirm" and res["candidates"][0]["install"] is True
    r = await client.post("/api/apps/find", json={"query": "boom"})
    assert r.status_code == 400 and "sandbox" in r.json()["detail"]
    r = await client.post("/api/apps/accept", json={"candidate": res["candidates"][0]})
    assert r.json()["name"] == "gnumeric" and accepted[0].package == "gnumeric"
    r = await client.post("/api/apps/accept", json={"candidate": {"key": "x", "source": "shell", "title": "x"}})
    assert r.status_code == 400  # unknown sources are refused before anything runs


async def test_skills_install_for_each_coding_agent(client, monkeypatch, tmp_path):
    agents = (await client.get("/api/skill-agents", params={"app": "calculator"})).json()
    assert [a["agent"] for a in agents] == ["claude", "codex", "cursor", "gemini", "copilot", "openclaw"]
    assert agents[1]["dir"] == "~/.agents/skills" and "codex mcp add" in agents[1]["commands"]["mcp"]
    monkeypatch.setenv("HOME", str(tmp_path))  # like the API container: no ~/.codex here
    res = (await client.post("/api/apps/calculator/install-skills", json={"agent": "codex"})).json()
    assert res["installed"] == [] and res["error"]  # no skills here, or no ~/.codex: either way the commands
    assert res["commands"]["nightskill"] == "nightskill install-skills calculator --agent codex"
    r = await client.post("/api/apps/calculator/install-skills", json={"agent": "nope"})
    assert r.status_code == 400


async def test_run_lifecycle_and_controls(client):
    r = await client.post("/api/runs", json={"app": "calculator", "budget_usd": 0.05})
    assert r.status_code == 200
    run = r.json()
    assert client.queued[-1] == ("learn_run", {"run_id": run["id"]})
    assert (await client.post("/api/runs", json={"app": "nope"})).status_code == 404

    d = (await client.get(f"/api/runs/{run['id']}")).json()
    assert d["run"]["status"] == "queued" and d["control"]["mode"] == "running" and d["screen"] == [1280, 800]
    assert len(d["slots"]) == 2

    assert (await client.post(f"/api/runs/{run['id']}/control", json={"action": "pause"})).json()["mode"] == "paused"
    st = (await client.post(f"/api/runs/{run['id']}/control", json={"action": "step"})).json()
    assert st["step_seq"] == 1
    assert (await client.post(f"/api/runs/{run['id']}/control", json={"action": "speed", "speed": 2})).json()["speed"] == 2
    n = len(client.queued)
    assert (await client.post(f"/api/runs/{run['id']}/control", json={"action": "resume"})).json()["mode"] == "running"
    assert len(client.queued) > n and client.queued[-1][0] == "learn_run"  # no process holds the run: resumed from checkpoint
    assert (await client.post(f"/api/runs/{run['id']}/control", json={"action": "fly"})).status_code == 400

    r = await client.post(f"/api/runs/{run['id']}/budget", json={"budget_usd": 0.1, "resume": False})
    assert r.json() == {"budget_usd": 0.1}

    ev = (await client.get(f"/api/runs/{run['id']}/events?tail=3")).json()
    assert len(ev) == 3 and ev[0]["id"] < ev[-1]["id"]
    assert (await client.post(f"/api/runs/{run['id']}/control", json={"action": "stop"})).json()["mode"] == "stopping"
    assert (await client.get(f"/api/runs/{run['id']}")).json()["run"]["status"] == "stopped"
    assert any(r["id"] == run["id"] for r in (await client.get("/api/runs")).json())


async def test_files_are_confined_to_the_data_dir(client):
    assert (await client.get("/api/files/../../etc/passwd")).status_code == 404
    assert (await client.get("/api/apps/calculator/file?path=../../../etc/passwd")).status_code == 404


async def test_memory_cost_settings_and_learned(client):
    assert isinstance((await client.get("/api/memory/l0")).json(), list)
    assert "text" in (await client.get("/api/memory/l0/prompt?app=calculator")).json()
    assert isinstance((await client.get("/api/memory/l2")).json(), list)
    assert isinstance((await client.get("/api/memory/l3?app=calculator")).json(), list)
    assert isinstance((await client.get("/api/memory/search?q=multiply")).json(), list)
    assert isinstance((await client.get("/api/memory/grep?pattern=multiply")).json(), list)
    assert (await client.post("/api/memory/consolidate")).json()["task"]

    cost = (await client.get("/api/cost")).json()
    for k in ("by_model", "by_role", "by_agent", "by_group", "entries", "total_usd", "global_max_usd"):
        assert k in cost

    s = (await client.get("/api/settings")).json()
    assert any(p["name"] == "anthropic" and p["enabled"] for p in s["providers"])
    assert s["embedding"]["dim"] == 1024
    r = await client.put("/api/settings", json={"settings": {"max_parallel_agents": 3}, "roles": {"codegen": "ANTHROPIC.MEDIUM"}})
    body = r.json()
    assert body["settings"]["max_parallel_agents"] == 3
    assert next(x for x in body["roles"] if x["role"] == "codegen")["model_id"] == "claude-sonnet-5-5"
    assert (await client.put("/api/settings", json={"roles": {"codegen": "ANTHROPIC.HUGE"}})).status_code == 400
    await client.put("/api/settings", json={"settings": {"max_parallel_agents": 2}, "roles": {"codegen": "ANTHROPIC.SMALL"}})

    g = (await client.get("/api/apps/calculator/graph")).json()
    assert "states" in g and "edges" in g
    assert isinstance((await client.get("/api/apps/calculator/skills")).json(), list)
    assert "exists" in (await client.get("/api/apps/calculator/outputs")).json()
    assert set((await client.get("/api/overview")).json()) >= {"runs", "l3", "l2", "skills", "verified_skills"}
