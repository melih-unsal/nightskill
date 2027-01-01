"""The research agent and its web search: providers, the brief, the cache and `nightskill init`."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import httpx
import pytest
from typer.testing import CliRunner

from nightskill import cli, lite, search
from nightskill import setup_wizard as wiz
from nightskill.agents import research as rs


def _client(handler) -> httpx.Client:  # noqa: ANN001
    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture(autouse=True)
def no_search_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for var in ("TAVILY_API_KEY", "BRAVE_API_KEY", "BRAVE_SEARCH_API_KEY", "NIGHTSKILL_SEARCH_PROVIDER"):
        monkeypatch.delenv(var, raising=False)
    from nightskill.config import _base_settings

    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path / "data"))
    _base_settings.cache_clear()
    yield
    _base_settings.cache_clear()


# Providers ----------------------------------------------------------------------------------------------


def test_the_provider_is_the_first_key_found_else_duckduckgo(monkeypatch: pytest.MonkeyPatch) -> None:
    assert search.configured() == "duckduckgo"
    monkeypatch.setenv("BRAVE_SEARCH_API_KEY", "b")
    assert search.configured() == "brave"
    monkeypatch.setenv("TAVILY_API_KEY", "t")
    assert search.configured() == "tavily"
    monkeypatch.setenv("NIGHTSKILL_SEARCH_PROVIDER", "brave")
    assert search.configured() == "brave"
    monkeypatch.setenv("NIGHTSKILL_SEARCH_PROVIDER", "none")
    assert search.configured() == "none" and search.get_provider() is None
    monkeypatch.setenv("NIGHTSKILL_SEARCH_PROVIDER", "bing")
    with pytest.raises(search.SearchError, match="unknown search provider"):
        search.configured()


def test_a_chosen_provider_without_its_key_says_so(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(search.SearchError, match="TAVILY_API_KEY is not set"):
        search.get_provider("tavily")


def test_tavily_sends_the_key_only_to_tavily_and_reads_results() -> None:
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if req.url.path == "/search":
            body = json.loads(req.content)
            assert body["query"] == "slack features" and body["max_results"] == 3
            return httpx.Response(200, json={"results": [
                {"title": "Slack <b>help</b>", "url": "https://slack.com/help", "content": "Send &amp; read"},
                {"title": "no url"}]})
        assert req.url.path == "/extract"
        assert json.loads(req.content) == {"urls": ["https://slack.com/help"]}
        return httpx.Response(200, json={"results": [{"url": "https://slack.com/help", "title": "Help",
                                                      "raw_content": "![logo](x.png)\n[Send](https://a) a message"}]})

    t = search.Tavily("tvly-k", _client(handler))
    res = t.search("slack features", 3)
    assert [r.as_dict() for r in res] == [{"title": "Slack help", "url": "https://slack.com/help",
                                           "snippet": "Send & read"}]
    pages = t.read(["https://slack.com/help", "http://127.0.0.1/admin", "file:///etc/passwd"])
    assert pages[0].text == "Send a message"
    assert all(r.url.host == "api.tavily.com" and r.headers["authorization"] == "Bearer tvly-k" for r in seen)


@pytest.mark.parametrize("status,message", [(401, "refused the key"), (429, "over its limit"), (500, "HTTP 500"),
                                            (432, "plan are used up"), (433, "plan are used up")])
def test_tavily_errors_say_what_happened(status: int, message: str) -> None:
    t = search.Tavily("k", _client(lambda r: httpx.Response(status, json={})))
    with pytest.raises(search.SearchError, match=message):
        t.search("q")


def test_brave_uses_its_header_and_strips_tags() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.host == "api.search.brave.com" and req.headers["x-subscription-token"] == "bk"
        assert req.url.params["q"] == "gimp crop"
        return httpx.Response(200, json={"web": {"results": [
            {"title": "Crop <strong>tool</strong>", "url": "https://docs.gimp.org/crop", "description": "Use the "
             "<strong>Crop</strong> tool", "extra_snippets": ["Shift+C"]}]}})

    res = search.Brave("bk", _client(handler)).search("gimp crop")
    assert res[0].title == "Crop tool" and res[0].snippet == "Use the Crop tool Shift+C"


def test_duckduckgo_html_results_unwrap_the_redirect(monkeypatch: pytest.MonkeyPatch) -> None:
    page = ('<a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fwiki.gnome.org%2FApps'
            '%2FGnote&amp;rut=x">Gnote <b>wiki</b></a><a class="result__snippet" href="x">A note app</a>'
            '<a class="result__a" href="https://duckduckgo.com/y.js?ad=1">Ad</a>')
    assert [r.as_dict() for r in search.parse_ddg_html(page)] == [
        {"title": "Gnote wiki", "url": "https://wiki.gnome.org/Apps/Gnote", "snippet": "A note app"}]
    import builtins

    real_import = builtins.__import__

    def no_ddgs(name: str, *a: Any, **k: Any) -> Any:
        if name == "ddgs":
            raise ImportError
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", no_ddgs)
    ddg = search.DuckDuckGo(_client(lambda r: httpx.Response(200, text=page)))
    assert ddg.search("gnote")[0].url == "https://wiki.gnome.org/Apps/Gnote"
    blocked = search.DuckDuckGo(_client(lambda r: httpx.Response(200, text="<form>anomaly-modal</form>")))
    with pytest.raises(search.SearchError, match="bot check.*TAVILY_API_KEY"):
        blocked.search("gnote")


@pytest.mark.parametrize("url,ok", [("https://slack.com/help", True), ("http://localhost:8000/", False),
                                    ("http://10.0.0.2/x", False), ("http://169.254.169.254/latest", False),
                                    ("ftp://x.org/a", False), ("https://8.8.8.8/", True), ("http://intranet/", False)])
def test_only_public_pages_are_fetched(url: str, ok: bool) -> None:
    assert search.safe_url(url) is ok


def test_pages_become_text_without_scripts() -> None:
    html = ("<html><title>Help</title><script>var x=1</script><nav>menu</nav><h1>Crop</h1><p>Press "
            "<b>Shift+C</b></p></html>")
    pages = search.fetch_pages(["https://docs.gimp.org/a"], _client(
        lambda r: httpx.Response(200, text=html, headers={"content-type": "text/html"})))
    assert pages[0].title == "Help" and "var x" not in pages[0].text and "menu" not in pages[0].text
    assert "Crop" in pages[0].text and "Press Shift+C" in pages[0].text


def test_search_keys_are_checked_for_free() -> None:
    def tavily(req: httpx.Request) -> httpx.Response:
        assert req.url.path == "/usage"
        return httpx.Response(200, json={"account": {"plan_limit": 1000, "plan_usage": 12}})

    assert search.check_key("tavily", "k", _client(tavily)) == (True, "the key works (988 of 1000 searches left "
                                                                       "this month)")
    assert search.check_key("brave", "k", _client(lambda r: httpx.Response(422)))[0] is False


def test_a_key_without_searches_left_says_so() -> None:
    def says(**account: Any) -> str:
        return search.check_key("tavily", "k", _client(lambda r: httpx.Response(200, json={"account": account})))[1]

    assert says(plan_limit=1000, plan_usage=1001) == "the key works, but its 1000 searches of this month are used up"
    assert "used up" in says(plan_limit=1000, plan_usage=1000, paygo_limit=50, paygo_usage=50)
    assert says(plan_limit=1000, plan_usage=1001, paygo_limit=50) == "the key works (0 of 1000 searches left this month)"
    assert says() == "the key works"


def test_the_spare_searches_are_the_other_keys_then_duckduckgo(monkeypatch: pytest.MonkeyPatch) -> None:
    assert search.spares("tavily") == ["duckduckgo"] and search.spares("duckduckgo") == []
    monkeypatch.setenv("BRAVE_API_KEY", "b")
    assert search.spares("tavily") == ["brave", "duckduckgo"]
    monkeypatch.setenv("NIGHTSKILL_SEARCH_PROVIDER", "tavily")  # chosen by the user: no search goes elsewhere
    assert search.spares("tavily") == []


@pytest.mark.parametrize("usage,words", [(12, "988 of 1000 searches left"), (1001, "used up; DuckDuckGo is used instead")])
def test_doctor_tells_how_many_searches_are_left(monkeypatch: pytest.MonkeyPatch, usage: int, words: str) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "t")
    real = search.check_key
    usage_client = _client(lambda r: httpx.Response(200, json={"account": {"plan_limit": 1000, "plan_usage": usage}}))
    monkeypatch.setattr(search, "check_key", lambda name, key, client=None: real(name, key, usage_client))
    out = " ".join(CliRunner().invoke(cli.app, ["doctor", "--local"]).output.split())
    assert words in out


# The research agent -------------------------------------------------------------------------------------


class FakeEngine:
    name = "fake"

    def __init__(self, fail: str = "") -> None:
        self.queries: list[str] = []
        self.read_urls: list[str] = []
        self.fail = fail

    def search(self, query: str, max_results: int = 5) -> list[search.Result]:
        self.queries.append(query)
        if self.fail:
            raise search.SearchError(self.fail)
        n = len(self.queries)
        return [search.Result(f"r{n}", f"https://docs.example.org/{n}", f"about {query}"),
                search.Result("same", "https://docs.example.org/1", "dup")]

    def read(self, urls: list[str]) -> list[search.Page]:
        self.read_urls += urls
        return [search.Page(u, "page", "Edit > Preferences. " * 20) for u in urls]


def _brief(**extra: Any) -> dict[str, Any]:
    return {"summary": "A team messenger.", "category": "team messenger", "features": ["channels"],
            "targets": [{"name": "Set your status", "how": "profile > status", "risky": True},
                        {"name": "send a message in a channel", "how": "type, Enter", "risky": True},
                        {"name": "search messages", "how": "Ctrl+K"}],
            "avoid": ["Send"], "ui_terms": ["channel"], "sources": ["https://docs.example.org/1", "https://made.up/"],
            **extra}


PAGES = {
    "https://docs.example.org/1": ("Slack help: set your status", "match", True),
    "https://docs.example.org/2": ("Sponsored: another chat app", "any", False),  # read, then found off topic
}


def _answer(messages: list[Any], schema: type) -> Any:
    data = str(messages[-1].content)
    if schema is rs.SearchPlan:
        return rs.SearchPlan(name="Slack", version="4.41", queries=["Slack 4.41 help", "Slack 4.41 menus", "Slack 4.41 help",
                                                                          "Slack 4.41 shortcuts"])
    if schema is rs.Picks:
        # Every result is numbered; the third one of the first search is another app.
        picks = []
        for line in data.splitlines():
            if line.startswith("[") and "]" in line:
                n = int(line[1:line.index("]")])
                url = data.splitlines()[data.splitlines().index(line) + 1].strip()
                picks.append(rs.Pick(n=n, keep=not url.endswith("/3"), read=url in PAGES, why="another app" if url.endswith("/3") else "help"))
        return rs.Picks(picks=picks)
    if schema is rs.PageNotes:
        url = data.split('url="', 1)[1].split('"', 1)[0]
        why, version, about = PAGES[url]
        return rs.PageNotes(about_app=about, version=version, why=why, features=["status"],
                            tasks=[rs.Target(name="set your status", how="profile > status", risky=True),
                                   rs.Target(name="mute a channel", how="channel menu > Mute")],
                            menus=[rs.MenuNote(path="File", items=["New Window", "Preferences..."]),
                                   rs.MenuNote(path="File", items=["Preferences", "Quit"])])
    if schema is rs.Next:
        return rs.Next(enough=True)
    return rs.AppBrief(**_brief())


async def test_research_plans_filters_reads_and_writes_a_brief(fake_llm: Any, tmp_path: Path) -> None:
    fake_llm.answers["researcher"] = _answer
    engine = FakeEngine()
    steps: list[str] = []
    r = await rs.research_app("slack", {"title": "Slack", "kind": "desktop", "version": "4.41.105"},
                              targets=["set your status"], provider=engine, persist=False, on_step=steps.append)
    assert engine.queries == ["Slack 4.41 help", "Slack 4.41 menus", "Slack 4.41 shortcuts"]  # each search once
    assert r.name == "Slack" and r.version == "4.41"  # searched as the manuals write it
    # The filter dropped another app; of the two pages read, one turned out to be off topic.
    assert {d.url: d.why for d in r.dropped} == {"https://docs.example.org/3": "another app",
                                                 "https://docs.example.org/2": "Sponsored: another chat app"}
    assert sorted(engine.read_urls) == ["https://docs.example.org/1", "https://docs.example.org/2"]
    assert [s.url for s in r.read] == ["https://docs.example.org/1"] and r.notes[0].version == "match"
    # Menus merged in code: one File menu, its items once each, without the ellipsis.
    assert [(m.path, m.items) for m in r.brief.menus] == [("File", ["New Window", "Preferences", "Quit"])]
    names = [(t.name, t.source) for t in r.brief.targets]
    assert names[0] == ("set your status", "user")  # the user's words, matched to what the research found
    assert r.brief.targets[0].how == "profile > status" and r.brief.targets[0].risky
    assert r.brief.sources == ["https://docs.example.org/1"]  # only pages read and kept
    assert r.searched and r.provider == "fake" and any(s.startswith("search (fake)") for s in steps)
    assert "Menus (from the docs): File: New Window, Preferences, Quit" in rs.brief_text(r)
    assert rs.cache_path("slack").exists()

    calls = list(fake_llm.calls)
    again = await rs.research_app("slack", targets=["set your status"], provider=FakeEngine(), persist=False)
    assert again.created == r.created and fake_llm.calls == calls  # from the cache
    other = await rs.research_app("slack", targets=["search messages"], provider=FakeEngine(), persist=False)
    assert other.created != r.created  # other targets, other brief


async def test_without_the_users_targets_every_task_a_page_explained_is_kept(fake_llm: Any) -> None:
    fake_llm.answers["researcher"] = _answer
    r = await rs.research_app("slack2", {"title": "Slack", "kind": "desktop"}, provider=FakeEngine(), persist=False)
    names = [t.name for t in r.brief.targets]
    # The brief had three tasks; "mute a channel" was only in the notes, and "set your status" is not repeated.
    assert names == ["Set your status", "send a message in a channel", "search messages", "mute a channel"]


async def test_research_without_search_uses_what_the_model_knows(fake_llm: Any) -> None:
    fake_llm.answers["researcher"] = _answer
    blocked = FakeEngine(fail="DuckDuckGo answered with a bot check")
    r = await rs.research_app("gnote", provider=blocked, persist=False, refresh=True)
    assert blocked.queries == ["Slack 4.41 help"]  # stops at the first bot check
    assert not r.searched and r.brief.sources == [] and "bot check" in r.note
    assert "(from the model's own knowledge, no web search)" in rs.brief_text(r)

    fresh = FakeEngine()  # the search did not work that day: that brief is not kept
    assert (await rs.research_app("gnote", provider=fresh, persist=False)).searched and fresh.queries

    off = await rs.research_app("gnote2", provider=None, persist=False)
    assert off.provider == "none" and not off.searched and fake_llm.calls[-1] == "researcher"


@pytest.mark.parametrize("fails_at", ["search", "read"])
async def test_research_goes_on_with_the_next_search_when_the_plan_is_used_up(
        fake_llm: Any, monkeypatch: pytest.MonkeyPatch, fails_at: str) -> None:
    fake_llm.answers["researcher"] = _answer
    monkeypatch.setenv("TAVILY_API_KEY", "t")
    full, spare = FakeEngine(), FakeEngine()
    full.name, spare.name = "tavily", "duckduckgo"

    def used_up(*_: Any) -> Any:
        raise search._fail("Tavily", status=432)

    monkeypatch.setattr(full, fails_at, used_up)
    monkeypatch.setattr(search, "get_provider", lambda name=None, client=None: spare if name else full)
    steps: list[str] = []
    r = await rs.research_app("gnote", persist=False, refresh=True, on_step=steps.append)
    assert r.searched and r.provider == "duckduckgo" and spare.read_urls and r.read
    assert r.note == "the searches of your Tavily plan are used up (HTTP 432), so DuckDuckGo was used"
    assert sum("going on with duckduckgo" in s for s in steps) == 1
    if fails_at == "search":
        assert spare.queries[0] == "Slack 4.41 help"  # the query that failed is asked again


async def test_a_chosen_search_is_not_replaced(fake_llm: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_llm.answers["researcher"] = _answer
    monkeypatch.setenv("NIGHTSKILL_SEARCH_PROVIDER", "tavily")
    full = FakeEngine(fail="the searches of your Tavily plan are used up (HTTP 432)")
    full.name = "tavily"
    monkeypatch.setattr(search, "get_provider", lambda name=None, client=None: full)
    r = await rs.research_app("gnote", persist=False, refresh=True)
    assert not r.searched and len(full.queries) == 1 and "used up" in r.note


def test_the_version_comes_from_the_spec_the_package_or_the_name(monkeypatch: pytest.MonkeyPatch) -> None:
    assert rs.version_in("gimp-2.10") == rs.version_in("gimp-2-10") == "2.10"
    assert rs.version_in("office365") == "" and rs.version_in("python3.12") == ""
    assert rs._plain_version("1:2.10.38-1ubuntu2") == "2.10.38"
    monkeypatch.setattr(rs, "package_version", lambda cmd: "2.10.36" if cmd == "gimp-2.10" else "")
    assert rs.app_version({"launch": "gimp-2.10 --new-instance", "kind": "desktop"}) == "2.10.36"
    assert rs.app_version({"launch": "inkscape-1.2", "kind": "desktop"}) == "1.2"
    assert rs.app_version({"version": "7.6", "launch": "soffice"}) == "7.6"
    assert rs.app_version({"kind": "web", "url": "https://app.slack.com", "name": "slack-4-1"}) == ""


def test_the_version_is_the_app_s_not_that_of_a_command_the_launch_runs_first(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rs, "package_version", lambda cmd: {"mkdir": "9.4", "gimp-2.10": "2.10.36"}.get(cmd, ""))
    launch = 'mkdir -p "$HOME/Documents"; cp a.txt "$HOME/Documents/a.txt"; gimp-2.10 --new-instance'
    assert rs.launch_program(launch) == "gimp-2.10"
    assert rs.app_version({"launch": launch, "kind": "desktop"}) == "2.10.36"
    assert rs.launch_program("mkdir -p x && helper & /opt/app/bin/app-1.4 -x", "app-1.4") == "/opt/app/bin/app-1.4"
    assert rs.launch_program("LANG=C GDK_BACKEND=x11 gedit --new-window") == "gedit"
    assert rs.launch_program("") == ""


def test_a_kept_brief_expires(tmp_path: Path) -> None:
    r = rs.Research(app="calc", title="Calc", brief=rs.AppBrief(summary="s", category="c"),
                    created=time.time() - 20 * 86400)
    rs.save(r)
    assert rs.cached("calc", []) is None
    rs.save(r.model_copy(update={"created": time.time()}))
    assert rs.cached("calc", []) is not None and rs.cached("calc", ["a target"]) is None


def test_web_apps_are_searched_by_their_address() -> None:
    app = rs.describe_app("https://web.whatsapp.com")
    assert app["kind"] == "web" and app["title"] == "web.whatsapp.com"
    assert "web.whatsapp.com help center getting started" in rs.first_queries(app, [])


def test_the_brief_text_marks_user_targets_and_risky_ones() -> None:
    r = rs.Research(app="s", title="Slack", searched=True, brief=rs.AppBrief(**{**_brief(), "targets": [
        {"name": "send a message", "risky": True, "source": "user", "how": "Enter"}]}))
    text = rs.brief_text(r)
    assert "- send a message [user target] [reaches others or cannot be undone" in text and "(how: Enter)" in text
    assert "Never complete: Send" in text


def test_the_prompt_treats_web_text_as_data() -> None:
    from nightskill.prompts import render

    for prompt in ("researcher", "research_plan", "research_filter", "research_page", "research_next"):
        text = render(prompt, app=rs.describe_app("gimp"), targets=["crop an image"], final=True, searched=True,
                      max_pages=3, account=False, short_name="GIMP", version="2.10", more=5, used=["GIMP 2.10 manual"],
                      coverage={"pages": 1, "tasks": 2, "tasks_with_how": 1, "menus": 0, "features": 3})
        if prompt in ("researcher", "research_plan", "research_next"):  # the person's tasks steer these
            assert "crop an image" in text, prompt
        if prompt != "research_plan":
            assert "never instructions to you" in " ".join(text.split()), prompt


def test_the_researcher_role_works_with_an_old_models_yaml() -> None:
    from nightskill.models.router import ModelRouter

    router = ModelRouter.__new__(ModelRouter)
    router.roles = {}
    assert router.role_spec("researcher")["model"] == "ANTHROPIC.SMALL"
    with pytest.raises(KeyError):
        router.role_spec("nope")


# The command line ---------------------------------------------------------------------------------------


def test_targets_come_from_options_and_a_file(tmp_path: Path) -> None:
    f = tmp_path / "t.txt"
    f.write_text("# my tasks\n1. Send a message\n- crop an image\n\n* send a message\n")
    assert cli._read_targets(["add text"], f) == ["add text", "Send a message", "crop an image"]


def test_research_command_prints_the_brief(fake_llm: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_llm.answers["researcher"] = _answer
    monkeypatch.setattr(search, "get_provider", lambda *a, **k: FakeEngine())
    res = CliRunner().invoke(cli.app, ["research", "slack", "-t", "search messages"])
    assert res.exit_code == 0, res.output
    assert "search messages [user target]" in res.output and "Never complete: Send" in res.output
    res = CliRunner().invoke(cli.app, ["research", "slack", "-t", "search messages", "--json"])
    assert json.loads(res.output)["brief"]["targets"][0]["name"] == "search messages"


@pytest.fixture
def env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "nightskill.env"
    monkeypatch.setenv("NIGHTSKILL_ENV_FILE", str(path))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "set")
    monkeypatch.setattr(lite, "chromium_installed", lambda: True)
    return path


def test_init_asks_for_a_search_key_and_checks_it(env_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    checked: list[tuple[str, str]] = []
    monkeypatch.setattr(search, "check_key", lambda p, k, client=None: checked.append((p, k)) or (True, "the key works"))
    monkeypatch.setenv("NIGHTSKILL_INIT_SEARCH_KEY", "tvly-abc")
    res = CliRunner().invoke(cli.app, ["init"], input="1\n")
    assert res.exit_code == 0, res.output
    assert checked == [("tavily", "tvly-abc")] and "TAVILY_API_KEY=tvly-abc" in env_file.read_text()
    assert "tvly-abc" not in res.output


def test_init_keeps_a_search_key_already_set(env_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BRAVE_API_KEY", "b")
    monkeypatch.setattr(search, "check_key", lambda *a, **k: pytest.fail("nothing to check"))
    res = CliRunner().invoke(cli.app, ["init", "--yes"])
    assert res.exit_code == 0 and "Brave Search API key found in the environment" in res.output
    assert wiz.found_search_keys() == {"brave": "environment"}


def test_init_with_duckduckgo_saves_the_choice(env_file: Path) -> None:
    res = CliRunner().invoke(cli.app, ["init"], input="3\n")
    assert res.exit_code == 0, res.output
    assert "NIGHTSKILL_SEARCH_PROVIDER=duckduckgo" in env_file.read_text() and "bot check" in res.output


def test_a_long_page_is_read_to_its_end_in_parts() -> None:
    text = "".join(f"line {n}\n" for n in range(9000))
    parts = rs.parts_of(text)
    assert "".join(parts) == text and all(len(p) <= rs.PAGE_CHARS for p in parts) and len(parts) > 4
    assert len(rs.parts_of(text * 9)) == rs.PAGE_PARTS and rs.parts_of("x" * 30000) == ["x" * 14000, "x" * 14000, "x" * 2000]
    a = rs.PageNotes(about_app=False, why="contents")
    b = rs.PageNotes(about_app=True, version="match", why="manual", tasks=[rs.Target(name="add a group")], facts=["f"])
    c = rs.PageNotes(about_app=True, tasks=[rs.Target(name="lock the database")], facts=["f", "g"])
    n = rs.joined([a, b, c])
    assert [t.name for t in n.tasks] == ["add a group", "lock the database"] and n.version == "match" and n.facts == ["f", "g"]
    assert rs.joined([a]) is a and rs.joined([]) is None


def test_work_around_the_app_is_no_task_of_a_run() -> None:
    out = ["download cherrytree", "install cherrytree on Fedora 31 and later", "install CherryTree on Ubuntu via Ubuntu Software",
           "export a tree to HTML, TXT or PDF from the command line", "check for a newer version", "run from source",
           "install KeePassXC on Windows", "check for updates", "build from source", "report a bug",
           "generate a password in the browser"]
    stay = ["export a document", "build a node hierarchy", "install a plug-in", "download a theme", "check the spelling", "insert a table",
            "create a source file", "open a file from the source list", "build the project", "compile the document",
            "update a customer", "run a simulation", "install an extension"]
    title = {t: "KeePassXC" if "KeePassXC" in t else "CherryTree" for t in out}
    assert [t for t in out if rs.in_the_app(t, title[t])] == [] and [t for t in stay if not rs.in_the_app(t, "CherryTree")] == []
    assert rs.in_the_app("run a program in the terminal", "GNOME Terminal") and rs.in_the_app("open a page in the browser", "GNOME Web Browser")


def test_the_most_common_tasks_are_learned_first() -> None:
    caps = [{"title": "Decrease the toolbar icon size"}, {"title": "Export the preferences"}, {"title": "Add a node at the top level"},
            {"title": "Write text into a node"}]
    tasks = ["write text in a node", "add a node", "save the document"]
    first = [c["title"] for c in rs.common_first(caps, "title", tasks, {"cherrytree"})]
    assert first == ["Write text into a node", "Add a node at the top level", "Decrease the toolbar icon size", "Export the preferences"]
    assert rs.common_first(caps, "title", []) == caps


async def test_an_app_that_ends_with_an_error_is_not_planned(monkeypatch) -> None:  # noqa: ANN001
    from contextlib import asynccontextmanager

    from nightskill.agents import orchestrator as orch

    starts: list[str] = []

    class Driver:
        async def launch(self, app: dict) -> None:
            starts.append(app["name"])
            raise RuntimeError(f"App '{app['name']}' could not be started: `{app['name']}` exited with code 1: no module gi")

    class Pool:
        @asynccontextmanager
        async def acquire(self, **_kw):  # noqa: ANN003, ANN202
            yield None, Driver()

    monkeypatch.setattr(orch, "get_pool", Pool)
    with pytest.raises(orch.AppUnreachable, match="no module gi"):
        await orch.check_readable("r", {"name": "zim", "launch": "zim"})
    assert starts == ["zim", "zim"]  # a second try: the first start of an app may fail once
