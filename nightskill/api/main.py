"""FastAPI backend of the control room: REST + WebSocket live events."""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator
from urllib.parse import urlsplit

import httpx
from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy import and_, desc, func, select, update

from nightskill import __version__, control, credentials, human
from nightskill import sessions as browser_sessions
from nightskill.api.tools import router as tools_router
from nightskill.config import EDITABLE_SETTINGS, get_settings, load_apps_config, save_overrides
from nightskill.db.engine import get_engine, init_db
from nightskill.db.tables import cost_entries, events, memory_l2, memory_l3, runs, skills, task_groups
from nightskill.events import GLOBAL_CHANNEL, channel, emit, get_redis
from nightskill.local_only import LocalOnly
from nightskill.log import configure_logging, get_logger

log = get_logger(__name__)


def banner() -> str:
    s = get_settings()
    rows = [
        ("Control room (UI)", s.ui_url),
        ("API", s.api_url),
        ("Langfuse (traces, cost)", s.langfuse_public_url),
        ("Grafana (logs)", s.grafana_url),
        ("Hatchet (queue)", f"http://{s.public_host}:8888"),
    ]
    if s.lite:  # one process: no Langfuse, Grafana or Hatchet
        rows = [r for r in rows[:2] if r[1]]
    width = max(len(a) + len(b) for a, b in rows) + 8
    line = "+" + "-" * width + "+"
    out = [line, "|" + f" nightskill {__version__} is up ".center(width) + "|", line]
    out += ["| " + f"{a}:".ljust(26) + b.ljust(width - 28) + " |" for a, b in rows]
    out.append(line)
    return "\n".join(out)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging("api")
    await init_db()
    from nightskill.memory.l0 import seed_if_empty
    from nightskill.models.router import get_router

    await seed_if_empty()
    enabled = get_router(reload=True).enabled_providers()
    if not enabled:
        log.error("no_model_provider",
                  hint="Set ANTHROPIC_API_KEY, OPENAI_API_KEY or GOOGLE_API_KEY in .env, or start --profile ollama / vllm.")
    if not get_settings().lite:  # the lite launcher prints its own summary
        print(banner(), flush=True)
    log.info("api_started", providers=enabled)
    yield


