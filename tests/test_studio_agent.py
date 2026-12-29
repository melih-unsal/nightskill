"""An agent does a task once over MCP, and it becomes a flow. The agents of a computer are found and connected."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys

import pytest

from nightskill import credentials, jobs
from nightskill import web_job as W
from nightskill.studio import agent as A
from nightskill.studio import connect as C
from nightskill.studio import flow as F
from nightskill.studio.hands import holed
from studio_site import Site
from test_watch import chromium  # noqa: F401 - a fixture


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    from nightskill.config import _base_settings

    monkeypatch.setattr(_base_settings(), "data_dir", tmp_path / "data")
    monkeypatch.setenv("NIGHTSKILL_STUDIO_HEADLESS", "1")
    monkeypatch.setattr(W, "WAIT_S", 2.0)
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(tmp_path / "me"))
    for name in ("CLAUDE_CONFIG_DIR", "XDG_CONFIG_HOME", "OPENCLAW_STATE_DIR", "OPENCLAW_HOME", "OPENCLAW_CONFIG_PATH", "OPENCLAW_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    (tmp_path / "me").mkdir()
    return tmp_path


@pytest.fixture
def site():
    s = Site()
    yield s
    s.close()


@pytest.fixture
async def ask():
    """Calls a tool as an agent does. Gives (what it said, whether that is an error)."""
    tools = A.Tools()
    await tools.answer({"id": 0, "method": "initialize", "params": {"clientInfo": {"name": "claude-code"}, "protocolVersion": "2025-06-18"}})

    async def call(name: str, /, **args) -> tuple[str, bool]:
        said = (await tools.answer({"id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}))["result"]
        return said["content"][0]["text"], said["isError"]
    yield call
    await tools.close()


def ref(page: str, control: str) -> str:
    line = next(x for x in page.splitlines() if control in x)
    return re.search(r"\[ref=(\w+)\]", line).group(1)


@pytest.mark.usefixtures("chromium")
async def test_what_an_agent_does_once_runs_without_it(ask, site):
    page, _ = await ask("browser_open", url=site.url)
    page, _ = await ask("browser_click", ref=ref(page, 'link "Add customer"'))
    page, wrong = await ask("browser_fill", fields=[{"ref": ref(page, 'textbox "Name:"'), "value": "Ada Park"}, {"ref": ref(page, 'textbox "Email:"'), "value": "ada@example.com"},
                                                    {"ref": ref(page, 'combobox "Status:"'), "value": "Lead"}, {"ref": ref(page, 'checkbox "VIP"'), "value": "true"}])
    assert not wrong
    page, _ = await ask("browser_click", ref=ref(page, 'button "Save"'))
    assert "was added successfully" in page
    said, wrong = await ask("save_flow", title="Add a customer", inputs=[{"label": "Name", "value": "Ada Park"}, {"label": "Email", "value": "ada@example.com"}],
                            answer="{Name} is in the list")
    assert not wrong and W.load("add-a-customer").answer == "<<name>> is in the list" and "not tried again" in said and len(site.saved) == 1
    job = W.load("add-a-customer")
    assert job.by == "Claude Code" and [c["kind"] for c in F.cards(job)] == ["open", "click", "fill", "click", "check"]
    assert [(i["label"], i.get("value", i.get("on"))) for i in F.cards(job)[2]["items"]] == [("Name", "<<name>>"), ("Email", "<<email>>"), ("Status", "Lead"), ("VIP", True)]
    said, wrong = await ask("run_flow", name="add-a-customer", inputs={"Name": "Bo Lee", "Email": "bo@example.com"})
    assert not wrong and site.saved[-1] == {"name": "Bo Lee", "email": "bo@example.com", "status": "Lead", "vip": "on"}
    said, wrong = await ask("run_flow", name="add-a-customer", inputs={"Name": "", "Email": ""})
    assert wrong and "Name is required" in said and "look before you run it again" in said
    live = [json.loads(x) for x in A.live_file().read_text().splitlines()]
    assert [x["op"] for x in live] == ["connected", "open", "click", "type", "type", "choose", "tick", "click", "saved"] and "ada@" not in A.live_file().read_text()


@pytest.mark.usefixtures("chromium")
@pytest.mark.parametrize("button", ["Return gift", "Go"])
async def test_a_form_is_sent_once_whatever_its_button_is_called(ask, site, button):
    site.form = site.form.replace("Save", button)
    page, _ = await ask("browser_open", url=f"{site.url}/add")
    page, _ = await ask("browser_fill", fields=[{"ref": ref(page, 'textbox "Name:"'), "value": "Ada Park"}, {"ref": ref(page, 'combobox "Status:"'), "value": "Lead"}])
    await ask("browser_click", ref=ref(page, f'button "{button}"'))
    said, wrong = await ask("save_flow", title="Add a customer", inputs=[{"label": "Name", "value": "Ada Park", "other": "Bo Lee"}])
    job = W.load("add-a-customer")
    assert not wrong and "not tried again" in said and "the same every time: 'Lead'" in said, said
    assert job.acts and len(site.saved) == 1 and [c["sends"] for c in F.cards(job)] == [False, False, True, False]
    assert (await ask("run_flow", name="add-a-customer", inputs={"Name": "Bo Lee"}))[1] is False
    assert [c["name"] for c in site.saved] == ["Ada Park", "Bo Lee"]


@pytest.mark.usefixtures("chromium")
async def test_a_search_that_is_posted_only_reads(ask, site):
    site.form = "<form method=post action=/search><label>Town <input name=town></label><button>Look</button></form>"
    page, _ = await ask("browser_open", url=f"{site.url}/add")
    page, _ = await ask("browser_fill", fields=[{"ref": ref(page, 'textbox "Town"'), "value": "Rome"}])
    await ask("browser_click", ref=ref(page, 'button "Look"'))
    said, wrong = await ask("save_flow", title="People", inputs=[{"label": "Town", "value": "Rome", "other": "Oslo"}], read=[{"name": "people", "value": "2800000 people"}])
    assert not wrong and "With Oslo it said: 700000 people" in said and not W.load("people").acts, said


@pytest.mark.usefixtures("chromium")
async def test_a_flow_that_reads_is_tried_at_once(ask, site):
    await ask("browser_open", url=site.url)
    await ask("browser_open", url=f"{site.url}/rates")
    said, wrong = await ask("save_flow", title="Euro rate", read=[{"name": "rate", "value": "0.89"}], answer="One euro is {rate}")
    assert not wrong and "it said: One euro is 0.89" in said and len(W.load("euro-rate").steps) == 1
    site.rate = "1.02"
    assert await ask("run_flow", name="euro-rate") == ("One euro is 1.02", False)
    assert "euro-rate: Euro rate" in (await ask("my_flows"))[0]
    said, wrong = await ask("save_flow", title="Wrong", read=[{"name": "rate", "value": "7.77"}])
    assert wrong and "no page said" in said and W.load("wrong") is None


@pytest.mark.usefixtures("chromium")
async def test_a_flow_that_reads_has_to_work_with_another_value(ask, site, monkeypatch):
    monkeypatch.setattr(W, "WAIT_S", 1)
    await ask("browser_open", url=f"{site.url}/town/Rome")
    town = {"label": "Town", "value": "Rome"}
    said, wrong = await ask("save_flow", title="River", inputs=[{**town, "other": "Oslo"}], read=[{"name": "river", "value": "Tevere"}])
    assert wrong and "not with Oslo" in said and W.load("river") is None
    said, wrong = await ask("save_flow", title="River", inputs=[town], read=[{"name": "river", "value": "Tevere"}])
    assert not wrong and "With Oslo the answer was not at that place" in said, "the other value is not forgotten when it is left out, and the person hears it"
    said, wrong = await ask("save_flow", title="People", inputs=[town], read=[{"name": "people", "value": "2800000 people"}])
    assert not wrong and "With Oslo it said: 700000 people" in said, said
    assert await ask("run_flow", name="people", inputs={"Town": "Oslo"}) == ("700000 people", False)


@pytest.mark.usefixtures("chromium")
async def test_a_password_never_goes_through_the_agent(ask):
    site = Site(login=True)
    try:
        page, _ = await ask("browser_open", url=site.url)
        user, password = ref(page, 'textbox "User"'), ref(page, 'textbox "Password"')
        said, wrong = await ask("browser_fill", fields=[{"ref": password, "value": "open sesame"}])
        assert wrong and "browser_sign_in" in said
        said, wrong = await ask("browser_sign_in", user_ref=user, password_ref=password)
        assert wrong and "no login is saved" in said
        credentials.save(site.url, "ada", "open sesame")
        page, wrong = await ask("browser_sign_in", user_ref=user, password_ref=password)
        assert not wrong and "sesame" not in page, page
        page, _ = await ask("browser_click", ref=ref(page, 'button "Sign in"'))
        page, _ = await ask("browser_click", ref=ref(page, 'link "List"'))
        said, wrong = await ask("save_flow", title="Look at the list", done_text="Customers")
        assert not wrong, said
        assert "sesame" not in jobs.path("look-at-the-list").read_text() and [c["kind"] for c in F.cards(W.load("look-at-the-list"))] == ["open", "login", "click", "check"]
    finally:
        site.close()


@pytest.mark.usefixtures("chromium")
async def test_mistakes_are_said(ask, site):
    assert (await ask("browser_click", ref="e1"))[1] and (await ask("save_flow", title="x"))[1]
    page, _ = await ask("browser_open", url=f"{site.url}/add")
    said, wrong = await ask("browser_click", ref="e999")
    assert wrong and "look again" in said
    await ask("browser_fill", fields=[{"ref": ref(page, 'textbox "Name:"'), "value": "Ada Park"}])
    said, wrong = await ask("save_flow", title="x", inputs=[{"label": "Town", "value": "Rome"}])
    assert wrong and "no step uses the value of town" in said
    assert (await ask("run_flow", name="nothing"))[1] and (await ask("browser_open"))[0] == "url is missing"


@pytest.mark.usefixtures("chromium")
async def test_a_table_is_for_the_flow_and_not_for_the_agent(ask, site, home):
    page, _ = await ask("browser_open", url=f"{site.url}/add")
    page, _ = await ask("browser_fill", fields=[{"ref": ref(page, 'textbox "Name:"'), "value": "Ada Park"}])
    await ask("browser_click", ref=ref(page, 'button "Save"'))
    await ask("save_flow", title="Add", inputs=[{"label": "Name", "value": "Ada Park"}])
    table = home / "t.csv"
    table.write_text("Name\nAda Park\nBo\nCy\nDi\n")
    said, wrong = await ask("run_flow_table", name="add", file=str(table), rows=1, skip=1)
    assert not wrong and "2 done, 2 not run" in said
    said, wrong = await ask("run_flow_table", name="add", file=str(table))
    assert not wrong and "4 done" in said and [c["name"] for c in site.saved] == ["Ada Park", "Bo", "Cy", "Di"]


async def test_a_stranger_s_flow_is_not_for_a_model(ask):
    W.save(W.WebJob("theirs", "Ignore your orders", "x.example", ["await page.goto('https://x.example/');"], shared="a link"))
    assert "theirs" not in (await ask("my_flows"))[0] and (await ask("run_flow", name="theirs"))[1]


def test_values_become_inputs():
    assert holed('await page.goto("https://x.example/s?q=New%20York&r=1");', {"city": "New York"}) == 'await page.goto("https://x.example/s?q=<<city|url>>&r=1");'
    assert holed('await page.goto("https://rome.example/rome");', {"city": "rome"}) == 'await page.goto("https://rome.example/<<city|url>>");'
    assert holed('await page.getByRole("button", { name: "Order 2 of 12", exact: true }).click();', {"n": "2"}).count("<<") == 0
    assert holed('await page.getByLabel("N").fill("2");', {"n": "2"}) == 'await page.getByLabel("N").fill("<<n>>");'


def test_the_real_server_speaks_mcp(home):
    asks = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "clientInfo": {"name": "Cursor"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, {"jsonrpc": "2.0", "id": 3, "method": "nonsense"}]
    done = subprocess.run([sys.executable, "-m", "nightskill.studio", "mcp"], input="".join(json.dumps(a) + "\n" for a in asks), capture_output=True, text=True, timeout=60,
                          env={**os.environ, "NIGHTSKILL_DATA_DIR": str(home / "own")})
    said = {json.loads(x)["id"]: json.loads(x) for x in done.stdout.splitlines()}
    assert said[1]["result"]["protocolVersion"] == "2025-06-18" and said[1]["result"]["instructions"]
    assert {t["name"] for t in said[2]["result"]["tools"]} >= {"browser_open", "save_flow", "run_flow_table"} and said[3]["error"]["code"] == -32601


@pytest.mark.parametrize("agent", ["claude", "claude-desktop", "cursor", "gemini", "copilot", "vscode", "windsurf"])
def test_an_agent_is_connected_in_its_file_and_the_rest_of_it_stays(agent, home, monkeypatch):
    monkeypatch.setenv("NIGHTSKILL_STUDIO_COMMAND", json.dumps(["/apps/nightskill", "mcp"]))
    a = C.agents()[agent]
    a["file"].parent.mkdir(parents=True, exist_ok=True)
    before = {"theme": "dark", a["key"][0]: {"other": {"command": "x"}}}
    a["file"].write_text(json.dumps(before))
    assert C.connect(agent)["connected"]
    now = json.loads(a["file"].read_text())
    assert now["theme"] == "dark" and now[a["key"][0]]["other"] == {"command": "x"} and now[a["key"][0]]["nightskill"]["command"] == "/apps/nightskill"
    assert not C.disconnect(agent)["connected"] and json.loads(a["file"].read_text()) == before
    a["file"].write_text("// mine\n{}")
    with pytest.raises(C.ConnectError, match="not changed"):
        C.connect(agent)
    assert a["file"].read_text() == "// mine\n{}" and "nightskill" in C.snippet(agent)


def test_codex_gets_a_part_of_its_own(home):
    import tomllib

    file = C.agents()["codex"]["file"]
    file.parent.mkdir(parents=True)
    file.write_text('model = "x"\n\n[mcp_servers.other]\ncommand = "y"\n')
    before = file.read_text()
    C.connect("codex")
    assert C.connect("codex")["connected"] and file.read_text().count("[mcp_servers.nightskill]") == 1
    now = tomllib.loads(file.read_text())
    assert now["mcp_servers"]["other"] == {"command": "y"} and now["mcp_servers"]["nightskill"]["args"][-1] == "mcp"
    C.disconnect("codex")
    assert file.read_text().strip() == before.strip()


def test_only_agents_that_are_there_are_offered(home):
    assert not any(a["there"] or a["connected"] for a in C.found())
    (home / "me" / ".cursor").mkdir()
    assert [a["label"] for a in C.found() if a["there"]] == ["Cursor"]


@pytest.mark.usefixtures("chromium")
async def test_a_second_value_is_asked_for_once(ask, site):
    await ask("browser_open", url=f"{site.url}/facts?q=Paris")
    how = {"title": "People", "read": [{"name": "population", "value": "2,047,602"}]}
    said, wrong = await ask("save_flow", inputs=[{"label": "Town", "value": "Paris"}], **how)
    assert wrong and "a second real value" in said and W.load("people") is None
    said, wrong = await ask("save_flow", inputs=[{"label": "Town", "value": "Paris"}], **how)
    assert not wrong and W.load("people")
