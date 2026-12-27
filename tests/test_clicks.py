"""Values that a page takes with clicks: arrows and plus buttons, and keys on the page."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from nightskill import clicks as C
from nightskill import web_job as W
from nightskill.config import _base_settings
from nightskill.studio import flow as F
from nightskill.studio.hands import Hands, HandsError
from nightskill.studio.runs import inputs_of

PAGE = """<!doctype html><title>Visit</title><main>
<div class=cal><button id=prev>Previous month</button> <h2 id=month></h2> <button id=next>Next month</button></div>
<div class=row><span>Guests</span> <span id=n>1</span> <button id=more>+</button></div>
<div><output id=code aria-label=Code></output><div id=pad></div></div>
<button id=ok>Reserve</button><p id=said></p></main><script>
const $ = s => document.getElementById(s), M = 'January February March April May June July August September October November December'.split(' ');
let m = 2026 * 12, n = 1, code = '';
const month = () => M[m % 12] + ' ' + Math.floor(m / 12), draw = () => setTimeout(() => $('month').textContent = month(), 60);
$('month').textContent = month(); $('next').onclick = () => { m++; draw(); }; $('prev').onclick = () => { m--; draw(); };
$('more').onclick = () => { if (n < 9) n++; $('n').textContent = n; };
const pad = () => { $('pad').innerHTML = ''; for (const d of [...'0123456789'].sort(() => Math.random() - .5)) { const b = document.createElement('button'); b.textContent = d;
  b.onclick = () => { code += d; $('code').textContent = code; pad(); }; $('pad').append(b); } }; pad();
