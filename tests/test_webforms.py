"""A web app's lists, records and forms: found by their links, proven by changing a record and putting it back, and
turned into tools without a model call. The app is a small help desk kept in memory."""

import asyncio
import json
import re
from urllib.parse import parse_qsl, quote, urlparse

import pytest

from nightskill.agents import webforms as W
from nightskill.drivers.base import Action, ActionResult, Element, Snapshot
from nightskill.generation import webforms as G
from nightskill.generation.specs import Param, Step, ToolSpec
from nightskill.runtime import ns_runtime as rt

STATUS = ["Open", "Closed"]


class Desk:
    """/ lists the sections, /tickets/ the tickets (search, status links), /tickets/N/ a ticket's form, /tickets/new
    adds one, /users/ the users. With `edit_links` every row has the same link "Edit", to /tickets/edit?id=N. A title of more than 40 letters is refused and nothing is saved."""

    def __init__(self, edit_links=False) -> None:
        self.edit_links = edit_links
        self.tickets = {1: ["Printer on fire", "Open", "3", False], 2: ["No coffee", "Closed", "1", True], 3: ["Slow wifi", "Open", "2", False]}
        self.url, self.typed, self.scrolled, self.log, self.posts = "/", {}, 0, [], []

    def _id(self):
        u = urlparse(self.url)
        return int(dict(parse_qsl(u.query))["id"] if u.path == "/tickets/edit" else u.path.split("/")[2])

    def _rows(self):
        q = dict(parse_qsl(urlparse(self.url).query))
        return [(n, t) for n, t in self.tickets.items() if q.get("q", "").lower() in t[0].lower() and q.get("status", t[1]) == t[1]]

    def page(self) -> tuple[str, list[dict], list[dict], list[str]]:
        path, els, tables = urlparse(self.url).path, [], []

        def add(role, name, at, value=None, states=(), **attrs):
            els.append(Element(id=f"e{len(els)}", role=role, name=name, value=value, states=list(states), actions=["click"],
                               path=at, attrs={k: v for k, v in attrs.items() if v}))
        for i, (n, h) in enumerate([("Tickets", "/tickets/"), ("Users", "/users/"), ("Log out", "/logout"), ("Delete all", "/tickets/delete")]):
            add("link", n, f"nav0/a{i}", href=h)
        title = "Help desk"
        if path == "/":
            tables = [{"columns": ["Section", "What"], "rows": [["Tickets", "all"], ["Users", "who"]]}]
            add("link", "Open" if self.edit_links else "Tickets", "main0/table0/tbody0/tr0/a0", href="/tickets/")
            add("link", "Open" if self.edit_links else "Users", "main0/table0/tbody0/tr1/a0", href="/users/")
        elif path == "/tickets/":
            title, rows = "Tickets | Help desk", self._rows()
            add("textbox", "", "main0/form0/input0", "", ["editable"], css="#q", search="1")
            for i, s in enumerate(STATUS):
                add("link", s, f"main0/ul0/li{i}/a0", href=f"/tickets/?status={s}")
            add("link", "Title up", "main0/a9", href="/tickets/?sort=title")
            add("link", "New ticket", "main0/a1", href="/tickets/new")
            tables = [{"columns": ["", "TITLE", "STATUS", "HOURS"], "rows": [["", t[0], t[1], t[2]] for _, t in rows]}]
            for i, (n, t) in enumerate(rows):
                name, href = ("Edit", f"/tickets/edit?id={n}") if self.edit_links else (t[0], f"/tickets/{n}/")
                add("link", name, f"main0/table0/tbody0/tr{i}/a0", href=href, context=" ".join(t[:3]))
        elif path == "/users/":
            title = "Users | Help desk"
            tables = [{"columns": ["Name", "Admin"], "rows": [["root", "yes"]]}]
            add("link", "root", "main0/table0/tbody0/tr0/a0", href="/users/1/")
        else:
            t = {"/tickets/new": ["", STATUS[0], "", False], "/users/1/": ["root", STATUS[0], "", True]}.get(path) or \
                self.tickets[self._id()]
            title = "New ticket | Help desk" if path.endswith("new") else f"{t[0]} | Help desk"
            t = [self.typed.get(k, v) for k, v in zip(("#title", "#status", "#hours", "#urgent"), t)]
            add("textbox", "Title:", "main0/form0/input0", t[0], ["editable"], css="#title", required="1")
            add("combobox", "Status:", "main0/form0/select0", t[1], css="#status", options=" | ".join(STATUS))
            add("textbox", "Hours:", "main0/form0/input1", t[2], ["editable"], css="#hours", type="number")
            add("checkbox", "Urgent", "main0/form0/input2", None, ["checked"] if t[3] else [], css="#urgent")
            add("textbox", "Closed by:", "main0/form0/input4", "", ["editable", "insensitive"], css="#by")
            add("textbox", "Password:", "main0/form0/input3", "secret", ["editable"], css="#pw", type="password")
            add("textbox", "notes-0-text", "main0/form0/table0/tbody0/tr0/input0", "hi", ["editable"], css="#n0")
            if self.scrolled:
                add("button", "Save", "main0/form0/button0", css="#save")
                add("button", "Delete", "main0/form0/button1")
        return title, els, tables

    def snap(self) -> Snapshot:
        title, els, tables = self.page()
        return Snapshot(app="desk", driver="fake", platform="web", url="http://127.0.0.1:9" + self.url, window_title=title,
                        windows=[title], elements=els, tables=tables, texts=[title])

    def _open(self, url):
        self.url, self.typed, self.scrolled = url, {}, 0

    def act(self, a: dict) -> dict:
        kind, sel, text = a["kind"], a.get("selector") or {}, a.get("text")
        self.log.append(f"{kind} {text or sel.get('name') or a.get('keys')}")
        if kind == "navigate":
            self._open(text)
        elif kind == "scroll":
            self.scrolled += 1
        elif kind == "key" and "#q" in self.typed:
            self._open(f"/tickets/?q={quote(self.typed['#q'])}")
        elif kind != "key":
            was, self.scrolled = self.scrolled, 1  # a control is found by its selector wherever the page is scrolled
            els = self.page()[1]
            self.scrolled = was
            el = next((e for e in els if sel.get("css") and e.attrs.get("css") == sel["css"]), None) or next(
                (e for e in els if e.role == sel["role"] and e.name == sel["name"]), None)
            if el is None:
                return {"ok": False, "error": "element not found in the current page"}
            css = el.attrs.get("css")
            if el.role == "link":
                self._open(el.attrs["href"])
            elif el.role == "checkbox":
                self.typed[css] = "checked" not in el.states
            elif kind in ("type", "select"):
                self.typed[css] = text
            elif css == "#save":
                self._save()
            return {"ok": True, "target": json.loads(el.model_dump_json())}
        return {"ok": True}

    def _save(self):
        path = urlparse(self.url).path
        n = max(self.tickets) + 1 if path.endswith("new") else self._id()
        old = self.tickets.get(n, ["", STATUS[0], "", False])
        new = [self.typed.get(k, v) for k, v in zip(("#title", "#status", "#hours", "#urgent"), old)]
        self.posts.append(path)
        if new[0] and len(new[0]) <= 40:
            self.tickets[n] = new
            self._open("/tickets/")


