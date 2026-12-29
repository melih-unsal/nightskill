"""A person says it, a model does it once. The model here is a small server with the answers of a real one's shape."""

from __future__ import annotations

import asyncio
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from nightskill import web_job as W
from nightskill.studio import agent as A
from nightskill.studio import ask
from studio_site import Site
from test_watch import chromium  # noqa: F401 - a fixture

KEYS = {"anthropic": "sk-ant-test-0123456789", "openai": "sk-test-0123456789"}


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    from nightskill.config import _base_settings

    monkeypatch.setattr(_base_settings(), "data_dir", tmp_path / "data")
    monkeypatch.setenv("NIGHTSKILL_STUDIO_HEADLESS", "1")
    return tmp_path


@pytest.fixture
def site():
    s = Site()
    yield s
    s.close()


@pytest.fixture
def provider():
    """A provider that answers with `plan`: functions that get what the last tool said and give (tool, arguments), or a text."""
    class Server(BaseHTTPRequestHandler):
        plan: list = []
        asked: list = []
        status = 200

        def log_message(self, *_: object) -> None:
            pass

        def give(self, data: object, status: int = 200) -> None:
            raw = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            if Server.status != 200:
                key = self.headers.get("x-api-key") or self.headers.get("authorization", "").removeprefix("Bearer ")
                return self.give({"type": "error", "error": {"type": "authentication_error", "message": f"Incorrect API key provided: {key}"}}, Server.status)
            ids = ["claude-haiku-5-5", "claude-opus-5-5"] if "anthropic-version" in self.headers else ["gpt-5-mini", "gpt-5.4-mini", "gpt-5.4", "whisper-1"]
            self.give({"object": "list", "data": [{"id": i, "object": "model", "type": "model", "display_name": i, "created": 1, "created_at": "2026-01-01T00:00:00Z", "owned_by": "x"} for i in ids],
                       "has_more": False, "first_id": ids[0], "last_id": ids[-1]})

        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            Server.asked.append(body)
            last = body["messages"][-1]["content"]
            said = last if isinstance(last, str) else last[0]["content"]
            now = Server.plan.pop(0)
            now = now(said) if callable(now) else now
            if "anthropic-version" in self.headers:
                block = {"type": "text", "text": now} if isinstance(now, str) else {"type": "tool_use", "id": f"t{len(Server.asked)}", "name": now[0], "input": now[1]}
                return self.give({"id": "m", "type": "message", "role": "assistant", "model": body["model"], "content": [block], "stop_reason": "end_turn" if isinstance(now, str) else "tool_use",
                                  "stop_sequence": None, "usage": {"input_tokens": 1000, "output_tokens": 100}})
            message = {"role": "assistant", "content": now} if isinstance(now, str) else {"role": "assistant", "content": None, "tool_calls": [
                {"id": f"t{len(Server.asked)}", "type": "function", "function": {"name": now[0], "arguments": json.dumps(now[1])}}]}
            self.give({"id": "m", "object": "chat.completion", "created": 1, "model": body["model"], "choices": [{"index": 0, "message": message, "finish_reason": "stop"}]})
    Server.plan, Server.asked = [], []
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    Server.url = f"http://127.0.0.1:{srv.server_port}"
    yield Server
    srv.shutdown()


def ref(page: str, control: str) -> str:
    return re.search(r"\[ref=(\w+)\]", next(x for x in page.splitlines() if control in x)).group(1)