app = FastAPI(title="nightskill", version=__version__, lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
# Any origin may ask, and LocalOnly, asked first, lets only this computer's pages and the UI through.
app.add_middleware(LocalOnly, more={urlsplit(get_settings().ui_url).hostname or ""} - {""})
app.include_router(tools_router)


def _jsonable(row: Any) -> dict[str, Any]:
    d = dict(row._mapping) if hasattr(row, "_mapping") else dict(row)
    d.pop("embedding", None)
    return json.loads(json.dumps(d, default=str))


# Health, apps ----------------------------------------------------------------


@app.get("/api/health")
async def health() -> dict[str, Any]:
    from nightskill.models.router import get_router

    return {"ok": True, "version": __version__, "providers": get_router().enabled_providers()}


@app.get("/api/apps")
async def apps() -> list[dict[str, Any]]:
    from nightskill.sandbox.pool import apps_availability

    config = load_apps_config()
    avail = await apps_availability(config)
    return [
        {"name": k, **{f: v.get(f) for f in ("title", "kind", "platform", "goal", "tool_hint")}, **avail[k]}
        for k, v in config.items()
    ]


class FindBody(BaseModel):
    query: str


@app.post("/api/apps/find")
async def apps_find(body: FindBody) -> dict[str, Any]:
    """Runs page: what the user typed -> found (start now), confirm (did you mean / install?) or not_found.

    Only searches: nothing is installed here.
    """
    from nightskill.agents.app_finder import FinderError, find
    from nightskill.models.llm import BudgetExceeded
    from nightskill.models.router import NoProviderAvailable

    try:
        return (await find(body.query)).model_dump()
    except (FinderError, BudgetExceeded, NoProviderAvailable) as exc:
        raise HTTPException(400, str(exc)) from exc


class AcceptBody(BaseModel):
    candidate: dict[str, Any]


@app.post("/api/apps/accept")
async def apps_accept(body: AcceptBody) -> dict[str, Any]:
    """The user said yes to a candidate: install it in the sandbox if needed and add it to the apps."""
    from nightskill.agents.app_finder import Candidate, FinderError, accept

    try:
        return await accept(Candidate.model_validate(body.candidate))
    except (FinderError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc
    except httpx.HTTPError as exc:  # the install outlived the timeout, or the sandbox went away
        raise HTTPException(502, f"the sandbox did not finish: {type(exc).__name__}") from exc


# Runs --------------------------------------------------------------------------


class RunCreate(BaseModel):
    app: str
    budget_usd: float | None = None
    goal: str | None = None
    repair: dict[str, str] | None = None  # {tool: why it fails}: relearn and regenerate only these tools
    targets: list[str] | None = None  # tasks to learn; the run ends when they are reached (default: everything)
    research: bool = True  # read about the app on the web and look at its first screen before exploring


@app.post("/api/runs")
async def create_run(body: RunCreate) -> dict[str, Any]:
    from nightskill.agents.runs import create_run as _create
    from nightskill.models.router import get_router
    from nightskill.queue.base import get_queue

    if not get_router(reload=True).enabled_providers():
        raise HTTPException(400, "No model provider is available. Add an API key to .env or start a local model profile.")
    from nightskill.sandbox.pool import apps_availability

    config = load_apps_config()
    if body.app not in config:
        raise HTTPException(404, f"unknown app '{body.app}'")
    avail = (await apps_availability({body.app: config[body.app]}))[body.app]
    if not avail["available"]:
        # Agents would only stare at an empty desktop and spend the budget re-planning.
        raise HTTPException(400, f"'{body.app}' cannot run here: {avail['reason']}")
    try:
        run = await _create(body.app, body.budget_usd, body.goal, repair=body.repair, targets=body.targets,
                            research=body.research)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    await get_queue().enqueue("learn_run", {"run_id": run["id"]})
    return json.loads(json.dumps(run, default=str))


@app.get("/api/runs")
async def list_runs(limit: int = 50) -> list[dict[str, Any]]:
    async with get_engine().connect() as conn:
        rows = await conn.execute(select(runs).order_by(desc(runs.c.created_at)).limit(limit))
        return [_jsonable(r) for r in rows]


@app.get("/api/runs/{run_id}")
async def get_run(run_id: str) -> dict[str, Any]:
    from nightskill.sandbox.pool import configured_slots, current_holders

    async with get_engine().connect() as conn:
        r = (await conn.execute(select(runs).where(runs.c.id == run_id))).first()
        if r is None:
            raise HTTPException(404, "run not found")
        groups = await conn.execute(select(task_groups).where(task_groups.c.run_id == run_id).order_by(task_groups.c.created_at))
        group_list = [_jsonable(g) for g in groups]
    state = await control.get_state(run_id)
    holders = await current_holders()
    slots = [{**s.__dict__, "holder": holders.get(s.name)} for s in configured_slots()]
    alive = await _alive(run_id)
    return {"run": _jsonable(r), "groups": group_list, "control": state.__dict__, "slots": slots, "alive": alive,
            "screen": list(get_settings().screen_size)}


async def _alive(run_id: str) -> bool:
    try:
        return bool(await get_redis().exists(f"nightskill:run:{run_id}:alive"))
    except Exception:  # noqa: BLE001
        return False


class ControlBody(BaseModel):
    action: str  # pause | resume | step | stop | speed | wrap_up
    speed: float | None = None


@app.post("/api/runs/{run_id}/control")
async def run_control(run_id: str, body: ControlBody) -> dict[str, Any]:
    from nightskill.queue.base import get_queue

    async with get_engine().connect() as conn:
        r = (await conn.execute(select(runs).where(runs.c.id == run_id))).first()
    if r is None:
        raise HTTPException(404, "run not found")
    if body.action == "pause":
        st = await control.set_mode(run_id, "paused", reason="user")
        await _set_status(run_id, "paused", "paused by the user")
    elif body.action == "resume":
        st = await control.set_mode(run_id, "running")
        await _set_status(run_id, "running", None)
        if not await _alive(run_id) and r.status not in ("done", "stopped"):
            # No process holds this run (e.g. after a restart): continue from the last checkpoint.
            await get_queue().enqueue("learn_run", {"run_id": run_id})
    elif body.action == "step":
        st = await control.step(run_id)
        if not await _alive(run_id) and r.status not in ("done", "stopped"):
            await get_queue().enqueue("learn_run", {"run_id": run_id})
    elif body.action == "stop":
        st = await control.set_mode(run_id, "stopping", reason="user")
        if not await _alive(run_id):
            await _set_status(run_id, "stopped", None)
    elif body.action == "speed":
        st = await control.set_speed(run_id, body.speed or 1.0)
    elif body.action == "wrap_up":
        # Stop exploring and generate the tools from what was learned. Generating needs a little budget:
        # when the run is already at its limit, it gets the same small reserve exploring leaves for it.
        from nightskill.agents.orchestrator import reserve_usd

        if r.cost_usd >= r.budget_usd - 0.002:
            async with get_engine().begin() as conn:
                await conn.execute(update(runs).where(runs.c.id == run_id)
                                   .values(budget_usd=round(r.cost_usd + reserve_usd(r.budget_usd), 4)))
        st = await control.wrap_up(run_id)
        await _set_status(run_id, "running", None)
        if not await _alive(run_id) and r.status not in ("done", "stopped"):
            await get_queue().enqueue("learn_run", {"run_id": run_id})
    else:
        raise HTTPException(400, "action must be pause, resume, step, stop, speed or wrap_up")
    return st.__dict__


async def _set_status(run_id: str, status: str, reason: str | None) -> None:
    async with get_engine().begin() as conn:
        await conn.execute(update(runs).where(runs.c.id == run_id).values(status=status, pause_reason=reason))
    await emit(run_id, "run_status", {"status": status, "pause_reason": reason})


class BudgetBody(BaseModel):
    budget_usd: float
    resume: bool = True


@app.post("/api/runs/{run_id}/budget")
async def raise_budget(run_id: str, body: BudgetBody) -> dict[str, Any]:
    async with get_engine().begin() as conn:
        await conn.execute(update(runs).where(runs.c.id == run_id).values(budget_usd=body.budget_usd))
    await emit(run_id, "budget", {"budget_usd": body.budget_usd})
    if body.resume:
        return await run_control(run_id, ControlBody(action="resume"))
    return {"budget_usd": body.budget_usd}


@app.post("/api/runs/{run_id}/generate")
async def generate(run_id: str) -> dict[str, Any]:
    from nightskill.queue.base import get_queue

    async with get_engine().connect() as conn:
        r = (await conn.execute(select(runs).where(runs.c.id == run_id))).first()
    if r is None:
        raise HTTPException(404, "run not found")
    tid = await get_queue().enqueue("generate_outputs", {"run_id": run_id, "app": r.app, "mark_done": True})
    return {"task": tid}


@app.get("/api/runs/{run_id}/events")
async def run_events(run_id: str, after: int = 0, limit: int = 2000, types: str | None = None,
                     tail: int | None = None) -> list[dict[str, Any]]:
    """Events of a run in order. `tail=N` returns only the last N."""
    q = select(events).where(and_(events.c.run_id == run_id, events.c.id > after))
    if types:
        q = q.where(events.c.type.in_(types.split(",")))
    async with get_engine().connect() as conn:
        if tail:
            rows = list(await conn.execute(q.order_by(desc(events.c.id)).limit(tail)))
            rows.reverse()
        else:
            rows = list(await conn.execute(q.order_by(events.c.id).limit(limit)))
        return [_jsonable(r) for r in rows]


@app.get("/api/files/{path:path}")
async def files(path: str) -> FileResponse:
    root = get_settings().data_dir.resolve()
    target = (root / path).resolve()
    if not str(target).startswith(str(root) + "/") or not target.is_file():
        raise HTTPException(404, "file not found")
    return FileResponse(target)


# WebSocket ---------------------------------------------------------------


async def _pump(ws: WebSocket, chan: str) -> None:
    pubsub = get_redis().pubsub()
    await pubsub.subscribe(chan)
    try:
        while True:
            msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=10)
            if msg is None:
                await ws.send_text(json.dumps({"type": "heartbeat"}))
                continue
            await ws.send_text(msg["data"])
    finally:
        await pubsub.unsubscribe(chan)
        await pubsub.aclose()


@app.websocket("/ws/runs/{run_id}")
async def ws_run(ws: WebSocket, run_id: str) -> None:
    await ws.accept()
    try:
        await _pump(ws, channel(run_id))
    except (WebSocketDisconnect, asyncio.CancelledError, RuntimeError):
        pass


@app.websocket("/ws/events")
async def ws_all(ws: WebSocket) -> None:
    await ws.accept()
    try:
        await _pump(ws, GLOBAL_CHANNEL)
    except (WebSocketDisconnect, asyncio.CancelledError, RuntimeError):
        pass


# Memory ------------------------------------------------------------------------


@app.get("/api/memory/l0")
async def l0_list() -> list[dict[str, Any]]:
    from nightskill.memory.l0 import list_all

    return [json.loads(json.dumps(i, default=str)) for i in await list_all()]


@app.get("/api/memory/l0/prompt")
async def l0_prompt(app_name: str | None = Query(None, alias="app")) -> dict[str, str]:
    from nightskill.memory.l0 import render_l0

    return {"text": await render_l0(app_name)}


class L0Body(BaseModel):
    status: str
    text: str | None = None


@app.post("/api/memory/l0/{item_id}")
async def l0_update(item_id: int, body: L0Body) -> dict[str, Any]:
    from nightskill.memory.l0 import set_status

    try:
        item = await set_status(item_id, body.status, by="user", text=body.text)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if item is None:
        raise HTTPException(404, "not found")
    return json.loads(json.dumps(item, default=str))


@app.get("/api/memory/l2")
async def l2_list(app_name: str | None = Query(None, alias="app"), limit: int = 200) -> list[dict[str, Any]]:
    q = select(memory_l2).where(memory_l2.c.status == "active")
    if app_name:
        q = q.where((memory_l2.c.app == app_name) | memory_l2.c.app.is_(None))
    async with get_engine().connect() as conn:
        rows = await conn.execute(q.order_by(desc(memory_l2.c.updated_at)).limit(limit))
        return [_jsonable(r) for r in rows]


@app.get("/api/memory/l2/{item_id}")
async def l2_get(item_id: int) -> dict[str, Any]:
    from nightskill.memory.l2 import get_item

    item = await get_item(item_id)
    if item is None:
        raise HTTPException(404, "not found")
    return json.loads(json.dumps(item, default=str))


@app.get("/api/memory/pages")
async def pages_list(app_name: str = Query(alias="app")) -> list[dict[str, Any]]:
    from nightskill.memory.pages import pages

    return [json.loads(json.dumps(p, default=str)) for p in await pages(app_name)]


@app.get("/api/memory/l3")
async def l3_list(run_id: str | None = None, app_name: str | None = Query(None, alias="app"), limit: int = 300,
                  ids: str | None = None) -> list[dict[str, Any]]:
    q = select(memory_l3)
    if ids:
        q = q.where(memory_l3.c.id.in_([int(i) for i in ids.split(",") if i]))
    if run_id:
        q = q.where(memory_l3.c.run_id == run_id)
    if app_name:
        q = q.where(memory_l3.c.app == app_name)
    async with get_engine().connect() as conn:
        rows = await conn.execute(q.order_by(desc(memory_l3.c.id)).limit(limit))
        return [_jsonable(r) for r in rows]


@app.get("/api/memory/search")
async def memory_search(q: str, app_name: str | None = Query(None, alias="app"), k: int = 10) -> list[dict[str, Any]]:
    from nightskill.memory.l1 import vector_search

    return [json.loads(json.dumps(i, default=str)) for i in await vector_search(q, app_name, k)]


@app.get("/api/memory/grep")
async def memory_grep(pattern: str, app_name: str | None = Query(None, alias="app"), k: int = 20) -> list[dict[str, Any]]:
    from nightskill.memory.l1 import grep_search

    return [json.loads(json.dumps(i, default=str)) for i in await grep_search(pattern, app_name, k)]


@app.get("/api/runs/{run_id}/l1")
async def run_l1(run_id: str) -> dict[str, Any]:
    """Latest L1 view of every agent of a run."""
    async with get_engine().connect() as conn:
        rows = await conn.execute(
            select(events).where(and_(events.c.run_id == run_id, events.c.type == "l1")).order_by(desc(events.c.id)).limit(200)
        )
        latest: dict[str, Any] = {}
        for r in rows:
            latest.setdefault(r.agent_id or "?", _jsonable(r))
    return latest


@app.post("/api/memory/consolidate")
async def memory_consolidate(run_id: str | None = None) -> dict[str, Any]:
    from nightskill.queue.base import get_queue

    return {"task": await get_queue().enqueue("consolidate_l2", {"run_id": run_id})}


@app.post("/api/memory/promote")
async def memory_promote() -> dict[str, Any]:
    from nightskill.queue.base import get_queue

    return {"task": await get_queue().enqueue("promote_l0", {})}


# Learned -------------------------------------------------------------------------


@app.get("/api/apps/{app_name}/graph")
async def app_graph(app_name: str) -> dict[str, Any]:
    from nightskill.agents.graph_store import export_graph

    return json.loads(json.dumps(await export_graph(app_name), default=str))


@app.get("/api/apps/{app_name}/skills")
async def app_skills(app_name: str, retired: bool = False) -> list[dict[str, Any]]:
    """The app's tools from its latest generation; retired=true adds those earlier generations dropped."""
    q = select(skills).where(skills.c.app == app_name)
    if not retired:
        q = q.where(skills.c.status != "retired")
    async with get_engine().connect() as conn:
        rows = await conn.execute(q.order_by(skills.c.status, skills.c.name))
        return [_jsonable(r) for r in rows]


@app.get("/api/apps/{app_name}/outputs")
async def app_outputs(app_name: str) -> dict[str, Any]:
    root = get_settings().outputs_dir / app_name
    if not root.exists():
        return {"exists": False, "files": [], "report": None}
    files = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    report = (root / "report.md").read_text() if (root / "report.md").exists() else None
    server = (root / "mcp_server" / "server.py").read_text() if (root / "mcp_server" / "server.py").exists() else None
    return {"exists": True, "path": str(root), "files": files, "report": report, "server": server}


@app.get("/api/apps/{app_name}/file")
async def app_output_file(app_name: str, path: str) -> dict[str, str]:
    root = (get_settings().outputs_dir / app_name).resolve()
    target = (root / path).resolve()
    if not str(target).startswith(str(root) + "/") or not target.is_file():
        raise HTTPException(404, "file not found")
    return {"path": path, "text": target.read_text(errors="replace")[:400_000]}


@app.get("/api/skill-agents")
async def skill_agents(app_name: str | None = Query(None, alias="app")) -> list[dict[str, Any]]:
    """Coding agents the skills can be installed into, with the commands to run on your own machine."""
    from nightskill.generation.install import AGENTS, host_commands

    return [{"agent": a, **meta, **({"commands": host_commands(app_name, a)} if app_name else {})}
            for a, meta in AGENTS.items()]


class InstallSkillsBody(BaseModel):
    agent: str = "claude"


@app.post("/api/apps/{app_name}/install-skills")
async def install_skills(app_name: str, body: InstallSkillsBody | None = None) -> dict[str, Any]:
    """Copies the skills into a coding agent's skills folder, only when the user asks.

    The API usually runs in a container that cannot see your home folder: then the answer carries the
    commands to run on your machine instead.
    """
    from nightskill.generation.install import AGENTS, host_commands, install

    agent = (body or InstallSkillsBody()).agent
    if agent not in AGENTS:
        raise HTTPException(400, f"unknown agent {agent!r}: use one of {', '.join(AGENTS)}")
    commands = host_commands(app_name, agent)
    try:
        return {**install(app_name, agent=agent), "commands": commands}
    except (FileNotFoundError, PermissionError) as exc:
        return {"agent": agent, "installed": [], "skipped": [], "error": str(exc), "commands": commands,
                "hint": f"Run on your machine, in the nightskill folder: {commands['nightskill']}"}


# Cost ----------------------------------------------------------------------------


@app.get("/api/cost")
async def cost(run_id: str | None = None) -> dict[str, Any]:
    base = select(cost_entries)
    where = cost_entries.c.run_id == run_id if run_id else True
    async with get_engine().connect() as conn:
        def agg(col: Any) -> Any:
            return select(
                col.label("key"), func.count().label("calls"), func.sum(cost_entries.c.input_tokens).label("input_tokens"),
                func.sum(cost_entries.c.output_tokens).label("output_tokens"),
                func.sum(cost_entries.c.cache_read_tokens).label("cache_read_tokens"),
                func.sum(cost_entries.c.cost_usd).label("cost_usd"),
            ).where(where).group_by(col).order_by(desc("cost_usd"))

        out: dict[str, Any] = {}
        for name, col in (("by_run", cost_entries.c.run_id), ("by_agent", cost_entries.c.agent_id),
                          ("by_group", cost_entries.c.group_id), ("by_model", cost_entries.c.model_id),
                          ("by_role", cost_entries.c.role), ("by_alias", cost_entries.c.alias)):
            out[name] = [_jsonable(r) for r in await conn.execute(agg(col))]
        total = (await conn.execute(select(func.coalesce(func.sum(cost_entries.c.cost_usd), 0.0),
                                           func.count()).where(where))).first()
        vision = (await conn.execute(select(func.count()).where(and_(where, cost_entries.c.vision.is_(True))))).scalar_one()
        entries = await conn.execute(base.where(where).order_by(desc(cost_entries.c.id)).limit(300))
        out["entries"] = [_jsonable(r) for r in entries]
        all_time = (await conn.execute(select(func.coalesce(func.sum(cost_entries.c.cost_usd), 0.0)))).scalar_one()
    s = get_settings()
    out["total_usd"] = float(total[0])
    out["calls"] = int(total[1])
    out["vision_calls"] = int(vision)
    out["all_time_usd"] = float(all_time)
    out["global_max_usd"] = s.global_max_usd
    out["langfuse_url"] = f"{s.langfuse_public_url}/project/{s.langfuse_project_id}"
    return out


@app.get("/api/runs/{run_id}/cost/langfuse")
async def cost_langfuse(run_id: str) -> dict[str, Any]:
    from nightskill.observability.langfuse_client import session_cost

    async with get_engine().connect() as conn:
        local = (await conn.execute(select(func.coalesce(func.sum(cost_entries.c.cost_usd), 0.0))
                                    .where(cost_entries.c.run_id == run_id))).scalar_one()
    s = get_settings()
    lf = await session_cost(run_id)
    return {"local_usd": float(local), "langfuse": lf,
            "session_url": f"{s.langfuse_public_url}/project/{s.langfuse_project_id}/sessions/{run_id}"}


# Settings --------------------------------------------------------------------------


@app.get("/api/settings")
async def get_settings_api() -> dict[str, Any]:
    from nightskill.models.router import get_router

    router = get_router(reload=True)
    s = get_settings()
    return {
        "providers": router.all_provider_status(),
        "roles": router.role_table(),
        "settings": {k: getattr(s, k) for k in EDITABLE_SETTINGS},
        "pricing": router.pricing,
        "queue_backend": s.queue_backend,
        "embedding": {"provider": s.embedding_provider, "model": s.embedding_model, "dim": s.embedding_dim},
        "urls": {"langfuse": s.langfuse_public_url, "grafana": s.grafana_url, "api": s.api_url},
        "screen": list(s.screen_size),
        "sessions": browser_sessions.saved(),  # host and counts only, never cookie values
        "credentials": credentials.saved(),  # host and user name only, never the password
    }


class SettingsBody(BaseModel):
    settings: dict[str, Any] | None = None
    roles: dict[str, str] | None = None


@app.put("/api/settings")
async def put_settings(body: SettingsBody) -> dict[str, Any]:
    from nightskill.models.router import ModelRouter

    if body.roles:
        for alias in body.roles.values():
            try:
                ModelRouter.parse_alias(alias)
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc
    try:
        save_overrides(body.settings, body.roles)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return await get_settings_api()


@app.delete("/api/sessions/{host}")
async def delete_session(host: str) -> dict[str, Any]:
    try:
        removed = browser_sessions.delete(host)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if not removed:
        raise HTTPException(404, f"no saved session for {host}")
    return {"ok": True, "sessions": browser_sessions.saved()}


class CredentialBody(BaseModel):
    site: str
    username: str
    password: str


@app.get("/api/credentials")
async def list_credentials() -> dict[str, Any]:
    return {"credentials": credentials.saved()}


@app.put("/api/credentials")
async def put_credential(body: CredentialBody) -> dict[str, Any]:
    if not body.username or not body.password:
        raise HTTPException(400, "a user name and a password are needed")
    try:
        credentials.save(body.site, body.username, body.password)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True, "credentials": credentials.saved()}


