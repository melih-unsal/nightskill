"""Showing a task on the kind of page that office programs have: cards to click on, and fields that suggest names."""

from __future__ import annotations

import pytest

from nightskill import share
from nightskill import web_job as W
from nightskill.studio import flow as F
from nightskill.studio import runs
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


ORDER = """<form method=post action=/add><label>Name <input name=name></label>
<fieldset><legend>Pizza Size</legend>""" + "".join(f"<label><input type=radio name=size value={v}> {v.title()}</label>" for v in ("small", "medium", "large")) + """</fieldset>
<p>Paid already?</p><label><input type=radio name=paid value=y> Yes</label><label><input type=radio name=paid value=n> No</label>
<label><input type=checkbox name=onion value=on> Onion</label>
<label>Branch <select name=branch><option disabled>Pick one</option><option>North</option><option>South</option></select></label><button>Order</button></form>"""


@pytest.mark.usefixtures("chromium", "home")
async def test_what_was_chosen_can_be_another_one_next_time(show, deals):  # noqa: F811
    deals.form = ORDER
    window = await show(f"{deals.url}/add")
    page = window.page
    await page.get_by_label("Name").click()
    await page.keyboard.type("Ada Park")
    for name in ("Medium", "Yes"):
        await page.get_by_role("radio", name=name).click()
    await page.get_by_role("checkbox", name="Onion").click()
    await page.get_by_label("Branch").select_option("South")
    await page.get_by_role("button", name="Order").click()
    job, _ = await ended(window, "Order")
    offered = {"Pizza Size": ["Small", "Medium", "Large"], "Paid": ["Yes", "No"], "Branch": ["North", "South"]}
    assert job.choices == offered and list(job.inputs) == ["name"], "a choice stays the same until the person says otherwise"
    items = [i for c in F.shown(job)["cards"] if c["kind"] == "fill" for i in c["items"]]
    assert [(i["label"], i.get("options")) for i in items if i["kind"] == "choose"] == list(offered.items())
    job = F.change(job, [{"do": "input", "step": i["step"]} for i in items[1:]])
    assert [(v["label"], v["options"]) for v in F.shown(job)["inputs"][1:]] == [("Pizza Size", offered["Pizza Size"]), ("Paid", ["Yes", "No"]), ("Onion", ["yes", "no"]), ("Branch", ["North", "South"])]
    assert list(F.change(job, [{"do": "value", "step": items[0]["step"], "value": "Ada Park"}, {"do": "input", "step": items[0]["step"]}]).inputs)[0] == "name", "in the order of the form"
    browser = W.Browser()
    try:
        for given in ({"name": "Bo", "pizza_size": " large", "paid": "No", "onion": "", "branch": "north"}, {"name": "Cy", "pizza_size": "Small", "paid": "Yes", "onion": "x", "branch": "South"}):
            await W.run(job, given, browser)
        with pytest.raises(W.WebJobError, match="a box is ticked with yes"):
            await W.run(job, {"name": "Di", "pizza_size": "Small", "paid": "Yes", "onion": "maybe", "branch": "South"}, browser)
    finally:
        await browser.close()
    assert deals.saved[1:] == [{"name": "Bo", "size": "large", "paid": "n", "branch": "North"}, {"name": "Cy", "size": "small", "paid": "y", "onion": "on", "branch": "South"}]
    back = F.change(job, [{"do": "value", "step": items[1]["step"], "value": "Small"}, {"do": "value", "step": items[3]["step"], "value": "no"}])
    assert "uncheck()" in back.steps[items[3]["step"]] and '"Small"' in back.steps[items[1]["step"]] and "pizza_size" not in back.inputs
    out, _ = share.ready(job)
    assert not out.choices and "Large" not in str(out.as_dict()) and "North" not in str(out.as_dict()), "what a site offers can be names of people"


def _signed_in(*after: dict) -> list[dict]:
    """A sign-in with a name and a password, and what was done then."""
    at = {"url": "https://shop.test/", "frame": ""}
    return [{"op": "open", "url": "https://shop.test/"}, {**at, "op": "type", "role": "textbox", "name": "User", "value": "ada"},
            {**at, "op": "type", "role": "textbox", "name": "Password", "value": "x", "secret": True}, {**at, "op": "click", "role": "button", "name": "Login"},
            *({**at, "role": "textbox" if e["op"] == "type" else "button", **e} for e in after)]


@pytest.mark.parametrize("name", ["Zip/Postal Code", "Product code", "Müşteri kodu", "Ürün Kodu", "Discount code", "Code"])
def test_a_field_with_code_in_its_name_is_not_the_code_of_a_sign_in(name):
    typed = {"op": "type", "name": name, "value": "KITAP" if name == "Code" else "34000"}
    for after in ([typed], [{"op": "click", "name": "New"}, typed], [{"op": "type", "name": "Name", "value": "Bo"}, typed]):
        job, login = S.job_from(_signed_in(*after, {"op": "click", "name": "Save"}), "Add")
        assert login["how"] == "password" and "<<login.password>>" in str(job.steps) and typed["value"] in [v["example"] for v in job.inputs.values()], "nothing of the job is left out"