@pytest.mark.usefixtures("chromium")
@pytest.mark.parametrize("kind", ["anthropic", "openai"])
async def test_said_once_and_then_it_is_a_flow(kind, site, provider):
    provider.plan = [("ask_person", {"question": "Which e-mail address?"}),
                     lambda said: ("browser_open", {"url": f"{site.url}/add", "said": said}),
                     lambda page: ("browser_fill", {"fields": [{"ref": ref(page, 'textbox "Name:"'), "value": "Ada Park"}, {"ref": ref(page, 'textbox "Email:"'), "value": "ada@example.com"}]}),
                     lambda page: ("browser_click", {"ref": ref(page, 'button "Save"')}),
                     ("save_flow", {"title": "Add a customer", "inputs": [{"label": "Name", "value": "Ada Park"}, {"label": "Email", "value": "ada@example.com"}]}),
                     "Done. Next time it only needs the name and the address."]
    told: list[dict] = []
    task = ask.Said(told.append, KEYS[kind], url=provider.url + ("/v1" if kind == "openai" else ""))
    work = asyncio.ensure_future(task.run("Add Ada Park as a customer"))
    while not told:
        await asyncio.sleep(0.02)
        assert not work.done(), work.exception()
    assert told[0] == {"event": "said", "status": "question", "text": "Which e-mail address?"} and task.reply("ada@example.com") and not task.reply("again")
    out = await work
    assert out["flow"] == "add-a-customer" and out["text"].startswith("Done.") and [c["email"] for c in site.saved] == ["ada@example.com"]
    assert out["usd"] == (0.0009 if kind == "anthropic" else None) and out["model"] == ("claude-haiku-5-5" if kind == "anthropic" else "gpt-5.4-mini")
    assert W.load("add-a-customer").by == "nightskill" and "ada@example.com" in json.dumps(provider.asked[1])
    assert KEYS[kind] not in A.live_file().read_text() + json.dumps(told) + json.dumps(provider.asked)


async def test_a_key_is_looked_at_and_never_repeated(provider):
    assert await ask.check(KEYS["anthropic"], url=provider.url) == {"provider": "anthropic", "model": "claude-haiku-5-5"}
    assert (await ask.check(KEYS["openai"], url=provider.url))["model"] == "gpt-5.4-mini"
    provider.status = 401
    for kind in KEYS:
        with pytest.raises(ask.KeyProblem) as wrong:
            await ask.check(KEYS[kind], url=provider.url)
        assert wrong.value.problem == "wrong_key" and KEYS[kind] not in str(wrong.value)
    with pytest.raises(ask.KeyProblem, match="begins with"):
        await ask.check("hello")


def test_the_newest_small_model_is_taken():
    assert ask.pick("gemini", ["models/gemini-2.5-flash", "models/gemini-3-flash", "models/gemini-3-pro"]) == "gemini-3-flash"
    assert ask.pick("gemini", ["models/gemini-flash-latest", "models/gemini-3-flash"]) == "gemini-flash-latest"
    assert ask.pick("openai", ["gpt-5", "gpt-6"]) == "gpt-6"
    with pytest.raises(ask.KeyProblem):
        ask.pick("openai", ["whisper-1"])


@pytest.mark.usefixtures("chromium")
@pytest.mark.parametrize("kind", ["anthropic", "openai"])
async def test_an_answer_without_a_flow_is_asked_for_the_flow_once(kind, site, provider):
    provider.plan = [("browser_open", {"url": f"{site.url}/add"}), "It is a form.", "It cannot be a flow: nothing was asked for."]
    out = await ask.Said(lambda e: None, KEYS[kind], url=provider.url + ("/v1" if kind == "openai" else "")).run("What is there?")
    assert (out["flow"], out["text"], len(provider.asked)) == ("", "It cannot be a flow: nothing was asked for.", 3)
    assert "There is no flow yet" in json.dumps(provider.asked[2]["messages"][-1])
    provider.plan = [("browser_open", {"url": f"{site.url}/add"}), ("save_flow", {"title": "Add", "inputs": [{"label": "Name", "value": "nobody typed this"}]}), "No.", "Still no.", "No, really."]
    out = await ask.Said(lambda e: None, KEYS[kind], url=provider.url + ("/v1" if kind == "openai" else "")).run("What is there?")
    assert (out["flow"], out["text"], provider.plan) == ("", "No, really.", []), "after a save that was refused it is asked twice"
    provider.plan = ["Hello."]
    assert (await ask.Said(lambda e: None, KEYS[kind], url=provider.url + ("/v1" if kind == "openai" else "")).run("Hi"))["text"] == "Hello."


