"""The Tools page of the control room: run a tool, run a table with progress, install an app into a coding agent."""

from __future__ import annotations

import asyncio
import json
import stat

import httpx
import pytest
from fastapi import FastAPI

from nightskill.api import tools as API
from nightskill.config import get_settings
from nightskill.generation import install
from tests.test_table_run import entries, tool  # noqa: F401 - the played app


@pytest.fixture
async def client(tool, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(get_settings(), "data_dir", tmp_path / "data")
    monkeypatch.setattr(API, "_runs", {})
    app = FastAPI()
    app.include_router(API.router)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8100") as c:
        yield c


async def finished(c: httpx.AsyncClient, run_id: str) -> dict:
    for _ in range(200):
        if not (state := (await c.get(f"/api/table-runs/{run_id}")).json())["running"]:
            return state
        await asyncio.sleep(0.05)
    raise AssertionError("the table did not end")


async def test_only_the_control_room_of_this_computer_reaches_the_tools(client) -> None:
    for headers in ({"Origin": "https://evil.example"}, {"Origin": "null"}, {"Host": "evil.example:8100"}):
        assert (await client.post("/api/tools/book_add/call", json={"params": {}}, headers=headers)).status_code == 403, headers
        assert (await client.get("/api/tools", headers=headers)).status_code == 403, headers
    for headers in ({}, {"Origin": "http://localhost:5173"}, {"Host": "api:8000", "Origin": "http://localhost:5173"}):
        assert (await client.get("/api/tools", headers=headers)).status_code == 200, headers


async def test_one_call(client, tool) -> None:  # noqa: F811
    assert [t["name"] for t in (await client.get("/api/tools")).json()] == ["book_add"]
    r = await client.post("/api/tools/book_add/call", json={"params": {"date": "2026-12-01", "amount": "3.5", "memo": ""}})
    assert r.json()["result"] == "done" and len(entries(tool)) == 1
    assert "needs amount" in (await client.post("/api/tools/book_add/call", json={"params": {"date": "x"}})).json()["detail"]
    assert (await client.post("/api/tools/nope/call", json={"params": {}})).status_code == 404


async def test_a_table_runs_with_progress_and_is_never_entered_twice(client, tool) -> None:  # noqa: F811
    text = "Date,Total,Memo\n2026-12-01,1.5,a\n2026-12-02,2.5,refuse\n2026-12-03,3.5,b\n2026-12-04,much,c\n"
    up = (await client.post("/api/tables", params={"name": "../bank.csv"}, content=text)).json()
    assert up["name"] == "bank.csv" and up["columns"] == ["Date", "Total", "Memo"] and up["rows"] == 4
    body = {"table": "bank.csv", "columns": {"date": "Date", "memo": "Memo"}}
    r = await client.post("/api/tools/book_add/check-table", json=body)
    assert r.status_code == 400 and "amount" in r.json()["detail"]  # said, not guessed
    body["columns"]["amount"] = "Total"
    plan = (await client.post("/api/tools/book_add/check-table", json=body)).json()
    assert (plan["left"], plan["bad"], plan["problems"][0]["row"]) == (3, 1, 4) and not entries(tool)
    run = (await client.post("/api/tools/book_add/run-table", json=body)).json()
    assert run["total"] == 3
    end = await finished(client, run["id"])
    assert (end["ran"], end["done"], end["failed"], end["error"]) == (3, 2, 1, "")
    assert end["trouble"] == [{"row": 2, "status": "failed", "why": "the app did not take it: no"}] and end["save_in"] == "Book"
    got = await client.get(f"/api/table-runs/{run['id']}/result")
    assert got.status_code == 200 and "the app did not take it" in got.text
    # uploaded again: what was done stays done
    await client.post("/api/tables", params={"name": "bank.csv"}, content=text)
    plan = (await client.post("/api/tools/book_add/check-table", json=body)).json()
    assert (plan["left"], plan["done"]) == (1, 2) and len(entries(tool)) == 2


async def test_one_table_at_a_time_and_stop(client, tool) -> None:  # noqa: F811
    rows = "".join(f"2026-12-01,{n},m{n}\n" for n in range(1, 31))
    await client.post("/api/tables", params={"name": "t.csv"}, content="date,amount,memo\n" + rows)
    body = {"table": "t.csv", "pause": 0.2}
    run = (await client.post("/api/tools/book_add/run-table", json=body)).json()
    assert (await client.post("/api/tools/book_add/run-table", json=body)).status_code == 409
    assert (await client.post("/api/tables", params={"name": "t.csv"}, content="date\n1\n")).status_code == 409
    assert (await client.get(f"/api/table-runs/{run['id']}/result")).status_code == 409
    await asyncio.sleep(0.5)
    await client.post(f"/api/table-runs/{run['id']}/stop")
    end = await finished(client, run["id"])
    assert end["stopped"] == "stopped by you" and end["done"] == len(entries(tool)) < 30


async def test_what_is_no_table_is_refused(client) -> None:
    assert (await client.post("/api/tables", params={"name": "x.exe"}, content="a,b\n1,2\n")).status_code == 400
    assert (await client.post("/api/tables", params={"name": "x.xlsx"}, content="no excel")).status_code == 400
    for name in ("../../etc/passwd", "nope.csv", ".."):
        assert (await client.post("/api/tools/book_add/check-table", json={"table": name})).status_code == 404


async def test_install_into_cursor_keeps_its_other_servers(client, tool, tmp_path, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setenv("HOME", str(tmp_path))
    here = {a["agent"]: a["here"] for a in (await client.get("/api/agents")).json()}
    assert here["cursor"] is False
    assert (await client.post("/api/tools-of/book/connect", json={"agent": "cursor"})).json()["command"]
    f = tmp_path / ".cursor" / "mcp.json"
    f.parent.mkdir(exist_ok=True)
    f.write_text(json.dumps({"mcpServers": {"other": {"url": "https://x.example"}}, "more": 1}))
    f.chmod(0o600)
    skill = tool.folder.parent / "skills" / "book-add"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: book-add\n---\n" + install.MARK)
    for _ in range(2):  # again: replaced, not added twice
        said = (await client.post("/api/tools-of/book/connect", json={"agent": "cursor"})).json()
        assert said["connected"] and said["skills"] == 1 and not said["error"], said
    now = json.loads(f.read_text())
    assert now["more"] == 1 and set(now["mcpServers"]) == {"other", "nightskill-book"}
    assert now["mcpServers"]["nightskill-book"]["args"] == [str(tool.folder / "server.py")]
    assert (tmp_path / ".cursor" / "skills" / "book-add" / "SKILL.md").is_file() and stat.S_IMODE(f.stat().st_mode) == 0o600
    f.write_text("{ // my notes\n}")  # no plain JSON: left as it is, and said
    said = (await client.post("/api/tools-of/book/connect", json={"agent": "cursor"})).json()
    assert not said["connected"] and "was not changed" in said["error"] and f.read_text().startswith("{ // my")


async def test_openclaw_gets_one_skill_for_the_whole_app(client, tool, tmp_path, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setenv("HOME", str(tmp_path))
    for name in ("OPENCLAW_STATE_DIR", "OPENCLAW_HOME", "OPENCLAW_PROFILE", "OPENCLAW_CONFIG_PATH"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr("shutil.which", lambda name: None)
    (tmp_path / ".openclaw").mkdir()
    said = (await client.post("/api/tools-of/book/connect", json={"agent": "openclaw"})).json()
    assert said["skills"] == 1 and said["command"].startswith("openclaw mcp add nightskill-book ")
    text = (tmp_path / ".openclaw" / "skills" / "nightskill-book" / "SKILL.md").read_text()
    assert "`book_add`" in text and "`nightskill-book` MCP server" in text