class Driver:
    def __init__(self, desk):
        self.desk = desk

    async def snapshot(self):
        return self.desk.snap()

    async def act(self, action: Action):
        r = self.desk.act(action.model_dump())
        return ActionResult(ok=r["ok"], error=r.get("error"))


@pytest.fixture
def desk(monkeypatch):
    real = asyncio.sleep
    monkeypatch.setattr(W.asyncio, "sleep", lambda s: real(0))
    return Desk()


def _find(desk, **kw):
    return asyncio.run(W.discover(Driver(desk), "http://127.0.0.1:9/", **kw))


def _learn(desk):
    lists = _find(desk)
    asyncio.run(W.prove(Driver(desk), lists))
    return lists


def test_lists_records_and_forms_are_found_without_submitting_anything(desk):
    before = json.dumps(desk.tickets)
    lists = {x.subject: x for x in _find(desk)}
    assert set(lists) == {"ticket", "user"}  # the front page's table of sections is no list of records
    t = lists["ticket"]
    assert (t.path, t.item_column, t.item, t.finds_item) == ("/tickets/", "TITLE", "Printer on fire", True)
    assert [(f.name, f.options, f.sample) for f in t.filters] == [("status", ["Open", "Closed"], "Open")]  # sorting is no filter
    # The Save button was below the screen, the password is left out, and so are the fields of the notes in the form.
    assert [f.key for f in t.edit.fields] == ["Title", "Status", "Hours", "Urgent", "Closed by"] and t.edit.save == "Save"
    assert t.create.path == "/tickets/new"
    assert json.dumps(desk.tickets) == before and desk.posts == []
    assert not any("logout" in x or "delete" in x.lower() for x in desk.log)


