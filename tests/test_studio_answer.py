"""Studio: the answer is somewhere else on this page. nightskill shows the page, asks whether it is this one, and remembers the place."""

from __future__ import annotations

from dataclasses import replace

import pytest

from nightskill import share
from nightskill import web_job as W
from nightskill.studio import ask
from nightskill.studio import reading as R
from nightskill.studio import repair
from studio_site import Site
from test_studio_engine import app, home, site  # noqa: F401 - fixtures
from test_watch import chromium  # noqa: F401 - a fixture

FLOW = "population-of-a-town"
OLD = r'^link\ "Province"\n(?:.*\n){0,2}?cell\ "(?P<population>[^"\n]+?)"$'


def facts(site: Site, **more) -> W.WebJob:  # noqa: F811
    """As it was learned at a town whose page says Province."""
    job = W.WebJob(name=FLOW, title="Population of a town", description="Looks it up", site=site.url.split("//")[1],
                   steps=[f'await page.goto("{site.url}/facts");', 'await page.getByLabel("Town").fill("<<town>>");', 'await page.getByLabel("Town").press("Enter");'],
                   reads=[{"step": 2, "pattern": OLD}], answer="<<population>> people", inputs={"town": {"label": "Town", "example": "Bursa"}}, by="nightskill", **more)
    W.save(job)
    return job


@pytest.mark.usefixtures("chromium")
async def test_an_answer_at_another_place_is_shown_and_remembered(app, site):  # noqa: F811
    facts(site)
    assert (await app.ask("run", flow=FLOW, given={"town": "Bursa"}))["answer"] == "3,238,618 people"
    run = await app.ask("run", flow=FLOW, given={"town": "Berlin"})
    cards = {c["id"]: c["kind"] for c in (await app.ask("flow", flow=FLOW))["cards"]}
    assert (run["status"], run["problem"], cards[run["card"]]) == ("failed", "answer", "read")  # pressing Enter did what it should
    look = await app.ask("repair.look", flow=FLOW)
    there = look["controls"][look["pick"]]
    assert (look["kind"], look["label"], look["guess"], look["given"]) == ("answer", "population", "3,596,999", {"town": "Berlin"})
    assert there["name"] == "3,596,999" and there["w"] > 20 and 0 < there["y"] < look["height"] and look["picture"].startswith("data:image/jpeg")
    after = await app.ask("repair.put", flow=FLOW, look=look["id"], pick=look["pick"])
    assert after["placed"] and after["repair"] is None
    for town, people in ("Berlin", "3,596,999"), ("Paris", "2,047,602"), ("Bursa", "3,238,618"):
        assert (await app.ask("run", flow=FLOW, given={"town": town}))["answer"] == f"{people} people"
    share.check(W.load(FLOW).as_dict())


@pytest.mark.usefixtures("chromium")
async def test_a_wrong_answer_is_taken_back_and_not_guessed_again(app, site):  # noqa: F811
    facts(site)
    await app.ask("settings", change={"auto_repair": True})
    assert (await app.ask("run", flow=FLOW, given={"town": "Berlin"}))["status"] == "failed"  # a number is never taken without asking
    look = await app.ask("repair.look", flow=FLOW)
    await app.ask("repair.put", flow=FLOW, look=look["id"], pick=look["pick"])
    back = await app.ask("repair.undo", flow=FLOW)
    assert (back["placed"], back["repair"]["guess"], back["repair"]["pick"]) == (False, "", -1) and "else" not in W.load(FLOW).reads[0]
    look = await app.ask("repair.look", flow=FLOW)
    rank = next(k for k, c in enumerate(look["controls"]) if c["name"] == "1")
    await app.ask("repair.put", flow=FLOW, look=look["id"], pick=rank)
    assert (await app.ask("run", flow=FLOW, given={"town": "Berlin"}))["answer"] == "1 people"  # what the person says counts


