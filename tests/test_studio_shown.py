"""Showing a task on the kind of page that office programs have: cards to click on, and fields that suggest names."""

from __future__ import annotations

import pytest

from nightskill import web_job as W
from nightskill.studio import flow as F
from nightskill.studio import shown as S
from studio_site import Site
from test_studio_flow import ended, home, show  # noqa: F401 - fixtures
from test_watch import chromium  # noqa: F401 - a fixture

DEALS = """<style>article{cursor:pointer;border:1px solid;margin:6px;padding:12px}</style>
<input type=search aria-label="Search..." onchange="document.querySelector('#chip').textContent = this.value; for (const a of document.querySelectorAll('article')) a.hidden = !a.textContent.includes(this.value)">
<b id=chip></b><div id=all></div>
<form id=f hidden onsubmit="return false"><h1></h1>
<div style="height:260px"><label for=day>Expected closing</label></div>
<label>Kind <input id=kind value=Call></label>
<label>Owner <input id=owner role=combobox value="Sarah Klein" autocomplete=off></label><ul role=listbox id=names></ul>
<label for=day>Due date</label> <input id=day> <button type=button id=save>Save</button><p id=said role=status></p></form>
<script>
const $ = s => document.querySelector(s), people = ["Priya Nair", "Priya Nairobi", "Marcus Webb"];
$('#all').innerHTML = ["Blue Mesa: Shelving", "Alder Clinics: Cabinets"].map(d => `<article><div><strong>${d}</strong></div><div>$ 41,200.00</div><div>${d.split(':')[0]}</div>
  <div>Sales, no meeting planned, last change some weeks ago by Sarah Klein</div></article>`).join('');
$('#all').onclick = e => { const a = e.target.closest('article'); if (!a) return; $('#all').hidden = true; $('#f').hidden = false; $('h1').textContent = a.querySelector('strong').textContent; };
$('#owner').onfocus = e => e.target.select();
$('#owner').oninput = e => { const t = e.target.value; $('#names').innerHTML = people.filter(p => p.startsWith(t)).map(p => `<li role=option>${p}</li>`).join(''); };
$('#names').onclick = e => { $('#owner').value = e.target.textContent; $('#names').innerHTML = ''; $('#owner').focus(); };
$('#save').onclick = () => { $('#said').textContent = `${$('h1').textContent} was saved for ${$('#owner').value}, ${$('#day').value}, ${$('#kind').value}`; };
</script>"""


@pytest.fixture
def deals():
    s = Site()
    s.form = DEALS
    yield s
    s.close()


@pytest.mark.usefixtures("chromium", "home")
@pytest.mark.parametrize("where", ["name", "price", "edge"])
async def test_a_card_and_a_picked_name_follow_the_inputs(show, deals, where):  # noqa: F811
    window = await show(f"{deals.url}/add")
    page, keys = window.page, window.page.keyboard
    await page.get_by_role("searchbox").click()
    await keys.type("Blue Mesa: Shelving")
    await keys.press("Enter")
    card = page.locator("article").first
    await (card.click(position={"x": 4, "y": 4}) if where == "edge" else card.locator("strong" if where == "name" else "div >> nth=2").click())
    await page.get_by_label("Kind").click()  # looked at, and left as it was
    await page.get_by_label("Owner").click()
    await keys.type("Priya")
    await page.get_by_role("option", name="Priya Nair", exact=True).click()
    await page.locator("#day").click()
    await keys.type("01/05/2027")
    await page.get_by_role("button", name="Save").click()
    job, _ = await ended(window, "Hand over a deal")
    assert {k: v["example"] for k, v in job.inputs.items()} == {"search": "Blue Mesa: Shelving", "owner": "Priya Nair", "due_date": "01/05/2027"}
    assert [v["label"] for v in job.inputs.values()] == ["Search", "Owner", "Due date"]
    assert 'locator("article").getByText("<<search>>", { exact: true }).click()' in job.steps[3]
    assert sum(".fill(" in s for s in job.steps) == 3 and sum('"option"' in s for s in job.steps) == 1
    assert "<<search>>" in [i.get("label") for c in F.cards(job) for i in c["items"]]
    assert "Due date" in [i.get("label") for c in F.cards(job) for i in c["items"]]
    browser = W.Browser()
    try:
        job.reads, job.answer = [{"step": len(job.steps) - 1, "pattern": r'^status: "?(?P<said>[^"\n]+)'}], "<<said>>"
        given = {"search": "Alder Clinics: Cabinets", "owner": "Marcus Webb", "due_date": "01/07/2027"}
        assert await W.run(job, given, browser) == "Alder Clinics: Cabinets was saved for Marcus Webb, 01/07/2027, Call"
    finally:
        await browser.close()


def test_what_was_typed_and_not_picked_stays_as_it_is():
    field = {"op": "type", "role": "combobox", "name": "City", "css": "", "nth": 0, "frame": ""}
    events = [{**field, "value": "Rome"}, {"op": "click", "role": "option", "name": "Oslo"}, {**field, "value": "Oslo"}]
    assert S.picked(events) == events
    events = [{**field, "value": "ro"}, {"op": "click", "role": "option", "name": "Rome"}, {**field, "value": "Rome"}, {"op": "click", "role": "button", "name": "Go"}]
    assert S.picked(events) == [{**field, "value": "Rome"}, events[1], events[3]]