@pytest.mark.parametrize("name", ["Code", "Verification code", "Enter the 6-digit code", "Doğrulama kodu", "SMS Kodu", "One-time password", "PIN"])
def test_the_code_of_a_sign_in_is_not_part_of_the_flow(name):
    job, login = S.job_from(_signed_in({"op": "type", "name": name, "value": "482913"}, {"op": "click", "name": "Continue"}, {"op": "type", "name": "Name", "value": "Bo"}, {"op": "click", "name": "Save"}), "Add")
    assert login["how"] == "session" and "482913" not in str(job.as_dict()) and len(job.steps) == 3


@pytest.mark.usefixtures("chromium", "home")
@pytest.mark.parametrize("by", ["click", "enter"])
async def test_what_was_typed_and_cancelled_is_not_asked_for(show, deals, by):  # noqa: F811
    deals.form = """<div id=all><p><b>Lamp</b> <button id=add-lamp>Add</button></p><p><b>Light</b> <button id=add-light>Add</button></p></div>
<form id=f hidden onsubmit="return false"><label>First <input id=a></label><label>Last <input id=b></label><button id=no>Cancel</button><button id=ok type=button>Save</button></form><p id=said role=status></p>
<script>const $ = s => document.querySelector(s); let what; for (const b of document.querySelectorAll('#all button')) b.onclick = () => { what = b.id; $('#all').hidden = true; $('#f').hidden = false; $('#a').value = $('#b').value = ''; };
$('#no').onclick = () => { $('#all').hidden = false; $('#f').hidden = true; }; $('#ok').onclick = () => { $('#said').textContent = `${what} for ${$('#a').value} ${$('#b').value}`; };</script>"""
    window = await show(f"{deals.url}/add")
    page = window.page
    light = page.get_by_role("button", name="Add").nth(1)
    await light.click()
    await page.get_by_label("First").click()
    await page.keyboard.type("Park")
    await (page.keyboard.press("Enter") if by == "enter" else page.get_by_role("button", name="Cancel").click())
    await light.click()
    await page.get_by_label("First").click()
    await page.keyboard.type("Ada")
    await page.get_by_label("Last").click()
    await page.keyboard.type("Park")
    await page.get_by_role("button", name="Save").click()
    job, _ = await ended(window, "Order")
    assert {k: v["example"] for k, v in job.inputs.items()} == {"first": "Ada", "last": "Park"} and sum("add-light" in s for s in job.steps) == 1 and "Cancel" not in str(job.steps), "one of two buttons with the same name goes by its own mark"
    job.reads, job.answer = [{"step": len(job.steps) - 1, "pattern": r'^status: "?(?P<said>[^"\n]+)'}], "<<said>>"
    browser = W.Browser()
    try:
        assert await W.run(job, {"first": "Bo", "last": "Lee"}, browser) == "add-light for Bo Lee"
    finally:
        await browser.close()


LOOSE = """<table><tr><th>First name *</th><td><input placeholder="name@example.com" id=a></td></tr>
<tr><td>Department</td><td><select id=d><option>-<option>Sales</select><input id=b></td></tr></table>
<form novalidate onsubmit="event.preventDefault(); if (this.checkValidity()) document.querySelector('p').textContent = 'The person was added'">
<div class=row><div><span>E-mail</span></div><div><input id=c1 required></div></div><div><label>Phone</label><div><input id=e placeholder="+1 555" required></div></div><button>Submit</button></form><p></p>"""


@pytest.mark.usefixtures("chromium", "home")
async def test_a_field_is_called_what_stands_before_it_and_a_refused_form_is_no_step(show, deals):  # noqa: F811
    deals.form = LOOSE
    window = await show(f"{deals.url}/add")
    page, keys = window.page, window.page.keyboard
    for at, text in ("#a", "Nina"), ("#b", "x"), ("#c1", "nina@example.com"):
        await page.locator(at).click()
        await keys.type(text)
    await page.get_by_role("button", name="Submit").click()
    await page.locator("#e").click()
    await keys.type("555 01 02")
    await page.get_by_role("button", name="Submit").click()
    job, _ = await ended(window, "Add a person")
    labels = [i["label"] for i in job.inputs.values()]
    assert (labels[0], labels[2:]) == ("First name", ["E-mail", "Phone"]) and "Department" not in labels
    assert sum("Submit" in s for s in job.steps) == 1 and "Submit" in job.steps[-1] and job.reads
    assert [i["label"] for i in F.cards(job)[1]["items"]][0] == "First name"


@pytest.mark.usefixtures("chromium", "home")
async def test_an_address_without_https_is_tried_with_http_too(show, deals):  # noqa: F811
    window = await show(deals.url.removeprefix("http://") + "/add")
    assert window.url == f"{deals.url}/add" and window.events[0] == {"op": "open", "url": f"{deals.url}/add"}
    with pytest.raises(Exception, match="ERR_") as refused:
        await show("https://" + deals.url.removeprefix("http://"))  # what was typed whole is not changed
    assert runs.kind_of(refused.value) == "certificate"


@pytest.mark.parametrize("said", ["step 1 did not work (await page.goto(\"https://shop.example\");): Page.goto: Timeout 30000ms exceeded.", "Page.goto: net::ERR_CONNECTION_TIMED_OUT at https://shop.example/"])
def test_a_site_that_does_not_answer_is_slow_and_not_changed(said):
    assert runs.kind_of(ValueError(said)) == "slow"