@pytest.mark.usefixtures("chromium")
async def test_a_page_without_the_word_is_looked_at_by_a_model(app, site, monkeypatch):  # noqa: F811
    facts(site)
    asked = []

    async def once(system, said, key, *_):
        asked.append((said, key))
        return '{"value": "137,000"}'
    monkeypatch.setattr(ask, "_once", once)
    await app.ask("run", flow=FLOW, given={"town": "Bern"})
    look = await app.ask("repair.look", flow=FLOW)
    assert look["pick"] == -1 and not asked  # not without being told
    look = await app.ask("repair.find", flow=FLOW, key="sk-ant-x")
    assert look["guess"] == "137,000" and "People there" in asked[0][0] and "Bern" in asked[0][0] and "sk-ant" not in asked[0][0]
    await app.ask("repair.put", flow=FLOW, look=look["id"], pick=look["pick"])
    assert (await app.ask("run", flow=FLOW, given={"town": "Bern"}))["answer"] == "137,000 people"


@pytest.mark.usefixtures("chromium")
async def test_what_a_model_makes_up_is_not_taken(app, site, monkeypatch):  # noqa: F811
    facts(site)

    async def once(*_):
        return '{"value": "140,000"}'
    monkeypatch.setattr(ask, "_once", once)
    await app.ask("run", flow=FLOW, given={"town": "Bern"})
    assert (await app.ask("repair.find", flow=FLOW, key="sk-ant-x"))["pick"] == -1


@pytest.mark.usefixtures("chromium")
async def test_what_a_site_says_after_saving_is_never_asked_about(app, site):  # noqa: F811
    facts(site, acts=True)
    run = await app.ask("run", flow=FLOW, given={"town": "Berlin"})
    assert run["status"] != "done" and (await app.ask("flow", flow=FLOW))["repair"] is None


def test_the_place_under_a_heading_is_not_one_in_a_table_of_columns():
    text = 'row\ncolumnheader "Currency"\ncolumnheader "Rate"\nrow\ncell "Euro"\ncell "0.89"'
    assert R.likely(text, ["rate"]) == "" and not any(w.startswith("^row") for w in R.patterns(text, "0.89", "rate"))
    one = 'row\ncolumnheader "Population (2022)[2]"\nrow\nrowheader "City"\ncell\nimg "up"\n724,290\nrow\nrowheader "Rank"\ncell "1"'
    assert R.likely(one, ["population"]) == "724,290"
    assert W.find(one, {"pattern": R.pattern_for(one, "724,290", "value", general=True)}, {}) == [{"value": "724,290"}]


def test_a_line_that_only_has_a_role_is_no_label():
    assert "superscript" not in R.pattern_for('Total\nsuperscript\nlink "[b]"\ncell "9,122"', "9,122", "people")


def test_a_place_that_was_shared_reads_the_same_names(home):  # noqa: F811
    job = W.WebJob(name="a", description="b", site="x.example", steps=['await page.goto("https://x.example/");'], reads=[{"step": 0, "pattern": "(?P<a>x)", "else": ["(?P<b>y)"]}], answer="<<a>>")
    with pytest.raises(share.ShareError):
        share.check(job.as_dict())


def test_a_kept_question_goes_when_the_flow_reads_something_else(home):  # noqa: F811
    job = W.WebJob(name="a", description="b", site="x.example", steps=["s"], reads=[{"step": 0, "pattern": "(?P<a>x)"}])
    repair.keep("a", {"id": "1", "step": 0, "line": "s", "kind": "answer", "read": 0, "label": "b", "front": False, "guess": -1, "controls": []}, None)
    assert repair.waiting(job) is None


@pytest.mark.usefixtures("chromium")
@pytest.mark.parametrize(("status", "problem"), [(429, "busy"), (503, "busy"), (403, "blocked"), (404, "missing")])
async def test_a_site_that_turns_the_visit_away_is_no_changed_page(app, site, monkeypatch, status, problem):  # noqa: F811
    monkeypatch.setattr(W, "WAIT_S", 1)
    facts(site)
    site.busy = status
    run = await app.ask("run", flow=FLOW, given={"town": "Berlin"})
    assert (run["status"], run["problem"]) == ("failed", problem) and (await app.ask("flow", flow=FLOW))["repair"] is None


def test_numbers_with_spaces_and_a_note_behind_them():
    text = 'row\ncolumnheader "Population (2024)[1]"\nrow\nrowheader "City"\ncell "1 954 279 (province)"'
    assert R.likely(text, ["population"]) == "1 954 279"