def test_every_field_is_proven_and_the_record_is_put_back(desk):
    before = {n: list(t) for n, t in desk.tickets.items()}
    lists = {x.subject: x for x in _learn(desk)}
    fields = {f.key: f for f in lists["ticket"].edit.fields}
    assert {k: f.proven for k, f in fields.items()} == {
        "Title": "Printer on fire two", "Status": "Closed", "Hours": "4", "Urgent": "on", "Closed by": None}
    assert fields["Closed by"].why == "greyed out"
    assert {n: t for n, t in desk.tickets.items() if n in before} == before
    assert lists["ticket"].create.works and re.fullmatch(r"Test title \d{6}", lists["ticket"].create.made["Title"])
    # Who may use the app is not tried out: it could lock the run out.
    assert not any(p.startswith("/users") for p in desk.posts) and all(f.proven is None for f in lists["user"].edit.fields)


def test_one_refused_value_does_not_cost_the_other_fields(desk):
    desk.tickets[1][0] = "Printer on fire in the big meeting room"  # " two" makes it too long
    t = next(x for x in _learn(desk) if x.subject == "ticket")
    fields = {f.key: f for f in t.edit.fields}
    assert fields["Title"].proven is None and "did not keep" in fields["Title"].why
    assert fields["Status"].proven == "Closed" and fields["Hours"].proven == "4"


def test_a_rule_of_the_goal_and_a_public_address(desk):
    assert "ticket" not in {x.subject for x in _find(desk, rules=['Never open "Tickets"'])}
    assert W.private("http://127.0.0.1:8000/admin/") and W.private("http://localhost/") and W.private("http://10.0.0.7/x")
    assert not W.private("http://8.8.8.8/") and not W.private("https://no-such-host.invalid/")


@pytest.fixture
def call(desk, monkeypatch):
    lists = _learn(desk)
    tools = {t.name: t for t in G.web_tools(lists, "desk")}
    monkeypatch.setenv("NIGHTSKILL_READ_SETTLE", "0")
    monkeypatch.setenv("NIGHTSKILL_STEP_DELAY", "0")
    monkeypatch.setattr(rt.time, "sleep", lambda s: None)
    monkeypatch.setattr(rt, "snapshot", lambda: json.loads(desk.snap().model_dump_json()))

    def act(action, wait=None):
        r = desk.act(action)
        if not r["ok"]:
            raise rt.ToolError(r["error"])
        return r
    monkeypatch.setattr(rt, "_act", act)

    def run(name, **params):
        spec = tools[name].model_dump()
        return rt.run_steps(rt.chosen(spec, rt.prepared(spec), params), params)
    return tools, run


