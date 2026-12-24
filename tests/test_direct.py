"""A tool that reads a list asks the site's own data address, when what it gives is what the page shows."""

import http.server
import json
import threading
import time
from typing import Any, Iterator
from urllib.parse import parse_qs, urlparse

import pytest

from nightskill.generation import direct
from nightskill.runtime import ns_runtime as rt
from tests.test_autostart import machine  # noqa: F401 - a daemon the first call starts

BOOKS = [("Dune", "Frank Herbert", 412), ("Emma", "Jane Austen", 1474), ("Persuasion", "Jane Austen", 249), ("Ulysses", "James Joyce", 730)]
ENTRIES = [{"id": i, "title": t, "author": {"name": a}, "pages": p, "note": "not shown"} for i, (t, a, p) in enumerate(BOOKS, 1)]
ROWS = [f"{t} {a} {p:,} pages Open" for t, a, p in BOOKS]


def _match(rows: list[str], entries: list[dict], text: str | None = None) -> dict | None:
    return direct.match(rows, entries, " ".join(rows) if text is None else text)


def test_the_fields_of_an_entry_are_the_ones_the_page_shows() -> None:
    m = _match(ROWS, ENTRIES)
    assert m["key"] == ("title",) and m["extra"] == [] and len(m["names"]) == 4
    assert m["fields"] == [("title",), ("author", "name"), ("pages",), ("id",)]  # never the note: the page does not show it


@pytest.mark.parametrize("rows,entries,text", [
    (ROWS[1:3], ENTRIES, None),  # the page filters what its server sent
    (list(reversed(ROWS)), ENTRIES, None),  # and sorts it
    ([r.replace("pages", f"{n} in stock") for n, r in enumerate(ROWS)], ENTRIES, None),  # a row says more than its entry
    (ROWS, [{"id": 1}, {"id": 2}], None),
])
def test_a_list_that_is_not_the_page_is_not_taken(rows, entries, text) -> None:
    assert _match(rows, entries, text) is None


def test_the_rows_below_the_screen_count_when_the_page_has_them() -> None:
    assert _match(ROWS[:2], ENTRIES, " ".join(ROWS))["names"] == ["dune", "emma"]
    assert _match(ROWS[:2], ENTRIES, " ".join(ROWS[:3])) is None


def test_an_entry_of_several_rows_cut_as_a_snapshot_cuts_them() -> None:
    """The search of a package registry: a card with its counts and links as entries of their own."""
    entries = [{"id": "serde", "name": "serde", "description": "A generic serialization/deserialization framework", "downloads": 1993493571,
                "max_version": "1.0.230", "newest_version": "1.0.230", "homepage": "https://serde.rs", "repository": "https://x.io/serde",
                "updated_at": "2026-12-09T10:00:00Z", "keywords": None, "badge": "gold"},
               {"id": "serde-saphyr", "name": "serde-saphyr", "description": "YAML (de)serializer for Serde, emphasizing panic-free parsing and good errors",
                "downloads": 34878158, "max_version": "3.1.0", "newest_version": "3.1.0", "homepage": None, "repository": "https://x.io/saphyr",
                "updated_at": "2026-12-14T10:00:00Z", "keywords": None, "badge": "iron"}]
    rows = []
    for e, ago in zip(entries, ("14 days ago", "9 days ago")):
        rows += [f"{e['name']} v{e['max_version']} {e['description']} All-Time Downloads : {e['downloads']:,}"[:80].rstrip(),
                 f"All-Time Downloads : {e['downloads']:,}", f"Updated: {ago}", *(["Homepage"] if e["homepage"] else []), "Repository"]
    m = _match(["Browse", *rows], entries, " ".join(e["name"] for e in entries))
    assert m["key"] in (("id",), ("name",)) and m["extra"] == ["Browse"]
    assert {f[0] for f in m["fields"]} - {"id", "name"} == {"description", "downloads", "max_version", "homepage", "repository", "updated_at"}
    third = {**entries[0], "id": "serde_yml", "name": "serde_yml"}  # half of it is below the screen
    more = _match([*rows[:-1], "Homepage", "Documentation", rows[-1], "serde_yml v1.0.230"], [*entries, third], "serde serde-saphyr serde_yml")
    assert more is None  # a link that the second one does not have
    more = _match([*rows, "serde_yml v1.0.230"], [*entries, third], "serde serde-saphyr serde_yml")
    assert more["extra"] == [] and more["names"] == ["serde", "serde-saphyr"] and more["fields"] == m["fields"]
    paid = [*rows[:3], "Paid", *rows[3:]]  # a mark only one of them has, and no field that says it
    assert _match(paid, entries, " ".join(e["name"] for e in entries)) is None