@pytest.mark.usefixtures("chromium")
async def test_two_layouts_seen_while_teaching_are_both_kept(home, site):  # noqa: F811
    from nightskill.studio.hands import Hands

    hands = Hands()
    try:
        await hands.open(f"{site.url}/facts?q=Bursa", True)
        job, said = await hands.save(title="Population of a town", inputs=[{"label": "Town", "value": "Bursa", "other": "Paris"}], read=[{"name": "population", "value": "3,238,618"}])
    finally:
        await hands.close()
    assert "2,047,602" in said and job.name == FLOW


def test_a_value_that_two_pages_have_under_one_heading():
    row = 'row\ncolumnheader "Population ({})"\nrow\nrowheader "{}"\ncell "{}"\nrow\nrowheader "Metro"\ncell "{}"'
    one, two = row.format("end of 2024", "City", "2,280,484 (province)", "1,816,750"), row.format("2022 census", "City/State", "3,596,999", "6,144,600").replace("Metro", "Urban")
    assert R.on_both(one, two, ["metro population", "Population"], "1,816,750") == ("Population", "2,280,484", "3,596,999")
    assert R.on_both(one, two, ["Population"], "2,280,484") is None


@pytest.mark.usefixtures("chromium")
async def test_an_answer_says_nothing_that_was_only_true_once(home, site):  # noqa: F811
    from nightskill.studio.hands import Hands, HandsError

    hands = Hands()
    try:
        await hands.open(f"{site.url}/facts?q=Bursa", True)
        with pytest.raises(HandsError, match="the answer says 2024"):
            hands.job("Population of a town", inputs=[{"label": "Town", "value": "Bursa"}], read=[{"name": "population", "value": "3,238,618"}], answer="{population} people in 2024")
    finally:
        await hands.close()


@pytest.mark.usefixtures("chromium")
async def test_words_beside_the_answer_do_not_stop_a_flow_that_only_looks_something_up(home, site):  # noqa: F811
    from nightskill.studio.hands import Hands

    hands = Hands()
    try:
        await hands.open(f"{site.url}/facts?q=Bursa", True)
        job, _ = hands.job("Population of a town", inputs=[{"label": "Town", "value": "Bursa"}], read=[{"name": "population", "value": "3,238,618"}], done_text="Province")
    finally:
        await hands.close()
    assert len(job.reads) == 1
    old = replace(job, reads=[*job.reads, {"step": 0, "pattern": "words of the first page"}])  # as it was saved before
    browser = W.Browser()
    try:
        assert (await W.run(old, {"town": "Bursa"}, browser)).startswith("3,238,618")
    finally:
        await browser.close()


@pytest.mark.usefixtures("chromium")
async def test_a_very_long_page_is_asked_about_at_once(app, site):  # noqa: F811
    facts(site)
    site.more = "<p style='height:60000px'>And much more</p>"
    assert (await app.ask("run", flow=FLOW, given={"town": "Berlin"}))["status"] == "failed"
    asked = (await app.ask("flow", flow=FLOW))["repair"]
    look = await app.ask("repair.look", flow=FLOW, id=asked["id"])
    assert (look["height"], look["controls"][look["pick"]]["name"]) == (3000, "3,596,999") and look["picture"].startswith("data:image/jpeg")


@pytest.mark.usefixtures("chromium")
async def test_a_page_that_gives_no_picture_is_asked_about_all_the_same(app, site, monkeypatch):  # noqa: F811
    from playwright.async_api import Error, Page

    async def never(self, **how):
        raise Error("Timeout 5000ms exceeded.")

    monkeypatch.setattr(Page, "screenshot", never)
    facts(site)
    await app.ask("run", flow=FLOW, given={"town": "Berlin"})
    asked = (await app.ask("flow", flow=FLOW))["repair"]
    look = await app.ask("repair.look", flow=FLOW, id=asked["id"])
    assert (look["picture"], look["controls"][look["pick"]]["name"]) == ("", "3,596,999")