@app.delete("/api/credentials/{host}")
async def delete_credential(host: str) -> dict[str, Any]:
    try:
        removed = credentials.delete(host)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if not removed:
        raise HTTPException(404, f"no saved login for {host}")
    return {"ok": True, "credentials": credentials.saved()}


# Questions a run asks you (a site's login, a 2FA code) -----------------------------


class InputBody(BaseModel):
    request_id: str
    action: str = "submit"  # submit | skip
    username: str | None = None
    password: str | None = None
    code: str | None = None
    save: bool = True


@app.get("/api/runs/{run_id}/input")
async def run_input(run_id: str) -> dict[str, Any]:
    return {"input": await human.pending(run_id)}


@app.post("/api/runs/{run_id}/input")
async def answer_input(run_id: str, body: InputBody) -> dict[str, Any]:
    q = await human.pending(run_id)
    if not q or q.get("request_id") != body.request_id:
        raise HTTPException(409, "the run is not waiting for this answer any more")
    data: dict[str, Any] = {"action": "skip" if body.action == "skip" else "submit", "save": body.save}
    if data["action"] == "submit":
        if q.get("kind") == "credentials":
            if not body.username or not body.password:
                raise HTTPException(400, "a user name and a password are needed")
            data |= {"username": body.username, "password": body.password}
        elif q.get("kind") == "otp":
            code = (body.code or "").strip()
            if not code:
                raise HTTPException(400, "the code is empty")
            data["code"] = code
    if not await human.answer(run_id, body.request_id, data):
        raise HTTPException(409, "the run is not waiting for this answer any more")
    return {"ok": True}