def test_a_date_the_page_writes_in_words_is_the_entrys_own_date() -> None:
    rows = ["Dune updated 3 days ago", "Emma updated yesterday"]
    entries = [{"title": "Dune", "at": "2026-12-20T10:00:00Z"}, {"title": "Emma", "at": "2026-12-22T10:00:00Z"}]
    assert _match(rows, entries)["fields"] == [("title",), ("at",)]
    assert _match(rows, [{"title": e["title"]} for e in entries]) is None


@pytest.mark.parametrize("one,two,calls,address", [
    ("https://x.io/api/books?q=dune&_=171", "https://x.io/api/books?q=jane%20a&_=198", [{"q": "dune"}, {"q": "jane a"}], "https://x.io/api/books?q={q}"),
    ("https://x.io/u/ada/books", "https://x.io/u/bob/books", [{"who": "ada"}, {"who": "bob"}], "https://x.io/u/{who}/books"),
    ("https://x.io/t?state=active", "https://x.io/t?state=done", [{"f": "Active"}, {"f": "Done"}], "https://x.io/t?state={f|lower}"),
    ("https://x.io/t", "https://x.io/t", [{}, {}], "https://x.io/t"),
    ("https://x.io/t", "https://x.io/t", [{"q": "a"}, {"q": "b"}], None),  # the page itself searches
    ("https://x.io/t?p=1", "https://x.io/t?p=2", [{}, {}], None),
    ("https://a.io/t?q=a", "https://b.io/t?q=b", [{"q": "a"}, {"q": "b"}], None),
    ("https://x.io/t?api_key=abc", "https://x.io/t?api_key=abc", [{}, {}], None),
    ("https://x.io/t?x=9f8a7b6c5d4e3f2a1b0c9d8e7f", "https://x.io/t?x=9f8a7b6c5d4e3f2a1b0c9d8e7f", [{}, {}], None),
])
def test_the_address_has_every_argument_and_no_key(one, two, calls, address) -> None:
    assert direct.template([one, two], calls) == address


@pytest.mark.parametrize("value,url", [("jane a", "https://x.io/u/jane%20a"), ("../admin", "https://x.io/u/..%2Fadmin"), ("a?b#c&d", "https://x.io/u/a%3Fb%23c%26d"),
                                       ("..", None), ("", None), (None, None)])
def test_an_argument_does_not_lead_to_another_address(value, url) -> None:
    assert rt.direct_url({"url": "https://x.io/u/{who}"}, {"who": value}) == url


def _spec(contrast: str = "e", **kw: Any) -> dict[str, Any]:
    return {"name": "books_find", "read_only": True, "destructive": False, "params": [{"name": "query", "type": "string"}], "steps": [
        {"op": "type", "role": "searchbox", "name": "Search", "text": "{query}", "clear": True}, {"op": "key", "keys": "Return"},
        {"op": "read", "source": "items"}],
        "tests": [{"args": [{"name": "query", "value": "jane"}], "expect_contains": "Emma", "contrast": [{"name": "query", "value": contrast}]}], **kw}


def _run(q: str, only: list[int], word: str = "") -> dict[str, Any]:
    rows = [f"{ROWS[i]}{word}" for i in only]
    return {"output": json.dumps(rows), "text": " ".join(rows), "requests": [
        {"url": "https://x.io/api/me", "body": '{"name": "Ada"}'}, {"url": f"https://x.io/api/b?q={q}", "body": json.dumps([ENTRIES[i] for i in only])}]}