def test_the_tools_list_read_change_and_add_records(desk, call):
    tools, run = call
    assert list(tools) == ["desk_list_tickets", "desk_read_ticket", "desk_set_ticket", "desk_add_ticket", "desk_list_users", "desk_read_user"]
    assert {p.name: p.optional for p in tools["desk_add_ticket"].params} == {"title": False, "status": True, "hours": True}
    assert next(p for p in tools["desk_list_tickets"].params if p.name == "status").options == STATUS
    assert [r["title"] for r in json.loads(run("desk_list_tickets", status="Closed"))] == ["No coffee"]
    assert [r["title"] for r in json.loads(run("desk_list_tickets", search="wifi"))] == ["Slow wifi"]
    run("desk_set_ticket", item="Slow wifi", hours=8, urgent=True)
    assert desk.tickets[3] == ["Slow wifi", "Open", "8", True]
    assert rt._changes == ["Hours: 2 -> 8", "Urgent: off -> on"]
    read = json.loads(run("desk_read_ticket", item="Slow wifi"))
    assert read == {"Title": "Slow wifi", "Status": "Open", "Hours": "8", "Urgent": True, "Closed by": ""}  # no password
    run("desk_add_ticket", title="Lost badge", status="Closed")
    assert ["Lost badge", "Closed", "", False] in desk.tickets.values()


def test_two_records_of_one_name_are_never_mixed_up(desk, call):
    _, run = call
    desk.tickets[9] = ["Slow wifi", "Closed", "77", False]
    before = {n: list(t) for n, t in desk.tickets.items()}
    with pytest.raises(rt.ToolError, match="2 records match 'Slow wifi', nothing was opened or changed: Slow wifi Open 2; Slow wifi Closed 77"):
        run("desk_set_ticket", item="Slow wifi", hours=5)
    with pytest.raises(rt.ToolError, match="no record 'Users'"):  # a link of the menu is no record
        run("desk_set_ticket", item="Users", hours=5)
    assert desk.tickets == before
    link = rt.record_link(json.loads(_list(desk).model_dump_json())["elements"], "Closed 77")
    assert link["attrs"]["href"] == "/tickets/9/"


def _list(desk):
    desk._open("/tickets/")
    return desk.snap()


def test_the_generated_tests_show_an_effect(desk, call):
    tools, run = call
    for t in tools.values():
        for case in t.tests:
            args = {a.name: a.value for a in case.args}
            if case.check:
                look = {a.name: a.value for a in case.check.args}
                assert case.check.expect_contains not in run(case.check.tool, **look)
                run(t.name, **args)
                assert case.check.expect_contains in run(case.check.tool, **look), t.name
            else:
                assert case.expect_contains in run(t.name, **args), t.name


def test_a_model_s_tool_for_one_field_gives_way(call):
    tools = list(call[0].values())

    def tool(name, field="Status:", more=()):
        return ToolSpec(name=name, description="", returns="", params=[Param(name="x", type="string", description="")], steps=[
            Step(op="select", role="combobox", name=field, text="{x}"), *more, Step(op="click", role="button", name="Save")])
    assert G.covered(tool("desk_change_ticket_status"), tools) == "desk_set_ticket"
    assert G.covered(tool("desk_change_ticket_owner", "Owner:"), tools) is None
    assert G.covered(tool("desk_create_ticket"), tools) == "desk_add_ticket"
    assert G.covered(tool("desk_change_invoice_status"), tools) is None


def test_what_records_are_called():
    assert [W.subject_of(p) for p in ("/admin/crm/customer/", "/companies/", "/app/orders/list", "/boxes")] == [
        "customer", "company", "order", "box"]
    assert W.subject_of("/", "Open invoices | Shop") == "open_invoice"