@pytest.mark.usefixtures("chromium")
async def test_a_value_that_the_page_does_not_have_is_named_and_nothing_is_asked(app, site, tmp_path):  # noqa: F811
    job = facts(site)
    W.save(replace(job, steps=job.steps[:1], reads=[{"step": 0, "pattern": r'<<town>>(?P<population>.*)'}]))
    run = await app.ask("run", flow=FLOW, given={"town": 'Atlan"tis'})
    assert (run["status"], run["problem"], run["what"]) == ("failed", "absent", 'Atlan"tis')
    assert (await app.ask("flow", flow=FLOW))["repair"] is None
    file = tmp_path / "towns.csv"
    file.write_text("Town\nAtlantis\n")
    row, = (await app.ask("table.run", flow=FLOW, path=str(file), columns={"town": "Town"}))["missed"]
    assert (row["problem"], row["what"]) == ("absent", "Atlantis")


def test_what_is_absent_is_told_apart_from_what_is_elsewhere():
    values = {"code": "try", "town": "Bern"}
    assert W.absent('cell "TRY"\ncell "55"', {"pattern": r'"<<code|upper>>"\n(?P<rate>x)'}, values) == ""
    assert W.absent('cell "USD"', {"pattern": r'"<<code|upper>>"\n(?P<rate>x)'}, values) == "TRY"
    assert W.absent('cell "USD"', {"pattern": r'"<<code>>"\n(?P<rate>x)', "else": [r'Rate (?P<rate>\d+)']}, values) == ""
    assert W.absent('cell "Berne"', {"pattern": r'(?P<town><<town>>)'}, values) == ""


def test_a_site_that_has_nothing_is_quoted():
    for said in 'No matching books or authors', 'text: No results found for "zzqqxx".', 'heading "0 results"', "There were no results matching the query.", 'text: Your search - x - did not match any documents.', "Sonu\u00e7 bulunamad\u0131":
        assert W.nothing(f'heading "Search"\n{said}\nlink "Home"'), said
    for said in 'link "No. 10 results of 2026"', 'text: No books without covers in 1984', 'cell "120 results"', 'text: Not only results count', 'link "Terms"':
        assert W.nothing(said) == "", said


def test_capitals_of_an_input_do_not_count():
    assert W.find('link "Berlin"\ncell "3"', {"pattern": r'"<<town>>"\ncell "(?P<n>\d)"'}, {"town": "berlin"}) == [{"n": "3"}]


SHELF = """list
listitem
link "{0}"
url: ../one.html
img "{0}"
heading "{0}" [level=3]
link "{0}"
url: ../one.html
\u00a3{1}
In stock
listitem
heading "Another one" [level=3]
\u00a349.43
In stock"""


def _shelves() -> tuple[str, str, str]:
    return SHELF.format("Only the Mountains", "45.17"), SHELF.format("A Light in the Attic", "51.77"), SHELF.format("Sharp Things", "1,047.82")


def test_the_title_of_the_first_entry_of_a_list_is_no_label():
    """The price of the first book: another shelf has another book there. What was read there with another value shows which way holds."""
    one, two, three = _shelves()
    ways = [w for w in R.patterns(one, "\u00a345.17", "price") if W.find(two, {"pattern": w}, {})]
    assert ways and W.find(two, {"pattern": ways[0]}, {}) == [{"price": "\u00a351.77"}] and W.find(three, {"pattern": ways[0]}, {}) == [{"price": "\u00a31,047.82"}]
    assert "Mountains" in R.pattern_for(one, "\u00a345.17", "price"), "from one page alone it is not known"
    assert not R.same_kind('^Total\n(?P<a>.+?)$', "5", "a") and not R.same_kind('^link\\ "Name"\n(?P<a>.+?)$', "Ada", "a"), "a label stays one, and a text looks like any other"


def test_an_answer_shown_twice_under_another_title_is_not_asked_about_a_third_time():
    one, two, three = _shelves()
    job = W.WebJob(name="a", description="b", site="x.example", steps=["s"], reads=[{"step": 0, "pattern": R.pattern_for(one, "\u00a345.17", "price")}], answer="<<price>>")
    seen = {"step": 0, "line": "s", "kind": "answer", "read": 0, "label": "price", "text": two, "values": {}, "controls": [{"name": "\u00a351.77"}]}
    after = repair.repaired(job, seen, 0)
    assert [W.find(page, after.reads[0], {})[0]["price"] for page in (one, two, three)] == ["\u00a345.17", "\u00a351.77", "\u00a31,047.82"]