def test_the_second_search_is_for_a_word_on_the_page() -> None:
    assert direct.other_words("dune", ROWS) == ["emma", "persuasion", "ulysses"]
    assert direct.other_words("dune", [ROWS[0]]) == ["frank"] and direct.other_words("dune", []) == []


def test_two_searches_that_find_one_entry_each_are_enough() -> None:
    calls = [{"query": "dune"}, {"query": "emma"}]
    found = direct.learn(_spec(), [_run("dune", [0]), _run("emma", [1])], calls)
    assert found["url"] == "https://x.io/api/b?q={query}" and ["author", "name"] in found["fields"]
    assert direct.learn(_spec(), [_run("dune", [0], " sold"), _run("emma", [1])], calls) is None  # "sold" is nowhere in the answer
    assert direct.learn(_spec(), [_run("dune", [0]), _run("emma", [0])], calls) is None  # one entry only: too little to go by


def test_only_a_reading_tool_with_a_route_and_two_values_is_looked_at() -> None:
    assert direct.calls_of(_spec()) == [{"query": "jane"}, {"query": "e"}]
    assert direct.calls_of(_spec(read_only=False)) is None and direct.calls_of(_spec(untested="sends")) is None
    assert direct.calls_of(_spec(steps=[{"op": "read", "source": "items"}], params=[])) is None  # what is on the screen now
    assert direct.calls_of(_spec(tests=[{"args": [{"name": "query", "value": "jane"}]}])) is None


PAGE = """<!doctype html><meta charset=utf-8><title>Books</title><form><input type=search aria-label=Search></form><ul></ul><script>
document.querySelector('form').onsubmit = async (e) => { e.preventDefault();
  const r = await fetch('%s?q=' + encodeURIComponent(document.querySelector('input').value));
  document.querySelector('ul').innerHTML = ((d) => d.data || d.rows)(await r.json()).map(b => `<li>${b.title} ${b.author.name} ${b.pages.toLocaleString('en-US')}</li>`).join(''); };
</script>"""


class Site:
    def __init__(self) -> None:
        self.asked: list[tuple[str, bool]] = []  # each data request, and whether it came with the sign-in
        self.broken = False


@pytest.fixture
def site() -> Iterator[tuple[str, Site]]:
    """/ has open data; /mine answers only with the cookie that the page set."""
    s = Site()

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            url, cookie = urlparse(self.path), "sid=ada" in (self.headers.get("cookie") or "")
            status, kind, body = 200, "text/html; charset=utf-8", b""
            if url.path in ("/", "/mine"):
                body = (PAGE % ("/api/mine" if url.path == "/mine" else "/api/books")).encode()
            elif url.path.startswith("/api/"):
                s.asked.append((self.path, cookie))
                q, kind = parse_qs(url.query).get("q", [""])[0].lower(), "application/json"
                found = [e for e in ENTRIES if q in f"{e['title']} {e['author']['name']}".lower()]
                body = json.dumps({"rows": found} if s.broken else {"data": found}).encode()
                status = 401 if url.path == "/api/mine" and not cookie else 200
            else:
                status = 404
            self.send_response(status)
            self.send_header("content-type", kind)
            if url.path == "/mine":
                self.send_header("set-cookie", "sid=ada; HttpOnly; Path=/")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a: Any) -> None:
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}", s
    srv.shutdown()


