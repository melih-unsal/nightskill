"""What `nightskill teach` reads on the web before it does a task (agents/how_to.py)."""

from __future__ import annotations

import asyncio

import pytest

from nightskill import search
from nightskill.agents import how_to as H
from nightskill.agents import research as rs
from nightskill.config import _base_settings, get_settings

APP = {"name": "homebank", "title": "HomeBank", "kind": "desktop", "platform": "linux", "launch": "homebank", "version": "5.7"}
PAGE = "Welcome to the manual\n\nChoose Manage > Payees to add a payee.\nPress Add and type the name of the payee.\nThe end"


class Engine:
    def __init__(self, name: str, fails: str = "", text: str = PAGE) -> None:
        self.name, self.fails, self.text, self.asked, self.opened = name, fails, text, [], []

    def search(self, query: str, max_results: int = 5) -> list[search.Result]:
        self.asked.append(query)
        if self.fails:
            raise search.SearchError(self.fails)
        return [search.Result(f"Page {n}", f"https://example.org/{n}", "about payees") for n in range(5)]

    def read(self, urls: list[str]) -> list[search.Page]:
        self.opened += urls
        return [search.Page(u, "Manual", self.text) for u in urls]


@pytest.fixture
def data(tmp_path, monkeypatch):  # noqa: ANN001, ANN201
    monkeypatch.setattr(_base_settings(), "data_dir", tmp_path)  # without the settings another test saved
    monkeypatch.setattr(_base_settings(), "research", True)
    return tmp_path


def use(monkeypatch, *engines: Engine) -> None:  # noqa: ANN001
    by_name = {e.name: e for e in engines}
    monkeypatch.setattr(search, "get_provider", lambda name=None, client=None: by_name[name] if name else engines[0])
    monkeypatch.setattr(search, "spares", lambda name, env=None: [e.name for e in engines if e.name != name])


def model(steps: list[str], seen: list[str]):  # noqa: ANN201
    async def ask(role, system, content, schema):  # noqa: ANN001, ANN202
        seen.append(content)
        if schema is H.Lookup:
            return H.Lookup(queries=["HomeBank 5.7 add a payee", "HomeBank manual payees", "a third one"])
        return H.Steps(steps=steps, facts=["a name can be there once"], sources=[1, 9])
    return ask


def test_two_searches_and_three_pages_become_the_steps(data, monkeypatch) -> None:  # noqa: ANN001
    engine, seen, said = Engine("tavily"), [], []
    use(monkeypatch, engine)
    ask = model(["Manage > Payees", "press Add"], seen)
    out = asyncio.run(H.look_up(APP, "Add the payee Corner Shop", ask, said.append))
    assert out.text() == "1. Manage > Payees\n2. press Add\n- a name can be there once"
    assert len(engine.asked) == 2 and len(engine.opened) == 3 and out.sources == ["https://example.org/0"]
    assert "Choose Manage > Payees" in seen[1] and said == ["read how it is done: example.org"]
    # The answer is kept: the same task again costs no search and no model.
    assert asyncio.run(H.look_up(APP, "add the payee  Corner Shop", ask)).steps == out.steps
    assert len(seen) == 2 and len(engine.asked) == 2


def test_it_goes_on_with_the_next_search_engine(data, monkeypatch) -> None:  # noqa: ANN001
    first, second = Engine("tavily", fails="the searches of your Tavily plan are used up (HTTP 432)"), Engine("duckduckgo")
    use(monkeypatch, first, second)
    out = asyncio.run(H.look_up(APP, "Add a payee", model(["Manage > Payees"], [])))
    assert out.steps and len(first.asked) == 1 and len(second.asked) == 2


def test_a_task_goes_on_without_the_web(data, monkeypatch) -> None:  # noqa: ANN001
    use(monkeypatch, Engine("duckduckgo", fails="a bot check"))
    out = asyncio.run(H.look_up(APP, "Add a payee", model(["never asked"], [])))
    assert out.text() == "" and "bot check" in out.note

    async def broken(*_):  # noqa: ANN002, ANN202
        raise RuntimeError("no model")

    assert asyncio.run(H.look_up(APP, "Add a payee", broken)).text() == ""
    monkeypatch.setattr(get_settings(), "research", False)
    assert asyncio.run(H.look_up(APP, "Add a payee", broken)) == H.HowTo()


def test_a_site_of_your_own_network_is_not_searched(data, monkeypatch) -> None:  # noqa: ANN001
    engine = Engine("tavily")
    use(monkeypatch, engine)
    app = {"name": "crm", "kind": "web", "url": "http://127.0.0.1:8080/"}
    assert asyncio.run(H.look_up(app, "Add a customer", model(["x"], []))).text() == ""
    assert asyncio.run(H.excerpts(app, "add a customer")) == "" and not engine.asked


def test_what_learn_read_about_the_task_comes_first(data, monkeypatch) -> None:  # noqa: ANN001
    engine = Engine("tavily")
    use(monkeypatch, engine)
    brief = rs.AppBrief(summary="", category="", sources=["https://example.org/m"],
                        targets=[rs.Target(name="add a payee", how="Manage > Payees > Add"), rs.Target(name="print a report", how="")])
    path = rs.cache_path("homebank")
    path.parent.mkdir(parents=True)
    path.write_text(rs.Research(app="homebank", title="HomeBank", brief=brief, searched=True).model_dump_json())
    assert asyncio.run(H.look_up(APP, "Add the payee Corner Shop", model([], []))).steps == ["add a payee: Manage > Payees > Add"]
    assert not engine.asked and H.from_learned("homebank", "Import a bank statement") is None


def test_an_agent_over_mcp_gets_the_part_about_its_task(data, monkeypatch) -> None:  # noqa: ANN001
    engine = Engine("tavily")
    use(monkeypatch, engine)
    text = asyncio.run(H.excerpts(APP, "add a payee"))
    assert engine.asked == ["HomeBank add a payee"] and "Press Add and type the name" in text and len(text) <= H.PASSAGES
    assert asyncio.run(H.excerpts(APP, "")) == ""


def test_the_agent_reads_it_in_every_step() -> None:
    from nightskill.prompts import render

    with_it = render("teach_step", task="Add a payee", how="1. Manage > Payees", done="", screen="")
    assert "1. Manage > Payees" in with_it and "the screen counts" in with_it
    assert "web says" not in render("teach_step", task="Add a payee", how="", done="", screen="")


def test_the_part_of_a_long_manual_that_is_about_the_task() -> None:
    long = "\n".join([f"Chapter {n} about other things" for n in range(900)] + ["Press Add to add a payee", "Name the payee"]
                     + [f"Appendix {n}" for n in range(900)])
    part = H.about_task(long, "Add a payee")
    assert "Press Add to add a payee\nName the payee" in part and len(part) <= H.PART and H.about_task("short", "x") == "short"
