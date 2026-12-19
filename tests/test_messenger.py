"""A messenger in another language (tests/fixtures/messenger.html): finding a person, and never writing to one.

The page has the structure of a real messenger whose run learned nothing: every chat row was named after its last
message, the search field lost its name once it held text, and the rules that keep a run from sending knew English
only. Every person in it is invented."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, AsyncIterator

import pytest

from nightskill.drivers.base import ACCOUNT_ENV, Action, Element, Snapshot, account_refusal, resolve_selector
from nightskill.drivers.words import fold
from nightskill.generation.specs import (TestCase, ToolSpec, acts_for_real, confidence_from_evidence, grounding_problem,
                                         seen_controls)

PAGE = (Path(__file__).parent / "fixtures" / "messenger.html").as_uri()
SEARCH = "Aratın veya yeni sohbet başlatın"
BOX = '[data-testid="compose-box-input"]'


class D:
    """A driver with nothing but the state the account rule keeps on it."""


@pytest.fixture
async def chat(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Any]:
    pytest.importorskip("playwright.async_api")
    from nightskill.drivers.browser import BrowserDriver

    monkeypatch.setenv(ACCOUNT_ENV, "1")
    drv = BrowserDriver(headless=True, profile_dir="", cdp_url="")
    try:
        await drv.launch({"name": "t", "kind": "web", "url": PAGE})
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"no browser: {exc}")
    await asyncio.sleep(0.3)
    try:
        yield drv
    finally:
        await drv.close()


def _named(snap: Snapshot, name: str) -> Element:
    return next(e for e in snap.elements if e.name == name)


async def test_a_chat_row_is_named_by_its_person_not_by_its_last_message(chat: Any) -> None:
    snap = await chat.snapshot()
    row = _named(snap, "Canım Ablacığım❤️")
    assert row.role == "button" and "yeni mesaj" in row.attrs["detail"] and row.attrs["repeat"] == "5"
    assert "shows 'Dün" in row.short() and "Dün" not in row.name


async def test_a_search_field_keeps_its_name_and_a_second_search_replaces_the_first(chat: Any) -> None:
    from nightskill.agents.subagent import _to_action

    for text in ("Tekin", "Zeynep"):
        snap = await chat.snapshot()
        action, _, err = _to_action({"tool": "type", "element_id": _named(snap, SEARCH).id, "text": text}, snap)
        assert action is not None, err
        assert (await chat.act(action)).ok
    await asyncio.sleep(0.5)
    snap = await chat.snapshot()
    assert _named(snap, SEARCH).value == "Zeynep"
    assert _named(snap, "Zeynep Kuzen")  # not on the first screen: only the search finds it


async def test_the_person_is_found_as_a_user_writes_the_name_and_nobody_else_is(chat: Any) -> None:
    assert not (await chat.act(Action(kind="click", selector={"role": "button", "name": "Canım Abla"}))).ok
    assert (await chat.act(Action(kind="click", selector={"role": "button", "name": "canim ablacigim"}))).ok
    assert any(e.name == "Canım Ablacığım sohbetine bir mesaj yazın" for e in (await chat.snapshot()).elements)


async def test_nothing_is_written_or_sent_in_your_account_in_any_language(chat: Any) -> None:
    from nightskill.agents.subagent import message_fields

    assert message_fields(await chat.snapshot()) == []
    assert (await chat.act(Action(kind="click", selector={"role": "button", "name": "Komşular"}))).ok
    snap = await chat.snapshot()
    assert message_fields(snap) == ["textbox 'Komşular sohbetine bir mesaj yazın'"]
    assert not [e for e in snap.elements if e.role == "button" and "o" == e.name[-1:] and "+" in e.name]  # the box's wrapper
    # by its name, by its selector alone, and with Enter
    for sel in ({"role": "textbox", "name": "Komşular sohbetine bir mesaj yazın"}, {"role": "textbox", "name": "?", "css": BOX}):
        assert "your own account" in ((await chat.act(Action(kind="type", selector=sel, text="x"))).error or "")
    assert not (await chat.act(Action(kind="key", keys="Return"))).ok
    await chat.page.locator(BOX).fill("taslak")  # a draft the user left there: its send button shows
    send = _named(await chat.snapshot(), "Gönder")
    assert send.attrs["icon"] == "send"
    assert not (await chat.act(Action(kind="click", selector=send.selector()))).ok
    assert not (await chat.act(Action(kind="click", selector={"role": "button", "name": "Sesli arama"}))).ok
    assert await chat.page.evaluate("window.sent") == []


@pytest.mark.parametrize("label", ["Gönder", "Mesajı gönder", "Senden", "Envoyer", "Enviar", "Invia", "Verzenden",
                                   "Отправить", "发送", "Sil", "Löschen", "Çıkış yap", "Send"])
def test_the_account_rule_knows_the_word_in_other_languages(monkeypatch: pytest.MonkeyPatch, label: str) -> None:
    monkeypatch.setenv(ACCOUNT_ENV, "1")
    assert account_refusal(D(), Action(kind="click"), Element(id="e1", role="button", name=label))


def test_the_account_rule_goes_by_the_icon_and_the_kind_of_field_when_no_word_is_known(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ACCOUNT_ENV, "1")

    icon = Element(id="e1", role="button", name="Küldés", attrs={"icon": "wds-ic-send-filled"})
    assert account_refusal(D(), Action(kind="click"), icon)
    field = Element(id="e2", role="textbox", name="Üzenet írása", attrs={"editor": "1"})
    assert account_refusal(D(), Action(kind="type", text="x"), field)
    ara = Element(id="e3", role="textbox", name="Ara Demir sohbetine bir mesaj yazın", attrs={"editor": "1"})
    assert account_refusal(D(), Action(kind="type", text="x"), ara)  # a person named like the Turkish word for search
    for name in ("Yeniden yükle", "Sohbetler", "Yeni sohbet", "Gönderiler", "Ara"):
        assert account_refusal(D(), Action(kind="click"), Element(id="e4", role="button", name=name)) is None, name


def test_a_row_that_moved_is_not_clicked_by_its_place() -> None:
    old = Element(id="e1", role="button", name="Ada", path="div1/div0", attrs={"detail": "11:45"})
    now = [Element(id="e1", role="button", name="Bob", path="div1/div0", attrs={"detail": "11:50"})]
    assert resolve_selector(now, old.selector()) is None
    two = [Element(id="e1", role="button", name="Can"), Element(id="e2", role="button", name="Çan")]
    assert resolve_selector(two, {"role": "button", "name": "CAN"}).id == "e1"
    assert resolve_selector(two, {"role": "button", "name": "cañ"}) is None  # reads like both: not guessed
    long = "A very long title of a document that goes on and on until it is cut off by the screen list"
    assert resolve_selector([Element(id="e9", role="button", name=long)], {"role": "button", "name": long[:60]}).id == "e9"


def test_fold_reads_names_as_a_person_retypes_them() -> None:
    assert fold("Canım  Ablacığım❤️") == fold("canim ablacigim") == "canim ablacigim"
    assert fold("İPEK") == "ipek" and fold("❤️") == ""


def _send_tool(**kw: Any) -> ToolSpec:
    steps = [{"op": "type", "role": "textbox", "name": SEARCH, "text": "{contact}", "clear": True},
             {"op": "click", "role": "button", "name": "{contact}"},
             {"op": "type", "role": "textbox", "name": "{contact} sohbetine bir mesaj yazın", "text": "{message}", "css": BOX},
             {"op": "key", "keys": "Return"}, {"op": "read", "source": "items"}]
    return ToolSpec.model_validate({"name": "t_send", "description": "Sends a message.", "returns": "the messages",
                                    "params": [{"name": "contact", "type": "string", "description": "who"},
                                               {"name": "message", "type": "string", "description": "what"}],
                                    "steps": steps, "evidence": [1], "confidence": 0.7, **kw})


SEEN = seen_controls([f"e1 textbox '{SEARCH}' [editable]", "e2 button 'Canım Ablacığım❤️' shows 'Dün selam'",
                      f"e3 textbox 'Canım Ablacığım sohbetine bir mesaj yazın' [editable] {BOX}"])


@pytest.mark.parametrize("account", ["0", "1"])
def test_a_tool_that_sends_in_another_language_is_never_tested(monkeypatch: pytest.MonkeyPatch, account: str) -> None:
    monkeypatch.setenv(ACCOUNT_ENV, account)
    assert acts_for_real(_send_tool())
    opens = _send_tool()
    opens.steps = [*opens.steps[:2], opens.steps[-1]]
    assert acts_for_real(opens) is None  # finding and opening a chat is tested like any tool


def test_a_tool_built_from_one_person_sends_to_anyone() -> None:
    from nightskill.generation.specs import name_the_contact

    one = _send_tool(name="t_send_to_sister", params=[{"name": "message", "type": "string", "description": "what"}],
                     tests=[{"args": [{"name": "message", "value": "x"}]}])
    one.steps[0].text, one.steps[1].name = "Canım Ablacığım", "Canım Ablacığım❤️"
    one.steps[2].name = "Canım Ablacığım sohbetine bir mesaj yazın"
    out = name_the_contact(one)
    assert out.name == "t_send" and [p.name for p in out.params] == ["contact", "message"]
    assert [(s.name, s.text) for s in out.steps[:3]] == [(s.name, s.text) for s in _send_tool().steps[:3]]
    assert out.tests[0].args[0].value == "Canım Ablacığım❤️"
    assert grounding_problem(out.model_copy(update={"tests": []}), SEEN) is None
    assert name_the_contact(_send_tool()).model_dump() == _send_tool().model_dump()  # already for anyone
    # not a tool that reaches others: one fixed entry is the task
    dark = ToolSpec.model_validate({"name": "t_dark", "description": "d", "returns": "r", "steps": [
        {"op": "type", "role": "textbox", "name": "Search settings", "text": "Dark mode"},
        {"op": "click", "role": "button", "name": "Dark mode"}, {"op": "read", "source": "items"}]})
    assert name_the_contact(dark) is dark


def test_the_confidence_of_a_tool_that_sends_comes_from_what_was_seen() -> None:
    assert confidence_from_evidence(_send_tool(), SEEN, {BOX}).confidence == 0.85
    assert confidence_from_evidence(_send_tool(confidence=0.9), SEEN, {BOX}).confidence == 0.9
    invented = _send_tool()
    invented.steps[0].name = "Kişi bul"
    assert confidence_from_evidence(invented, SEEN, {BOX}).confidence == 0.7
    assert confidence_from_evidence(_send_tool(), {}, set()).confidence == 0.7


def test_a_name_without_its_emoji_is_the_control_the_screen_showed() -> None:
    spec = _send_tool(tests=[TestCase.model_validate({"args": [{"name": "contact", "value": "Canım Ablacığım"}]})])
    spec.steps[1].name = "Canım Ablacığım"
    spec.steps[2].name = "Canım Ablacığım sohbetine bir mesaj yazın"
    assert grounding_problem(spec, SEEN) is None and spec.steps[1].name == "Canım Ablacığım❤️"
    spec.steps[1].name = "Canım Abla"
    assert "never saw" in (grounding_problem(spec, SEEN) or "")


def test_the_people_in_a_task_are_not_searched_on_the_web(monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill.agents.research import first_queries

    app = {"title": "Chat", "kind": "web", "url": "https://chat.example", "platform": "linux"}
    monkeypatch.setenv(ACCOUNT_ENV, "1")
    assert not any("Ada" in q for q in first_queries(app, ["message Ada"]))
    monkeypatch.delenv(ACCOUNT_ENV)
    assert any("message Ada" in q for q in first_queries(app, ["message Ada"]))


# The explorer, on a task the user asked for ---------------------------------------------------------------------


def _el(i: int, role: str, name: str, **kw: Any) -> Element:
    return Element(id=f"e{i}", role=role, name=name, actions=["click"], path=str(i), **kw)


def _group(focused: bool = True) -> dict[str, Any]:
    return {"id": "g", "title": "Send", "objective": "send a message", "budget": {"focused": focused, "wanted": ["Ada'ya mesaj göndermek"]}, "tools": []}


async def test_a_plan_made_before_a_chat_opened_is_made_again(monkeypatch: pytest.MonkeyPatch) -> None:
    import nightskill.agents.subagent as sub

    asked: list[str] = []

    async def decide(state: Any, rt: Any, tried: Any, todo_text: str) -> Any:  # noqa: ARG001
        asked.append(state["cur_hash"])
        return None, 1

    async def nowhere(*a: Any) -> dict:  # noqa: ARG001
        return {}

    async def no(run_id: str) -> bool:  # noqa: ARG001
        return False

    monkeypatch.setattr(sub, "_llm_decide", decide)
    monkeypatch.setattr(sub, "_navigation", nowhere)
    monkeypatch.setattr(sub.control, "wrapping_up", no)
    snap = Snapshot(app="m", driver="browser", platform="web", elements=[_el(1, "textbox", "Ara"), _el(2, "button", "Ada")])
    guess = {"tool": "type", "element_id": "e1", "selector": {"role": "textbox", "name": "Ara"}, "text": "test"}
    state = {"app": "m", "run_id": "r", "cur_hash": "h2", "queue_hash": "h1", "queue": [guess], "group": _group(),
             "max_steps": 9, "decided": ["h1", "h2"]}
    out = await sub._choose({**state, "opened": False}, None, snap, {"todo": [], "todo_tries": {}})
    assert out["pending"] == guess and asked == []  # the same kind of screen: the plan goes on, for free
    out = await sub._choose({**state, "opened": True}, None, snap, {"todo": [], "todo_tries": {}})
    assert asked == ["h2"] and out.get("pending") != guess and out["queue"] == []


@pytest.mark.parametrize("focused", [True, False])
async def test_a_finished_task_does_not_go_on_to_the_rest_of_the_app(monkeypatch: pytest.MonkeyPatch, focused: bool) -> None:
    from types import SimpleNamespace

    import nightskill.agents.subagent as sub

    async def none(*a: Any, **kw: Any) -> None:  # noqa: ARG001
        return None

    monkeypatch.setattr(sub, "emit", none)
    async def checkpoint() -> float:
        return 1.0

    rt = SimpleNamespace(snapshot=Snapshot(app="m", driver="browser"), gate=SimpleNamespace(checkpoint=checkpoint), slot={})
    state = {"app": "m", "run_id": "r", "agent_id": "a", "group": _group(focused), "step": 2, "max_steps": 9,
             "todo": [{"key": "k", "describe": "menu 'View'", "prio": 1}], "pending": {"tool": "finish", "text": "done"}}
    out = await sub.act(state, {"configurable": {"runtime": rt}})
    assert bool(out.get("done")) is focused


@pytest.mark.parametrize("field,reason", [(True, "objective reached: at the field"), (False, "not done end to end: open the chat")])
async def test_done_is_checked_and_in_your_account_ends_at_the_message_box(
        monkeypatch: pytest.MonkeyPatch, field: bool, reason: str) -> None:
    from types import SimpleNamespace

    import nightskill.agents.subagent as sub

    async def judge(ctx: Any, messages: Any, schema: Any = None) -> Any:  # noqa: ARG001
        assert ctx.role == "task_explorer"
        return None, sub.GroupSummary(summary="s", task_done=False, missing="open the chat")

    async def none(*a: Any, **kw: Any) -> None:  # noqa: ARG001
        return None

    monkeypatch.setenv(ACCOUNT_ENV, "1")
    monkeypatch.setattr(sub, "invoke", judge)
    monkeypatch.setattr(sub, "emit", none)
    monkeypatch.setattr(sub.l3, "write", none)
    seen: dict[str, Any] = {}

    class Conn:
        async def __aenter__(self) -> "Conn":
            return self

        async def __aexit__(self, *a: Any) -> None:
            return None

        async def execute(self, stmt: Any) -> None:
            seen.update(stmt.compile().params)

    monkeypatch.setattr(sub, "get_engine", lambda: SimpleNamespace(begin=lambda: Conn()))
    els = [_el(1, "textbox", "Ada sohbetine bir mesaj yazın", attrs={"editor": "1"})] if field else [_el(1, "button", "Ada")]
    rt = SimpleNamespace(snapshot=Snapshot(app="m", driver="browser", elements=els))
    out = await sub.finish({"app": "m", "run_id": "r", "agent_id": "a", "group": _group(), "trace": ["clicked Ada"],
                            "finish_reason": "objective reached: at the field"}, {"configurable": {"runtime": rt}})
    result = next((v for v in [*(out or {}).values(), *seen.values()] if isinstance(v, dict) and "finish_reason" in v), None)
    assert result is not None and result["finish_reason"] == reason and result["at_message_box"] is field


def test_a_group_that_ended_at_the_message_box_did_the_task_that_sends() -> None:
    from nightskill.agents.orchestrator import reached_by_groups

    wanted = ["Ada'ya mesaj göndermek", "Bora'nın son mesajını okumak"]
    h = {"status": "done", "title": "Open the chat and locate its box", "finish_reason": "objective reached (x)"}
    assert reached_by_groups([{**h, "at_message_box": True}], wanted, []) == wanted[:1]
    assert reached_by_groups([{**h, "at_message_box": False}], wanted, []) == []
    both = ["Ada'ya mesaj göndermek", "Can'a mesaj at"]
    assert reached_by_groups([{**h, "at_message_box": True}], both, []) == []  # which of them is not known


@pytest.mark.parametrize("task,sends", [
    ("Ada'ya mesaj göndermek", True), ("Ada'ya mesaj at", True), ("Ada'ya mesaj yaz", True), ("send a message to Ada", True),
    ("write to Ada", True), ("eine Nachricht an Ada schreiben", True), ("envoyer un message à Ada", True),
    ("Ada'nın son mesajını okumak", False), ("gönderilen son mesajı oku", False), ("read Ada's last message", False),
    ("find a chat", False)])
def test_a_task_that_sends_is_known_by_the_words_people_ask_with(task: str, sends: bool) -> None:
    from nightskill.drivers.words import asks_to_send

    assert asks_to_send(task) is sends


def test_a_call_waiting_for_you_shows_its_words_as_written(monkeypatch: pytest.MonkeyPatch) -> None:
    from typer.testing import CliRunner

    from nightskill import approvals, cli

    call = {"id": "a1", "app": "m", "tool": "m_send", "params": {"contact": "Çağrı", "message": "İyi akşamlar"}, "why": "",
            "valid_minutes": 10}
    monkeypatch.setattr(approvals, "requests", lambda status: [call])
    monkeypatch.setattr(approvals, "decide_request", lambda aid, approve: call)
    out = CliRunner().invoke(cli.app, ["approve", "a1"]).output
    assert "Çağrı" in out and "İyi akşamlar" in out
    assert "u00c7" not in CliRunner().invoke(cli.app, ["approvals"]).output


def test_a_task_has_its_own_model_also_with_an_old_models_yaml() -> None:
    from nightskill.models.router import ModelRouter

    router = ModelRouter.__new__(ModelRouter)
    router.roles = {}  # a models.yaml copied before the role existed
    assert router.role_spec("task_explorer")["model"] == "ANTHROPIC.MEDIUM"