@pytest.mark.parametrize("kind", ["anthropic", "openai"])
async def test_the_columns_that_are_left_are_asked_by_name_and_no_value_goes_out(kind, provider):
    job = W.WebJob(name="t", title="Hand over a deal", site="a.test", steps=[], reads=[], answer="", description="",
                   inputs={"search": {"label": "Search", "example": "Blue Mesa"}, "who": {"label": "Salesperson", "example": "Priya Nair"}, "day": {"label": "Due Date", "example": "2027-01-05"}})
    names, holds = ["F\u0131rsat", "Temsilci", "Not", "Tarih"], {"F\u0131rsat": "text", "Temsilci": "text", "Not": "text", "Tarih": "date"}

    async def which(answer: str, names: list[str] = names, used: dict[str, str] | None = None) -> dict[str, str]:
        provider.plan = [answer]
        return await ask.columns(job, names, holds, {"day": "Tarih"} if used is None else used, KEYS[kind], url=provider.url + ("/v1" if kind == "openai" else ""))
    assert await which('```json\n{"1": 1, "2": 2}\n```') == {"search": "F\u0131rsat", "who": "Temsilci"}
    sent = json.dumps(provider.asked, ensure_ascii=False)
    assert "Salesperson (text)" in sent and "Temsilci (text)" in sent and "Hand over a deal" in sent
    assert not any(x in sent for x in ("Blue Mesa", "Priya", "2027", "Tarih", KEYS[kind]))
    for wrong in ("I cannot tell.", '{"1": 9, "7": 1}', '{"1": 2, "2": 2}', '{"1": null}', "{}"):
        assert await which(wrong) == {}
    asked = len(provider.asked)
    assert await which("", names=["Ada Park", "ada@example.com"]) == {}  # no head: the first row is about somebody
    assert await which("", used={"search": "F\u0131rsat", "who": "Temsilci", "day": "Tarih"}) == {}
    assert len(provider.asked) == asked


@pytest.mark.usefixtures("chromium")
async def test_a_job_that_is_there_already_is_shown_and_not_called_nothing(site, provider):
    W.save(W.WebJob(name="look-up", title="Look up a town", site=site.url.split("//")[1], steps=[f'await page.goto("{site.url}/town/<<town|url>>");'], answer="", description="A town.", acts=False,
                    reads=[{"step": 0, "pattern": '(?P<river>Tevere)'}], inputs={"town": {"label": "Town", "example": "Rome"}}))
    provider.plan = [("run_flow", {"name": "look-up", "inputs": {"Town": "Rome"}}), "It is **Rome**."]
    out = await ask.Said(lambda e: None, KEYS["anthropic"], url=provider.url).run("Look up a town, for example Rome")
    assert (out["flow"], out["had"], out["text"]) == ("look-up", True, "It is Rome.")


@pytest.mark.usefixtures("chromium")
async def test_nothing_is_saved_twice_by_two_flows_that_do_the_same(site, provider):
    seen: list[dict[str, str]] = []

    class Once:
        def __init__(self, *_: object) -> None: ...

        async def once(self, job: W.WebJob, given: dict[str, str], by: str) -> dict[str, str]:
            seen.append(given)
            return {"status": "done", "answer": ""}

        async def close(self) -> None: ...

    from nightskill.studio import runs

    kept, runs.Runner = runs.Runner, Once
    try:
        for name in "add-a-person", "add-a-colleague":
            W.save(W.WebJob(name=name, title=name, site=site.url.split("//")[1], steps=[f'await page.goto("{site.url}/");', 'await page.getByLabel("Name").fill("<<who>>");'], answer="",
                            description="Adds one.", acts=True, inputs={"who": {"label": "Name", "example": "Ada"}}))
        provider.plan = [("run_flow", {"name": "add-a-person", "inputs": {"Name": "Lena"}}), ("run_flow", {"name": "add-a-colleague", "inputs": {"Name": "lena "}}),
                         ("run_flow", {"name": "add-a-person", "inputs": {"Name": "Omar"}}), "Both are there."]
        out = await ask.Said(lambda e: None, KEYS["anthropic"], url=provider.url).run("Add Lena and Omar")
    finally:
        runs.Runner = kept
    assert [g["who"] for g in seen] == ["Lena", "Omar"] and out["had"]