@pytest.mark.parametrize("path,signed_in,contrast", [("/", False, "zzqx no such entry"), ("/mine", True, "e")])
def test_a_search_is_learned_and_read_without_the_screen(machine: str, site: Any, monkeypatch, chromium: None, path, signed_in, contrast) -> None:  # noqa: F811
    monkeypatch.setenv("NIGHTSKILL_POLICY", "off")
    monkeypatch.setenv("NIGHTSKILL_DIRECT", "0")
    url, s = site
    app = {"name": "books", "title": "Books", "kind": "web", "url": url + path}
    found = direct.look(app, [_spec(contrast)])["books_find"]
    assert found["signed_in"] is signed_in and found["url"].endswith("?q={query}") and found["path"] == ["data"]
    assert "sid" not in json.dumps(found)  # the sign-in stays in the browser

    monkeypatch.setenv("NIGHTSKILL_DIRECT", "1")
    spec, acts = _spec(direct=found), []
    act = rt._act
    monkeypatch.setattr(rt, "_act", lambda a, wait=None: acts.append(a) or act(a, wait))
    began = time.monotonic()
    out = json.loads(rt.run_tool(app, spec, {"query": "austen"}))  # a value it never saw
    fast = time.monotonic() - began
    assert out == [{"title": "Emma", "name": "Jane Austen", "pages": 1474, "id": 2}, {"title": "Persuasion", "name": "Jane Austen", "pages": 249, "id": 3}]
    assert not acts and s.asked[-1] == (f"/api/{'mine' if signed_in else 'books'}?q=austen", signed_in) and fast < 2

    page = {"name": "books_read_page", "read_only": True, "params": [], "steps": [{"op": "read", "source": "items"}]}
    assert json.loads(rt.run_tool(app, page, {})) == ["Emma Jane Austen 1,474", "Persuasion Jane Austen 249"]  # goes there first

    acts.clear()
    s.broken = True  # the site changed: the screen is read instead, and the address is not asked again
    monkeypatch.setattr(rt, "_not_direct", set())
    assert json.loads(rt.run_tool(app, spec, {"query": "dune"})) == ["Dune Frank Herbert 412"]
    assert acts and "books_find" in rt._not_direct


def test_going_back_to_a_search_says_yes_to_nothing(monkeypatch) -> None:
    """A delete after a search that was read without the screen: the page is searched first, as a tool that only looks."""
    seen = []
    monkeypatch.setattr(rt, "run_steps", lambda steps, params: seen.append((rt._sure, rt._answer, params)) or "ok")
    monkeypatch.setattr(rt, "_unseen", (_spec(), {"query": "dune"}))
    monkeypatch.setattr(rt, "_sure", True)
    monkeypatch.setattr(rt, "_answer", True)
    rt._show_unseen({"steps": [{"op": "click", "role": "button", "name": "Delete"}]})
    assert seen == [(False, False, {"query": "dune"})] and rt._sure and rt._answer and rt._unseen is None
    monkeypatch.setattr(rt, "_unseen", (_spec(), {"query": "dune"}))
    rt._show_unseen({"steps": [{"op": "navigate", "text": "https://x.io/"}]})  # it opens its own page
    assert len(seen) == 1 and rt._unseen is None


def test_in_your_own_account_only_the_signed_in_browser_asks(monkeypatch) -> None:
    tried = []
    run = {"output": json.dumps(ROWS), "requests": [{"url": "https://x.io/b", "body": json.dumps(ENTRIES)}], "text": " ".join(ROWS)}

    class C:
        def __enter__(self): return self
        def __exit__(self, *a): return None
        def raise_for_status(self): return self
        def post(self, *a, **k): return self
        def get(self, *a, **k): return self
        def json(self): return {"requests": run["requests"], "text": run["text"]}

    monkeypatch.setenv("NIGHTSKILL_DIRECT", "0")
    for name, do in {"_client": C, "reset_app": lambda a: None, "launch": lambda a: False, "run_tool": lambda *a, **k: run["output"],
                     "read_direct": lambda app, spec, p: tried.append(spec["direct"]["signed_in"])}.items():
        monkeypatch.setattr(rt, name, do)
    spec = _spec(params=[], tests=[])
    assert direct.look({"kind": "web", "account": True}, [spec]) == {} and set(tried) == {True}
    tried.clear()
    assert direct.look({"kind": "web"}, [spec]) == {} and set(tried) == {False, True}


def test_a_tool_that_acts_never_uses_an_address(monkeypatch) -> None:
    monkeypatch.setattr(rt.httpx, "get", lambda *a, **k: pytest.fail("asked"))
    d = {"url": "https://x.io/{query}", "path": [], "key": ["title"], "fields": [["title"]]}
    assert rt.read_direct({}, _spec(direct=d, read_only=False), {"query": "a"}) is None
    monkeypatch.setenv("NIGHTSKILL_DIRECT", "0")
    assert rt.read_direct({}, _spec(direct=d), {"query": "a"}) is None