@app.get("/api/sandbox/slots")
async def sandbox_slots() -> list[dict[str, Any]]:
    from nightskill.sandbox.pool import configured_slots, current_holders, slot_health

    holders = await current_holders()
    return [{**s.__dict__, "healthy": await slot_health(s), "holder": holders.get(s.name)} for s in configured_slots()]


@app.get("/api/sandbox/slots/{name}/screenshot")
async def sandbox_slot_screenshot(name: str) -> Response:
    """Live view of a slot without noVNC (Windows and macOS host daemons): the UI polls this."""
    from nightskill.drivers.remote import RemoteDriver
    from nightskill.sandbox.pool import configured_slots

    slot = next((s for s in configured_slots() if s.name == name), None)
    if slot is None:
        raise HTTPException(404, "unknown slot")
    drv = RemoteDriver(slot.api_url, timeout=10, token=get_settings().daemon_token)
    try:
        png = await drv.screenshot()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, f"slot {name} did not answer: {type(exc).__name__}") from exc
    finally:
        await drv.close()
    return Response(content=png, media_type="image/png", headers={"Cache-Control": "no-store"})


@app.get("/api/overview")
async def overview() -> dict[str, Any]:
    async with get_engine().connect() as conn:
        counts = {}
        for name, table in (("runs", runs), ("l3", memory_l3), ("l2", memory_l2), ("skills", skills)):
            counts[name] = (await conn.execute(select(func.count()).select_from(table))).scalar_one()
        verified = (await conn.execute(select(func.count()).where(skills.c.status == "verified"))).scalar_one()
    counts["verified_skills"] = verified
    return counts


def static_ui(dist: Path) -> None:  # pragma: no cover - optional single-port mode
    if dist.exists():
        from fastapi.staticfiles import StaticFiles

        app.mount("/", StaticFiles(directory=dist, html=True), name="ui")
