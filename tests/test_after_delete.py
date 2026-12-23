"""A tool that deletes was learned without pressing its button: what the app asks then is answered when the tool runs."""

import pytest

from nightskill.runtime import ns_runtime as rt


def _el(id: str, name: str, role: str = "button", row: str = "") -> dict:
    return {"id": id, "path": id, "role": role, "name": name, "attrs": {"context": row} if row else {}}


LIST = [_el("d1", "Delete", row="Buy milk Delete"), _el("d2", "Delete", row="Call the bank Delete")]
SHORTER = [_el("d1", "Delete", row="Call the bank Delete")]


class App:
    """An app whose screen changes with what is pressed: {(id pressed, text typed so far): elements}."""

    def __init__(self, monkeypatch, asks: list[dict], texts: list[str], says_yes: str, word: str = "") -> None:
        self.asks, self.texts, self.yes, self.word = asks, texts, says_yes, word
        self.typed, self.state, self.done = "", "list", []
        monkeypatch.setattr(rt, "snapshot", self.snapshot)
        monkeypatch.setattr(rt, "_act", self.act)
        monkeypatch.setattr(rt.time, "sleep", lambda s: None)
        clock = iter(range(10**6))
        monkeypatch.setattr(rt.time, "monotonic", lambda: next(clock) / 4)

    def snapshot(self) -> dict:
        rows = SHORTER if self.state == "gone" else LIST
        up = self.state == "asks"
        return {"elements": [*rows, *(self.asks if up else [])], "texts": self.texts if up else [], "window_title": "Tasks"}

    def act(self, action: dict, wait: float | None = None) -> dict:
        id, sel = action.get("element_id"), action.get("selector") or {}
        name = sel.get("name") or next(e["name"] for e in self.snapshot()["elements"] if e["id"] == id)
        self.done.append((action["kind"], name, action.get("text")))
        if action["kind"] == "type":
            self.typed = action["text"]
        elif id == self.yes and self.typed == self.word:
            self.state = "gone"
        elif sel.get("row"):
            self.state = "asks" if self.asks else "gone"
        return {"ok": True}


SPEC = [{"op": "click", "role": "button", "name": "Delete", "row": "{title}"}, {"op": "read", "source": "window"}]


def _run(monkeypatch) -> str:
    monkeypatch.setattr(rt, "_answer", True)
    return rt.run_steps(SPEC, {"title": "Buy milk"})


@pytest.mark.parametrize("no,yes", [("Cancel", "Yes, delete"), ("Vazgeç", "Evet"), ("Cancel", "Delete"), ("Abbrechen", "Löschen")])
def test_a_question_with_no_and_yes_is_answered_without_a_model(monkeypatch, no, yes) -> None:
    app = App(monkeypatch, [_el("q1", no), _el("q2", yes)], ["Delete this task?"], "q2")
    monkeypatch.setattr(rt, "_ask_model", lambda *a: pytest.fail("the shape was known"))
    _run(monkeypatch)
    assert app.state == "gone" and app.done == [("click", "Delete", None), ("click", yes, None)]


def test_an_app_that_deletes_at_once_is_not_asked_about(monkeypatch) -> None:
    app = App(monkeypatch, [], [], "")
    monkeypatch.setattr(rt, "_ask_model", lambda *a: pytest.fail("nothing was asked"))
    _run(monkeypatch)
    assert len(app.done) == 1


ODD = [_el("q1", "Onay kelimesi", "textbox"), _el("q2", "Aman kalsın"), _el("q3", "Vay, gitsin")]


def test_a_question_no_rule_knows_goes_to_the_model(monkeypatch) -> None:
    app = App(monkeypatch, ODD, ["Devam etmek için kutuya SİL yazın."], "q3", word="SİL")
    moves = iter([{"do": "type", "n": 1, "text": "SİL"}, {"do": "press", "n": 3}])
    asked: list[tuple] = []
    monkeypatch.setattr(rt, "_ask_model", lambda *a: asked.append(a) or next(moves))
    _run(monkeypatch)
    assert app.state == "gone" and app.done[1:] == [("type", "Onay kelimesi", "SİL"), ("click", "Vay, gitsin", None)]
    pressed, item, controls, texts, done = asked[0]
    assert done == () and asked[1][4] == ("typed 'SİL' into 'Onay kelimesi'",)
    assert (pressed, item, len(controls)) == ("Delete", "Buy milk", 3) and "SİL" in texts[0]


@pytest.mark.parametrize("answer", [None, {"do": "stop"}, {"do": "press", "n": 9}])
def test_without_an_answer_it_says_what_the_app_asks(monkeypatch, answer) -> None:
    app = App(monkeypatch, ODD, ["Devam etmek için kutuya SİL yazın."], "q3", word="SİL")
    monkeypatch.setattr(rt, "_ask_model", lambda *a: answer)
    with pytest.raises(rt.ToolError, match="SİL yazın.*Vay, gitsin"):
        _run(monkeypatch)
    assert len(app.done) == 1


def test_an_item_that_is_still_there_is_not_called_deleted(monkeypatch) -> None:
    app = App(monkeypatch, [], [], "")
    monkeypatch.setattr(app, "act", lambda *a, **k: {"ok": True})
    monkeypatch.setattr(rt, "_act", app.act)
    with pytest.raises(rt.ToolError, match="'Buy milk' is still on the screen"):
        _run(monkeypatch)


def test_the_model_is_asked_with_the_screen_and_its_answer_is_read(monkeypatch) -> None:
    from langchain_core.messages import AIMessage

    from nightskill.models import llm

    seen: list[str] = []

    async def invoke(ctx, messages, **kw):  # noqa: ANN001, ANN003
        seen.append(messages[0].content)
        return AIMessage(content='Here: {"do": "press", "n": 3}'), None

    monkeypatch.setattr(llm, "invoke", invoke)
    assert rt._ask_model("Delete", "Buy milk", ODD, ["SİL yazın."], ("typed 'SİL'",)) == {"do": "press", "n": 3}
    assert "Done on this screen already: typed 'SİL'." in seen[0]
    assert "3. button 'Vay, gitsin'" in seen[0] and '"Buy milk"' in seen[0]

    async def no_key(ctx, messages, **kw):  # noqa: ANN001, ANN003
        raise RuntimeError("no provider")

    monkeypatch.setattr(llm, "invoke", no_key)
    assert rt._ask_model("Delete", "Buy milk", ODD, []) is None


def test_a_search_before_the_delete_is_not_taken_for_a_message(monkeypatch) -> None:
    """It answered "the text is still in its box, so it does not look sent" after a delete that worked."""
    app = App(monkeypatch, [], [], "")
    monkeypatch.setattr(rt, "_answer", True)
    steps = [{"op": "type", "role": "textbox", "name": "Search tasks", "text": "{title}"}, *SPEC]
    assert rt.run_outward(steps, {"title": "Buy milk"}) == "Tasks" and app.state == "gone"
    write = {"op": "type", "role": "textbox", "name": "Message", "text": "{text}"}
    assert rt._written([write, {"op": "click", "role": "button", "name": "Send"}]) == 0
    assert rt._written([{**steps[0], "role": "searchbox"}, {"op": "click", "role": "button", "name": "Follow"}]) is None
    assert rt._written([write, {"op": "click", "role": "button", "name": "Send to {delete}"}]) == 0