def test_a_list_whose_rows_all_have_the_same_edit_link(monkeypatch):
    real = asyncio.sleep
    monkeypatch.setattr(W.asyncio, "sleep", lambda s: real(0))
    desk = Desk(edit_links=True)
    lists = _learn(desk)
    assert [x.subject for x in lists] == ["ticket", "user"]  # the front page, whose rows say "Open", is no list
    t = lists[0]
    assert (t.item, t.item_column, t.row_link, t.record) == ("Printer on fire", "TITLE", "Edit", "/tickets/edit?id=1")
    assert {f.key for f in t.edit.fields if f.proven} == {"Title", "Status", "Hours", "Urgent"} and t.create.works
    assert desk.tickets[1] == ["Printer on fire", "Open", "3", False]
    opens = next(s for s in G.read_tool(t, "desk").steps if s.record)
    assert (opens.name, opens.text) == ("{item}", "Edit")
    desk.tickets = {1: ["Lamp", "Open", "3", False], 2: ["Lamp tall", "Open", "1", False], 3: ["Bulb", "Open", "1", False], 4: ["Bulb", "Closed", "1", False]}
    page = json.loads(_list(desk).model_dump_json())

    def find(item):
        return rt.record_link(page["elements"], item, "Edit", page["tables"])
    assert find("Lamp")["attrs"]["href"] == "/tickets/edit?id=1" and find("Nobody") is None  # never "Lamp tall"
    with pytest.raises(rt.ToolError, match="2 records match 'Bulb'"):
        find("Bulb")


@pytest.mark.parametrize("edit_links", [False, True])
def test_two_records_of_one_name_do_not_cost_the_list(monkeypatch, edit_links):
    real = asyncio.sleep
    monkeypatch.setattr(W.asyncio, "sleep", lambda s: real(0))
    desk = Desk(edit_links)
    desk.tickets = {1: ["Bulb", "Open", "3", False], 2: ["Bulb", "Open", "1", False], 3: ["Lamp", "Closed", "2", False], 4: ["Fan", "Open", "2", False]}
    t = next(x for x in _learn(desk) if x.subject == "ticket")
    assert (t.item, t.item_column, t.first["HOURS"]) == ("Lamp", "TITLE", "2")  # learned on a record that is told apart
    assert t.edit.path.endswith("3/" if not edit_links else "id=3") and sum(f.proven is not None for f in t.edit.fields) == 4


def test_a_second_run_does_not_take_the_first_one_s_record_for_its_own():
    assert W._new("nightskill.test@example.com", "123456") == "nightskill.test123456@example.com"
    assert W._new("Test title", "123456") == "Test title 123456" and W._new("2", "123456") == "2"
    f = W.FormField(key="Email", label="Email:", role="textbox", kind="email", proven="nightskill.test123456@example.com")
    assert G._another(f) == "nightskill.check123456@example.com"


@pytest.mark.parametrize("url,account,submits", [("http://127.0.0.1:9/", False, True), ("http://8.8.8.8/", False, False),
                                                 ("http://127.0.0.1:9/", True, False)])
def test_forms_are_submitted_only_on_a_private_app_and_never_in_an_account(desk, monkeypatch, url, account, submits):
    import contextlib
    from types import SimpleNamespace

    from nightskill.agents import orchestrator as orch

    driver = Driver(desk)

    async def nothing(*a, **k):
        return {"ok": True}
    driver.launch = nothing

    @contextlib.asynccontextmanager
    async def acquire(**_):
        yield SimpleNamespace(name="s"), driver
    monkeypatch.setattr(orch, "get_pool", lambda: SimpleNamespace(acquire=acquire))
    for name in ("emit", "_launch_with_retries", "ensure_run_access", "ensure_run_login", "_settled"):
        monkeypatch.setattr(orch, name, nothing)
    monkeypatch.setattr(orch.l3, "write", nothing)
    monkeypatch.setattr(orch, "account_mode", lambda: account)
    before = {n: list(t) for n, t in desk.tickets.items()}
    seen = asyncio.run(orch.survey_app("r", {"name": "desk", "kind": "web", "url": url}, None))
    ticket = next(x for x in seen["lists"] if x["subject"] == "ticket")
    assert bool(desk.posts) is submits and ticket["create"]["works"] is submits
    assert {n: t for n, t in desk.tickets.items() if n in before} == before
    names = {t.name for t in G.web_tools([W.WebList.model_validate(x) for x in seen["lists"]], "d")}
    assert {"d_list_tickets", "d_read_ticket"} <= names and ({"d_set_ticket", "d_add_ticket"} <= names) is submits
    text = orch.forms_text(seen)
    assert "list of ticket records" in text and ("changing its" in text) is submits