$('ok').onclick = async () => { await fetch('/reserve', { method: 'POST', body: JSON.stringify([month(), n, code]) }); $('said').textContent = 'Reserved for ' + n + ' in ' + month(); };
</script>"""


@pytest.fixture
def site(tmp_path, monkeypatch) -> Iterator[tuple[str, list]]:
    monkeypatch.setattr(_base_settings(), "data_dir", tmp_path / "data")
    monkeypatch.setenv("NIGHTSKILL_STUDIO_HEADLESS", "1")
    got: list = []

    class Site(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(PAGE.encode())

        def do_POST(self) -> None:  # noqa: N802
            got.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(204)
            self.end_headers()

        def log_message(self, *a: object) -> None:
            pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/", got
    server.shutdown()


def _ref(h: Hands, name: str) -> str:
    line = next(x for x in h._snap.splitlines() if f'button "{name}"' in x)
    return line.split("[ref=")[1].split("]")[0]


async def _reserve(url: str) -> Hands:
    h = Hands()
    await h.open(url)
    for _ in range(3):
        await h.click(_ref(h, "Next month"))
    for _ in range(3):
        await h.click(_ref(h, "+"))
    for d in "4071":
        await h.click(_ref(h, d))
    await h.click(_ref(h, "Reserve"))
    return h


async def test_clicks_that_set_a_value_become_a_step_that_knows_the_value(site) -> None:
    url, got = site
    h = await _reserve(url)
    try:
        job, _ = await h.save(title="Reserve", inputs=[{"label": "Month", "value": "April 2026"}, {"label": "Guests", "value": "4"}, {"label": "Code", "value": "40-71"}])
    finally:
        await h.close()
    assert len(job.steps) == 5 and job.acts and got == [["April 2026", 4, "4071"]]
    assert job.steps[1].endswith('.click({ until: "<<month>>", within: 1 });') and '"<<code|each>>"' in job.steps[3]
    facts = [F.fact(job, n) for n in range(5)]
    assert [(f["kind"], f.get("how"), f.get("input")) for f in facts[1:4]] == [("type", "until", "month"), ("type", "until", "guests"), ("type", "keys", "code")]
    browser = W.Browser()
    try:
        said = await W.run(job, inputs_of(job, {"month": "December 2027", "guests": "2", "code": "998 877"}), browser)
        assert got[1:] == [["December 2027", 2, "998877"]] and "<<" not in said
        await W.run(job, inputs_of(job, {"month": "January 2026", "guests": "1", "code": "10"}), browser)  # it says so already: no click
        assert got[2:] == [["January 2026", 1, "10"]]
        with pytest.raises(W.WebJobError, match="never '12'"):
            await W.run(job, inputs_of(job, {"month": "March 2026", "guests": "12", "code": "10"}), browser)
        assert len(got) == 3
    finally:
        await browser.close()


def _pad(key: str) -> str:
    return f'await page.getByRole("button", {{ name: "{key}", exact: true }}).click();'


def test_clicks_that_are_mixed_are_taken_apart() -> None:
    plus, ok, values = _pad("+1 year"), _pad("Reserve"), {"year": "1903", "phone": "55-01"}
    steps = [_pad("5"), plus, plus, _pad("5"), _pad("0"), plus, _pad("1"), ok]
    near = [[""], ["1901"], ["1902"], [""], [""], ["1903"], [""], [""]]
    made, pages = C.together(steps, list("abcdefgh"), near, values)
    assert made == [plus.replace("click()", 'click({ until: "1903", within: 1 })'), _pad("<<phone|each>>"), ok] and pages == ["f", "g", "h"]
    # Something else in between may have changed what the clicks after it do: nothing is moved over it
    made, _ = C.together([_pad("5"), _pad("5"), ok, _pad("0"), _pad("1")], list("abcde"), [[""]] * 5, values)
    assert len(made) == 5
    made, _ = C.together([plus, ok, plus, plus], list("abcd"), [["1901"], [""], ["1902"], ["1903"]], values)
    assert made[:2] == [plus, ok] and len(made) == 3 and "until" in made[2]


async def test_a_button_that_runs_from_the_mouse_is_clicked_in_the_end(site) -> None:
    url, got = site
    runs = """() => { let n = 0; const b = document.getElementById('ok'); b.style.position = 'fixed'; b.onpointerenter = () => { if (n++ < 12) b.style.left = (n % 2) * 300 + 'px'; }; }"""
    job = W.WebJob(name="t", site="127.0.0.1", description="", inputs={}, answer="<<n>> in <<month>>", reads=[{"step": 2, "pattern": r"Reserved for (?P<n>\d) in (?P<month>\w+ \d+)"}],
                   steps=[f'await page.goto("{url}");', f"await page.evaluate({json.dumps(runs)});", 'await page.getByRole("button", { name: "Reserve", exact: true }).click();'])
    browser = W.Browser()
    try:
        assert await W.run(job, {}, browser) == "1 in January 2026" and len(got) == 1
    finally:
        await browser.close()


async def test_clicks_that_no_input_explains_stay_as_they_were(site) -> None:
    url, _ = site
    h = await _reserve(url)
    try:
        job, _ = h.job("Reserve")
        assert len(job.steps) == 12 and not any("until" in s or "each" in s for s in job.steps)
        with pytest.raises(HandsError, match=r"numbers for leave_out: 1\. goto.* 2 to 4\. .*Next month.* 5 to 7\. .* 12\. .*Reserve"):
            h.job("Reserve", inputs=[{"label": "Code", "value": "99"}])
        with pytest.raises(HandsError, match=r"leave_out: 1\. goto.* 4\. .*Next month.* 5 to 7\. "):
            h.job("Reserve", inputs=[{"label": "Code", "value": "99"}], leave_out=[2, 3])
    finally:
        await h.close()


def test_a_value_is_a_word_of_its_own() -> None:
    assert C.says("Year 1991", "1991") and C.says("march  2026", "March 2026") and not C.says("1991", "19") and not C.says("x", "")


def test_a_person_can_set_such_a_step_to_the_same_value_every_time_and_back() -> None:
    job = W.WebJob(name="t", site="a.test", description="", reads=[], answer="", inputs={"year": {"label": "Year", "example": "1991"}, "pin": {"label": "PIN", "example": "12"}},
                   steps=['await page.goto("https://a.test");', 'await page.getByRole("button", { name: "+1", exact: true }).click({ until: "<<year>>", within: 1 });',
                          'await page.getByRole("button", { name: "<<pin|each>>", exact: true }).click();'])
    fixed = F.change(job, [{"do": "value", "step": 1, "value": "1988"}])
    assert 'until: "1988", within: 1 }' in fixed.steps[1] and "year" not in fixed.inputs
    asked = F.change(fixed, [{"do": "input", "step": 1, "label": "Year"}])
    assert asked.steps == job.steps and asked.inputs["year"]["example"] == "1988"
    with pytest.raises(F.FlowError):
        F.change(job, [{"do": "value", "step": 2, "value": "3"}])
