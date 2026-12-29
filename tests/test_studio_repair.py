"""Studio: a site changes a button, nightskill sees it, asks, and the step is repaired."""

from __future__ import annotations

import base64

import pytest

from nightskill import web_job as W
from nightskill.studio import repair
from nightskill.studio import shown as S
from studio_site import FORM
from test_studio_engine import app, home, saved, site  # noqa: F401 - fixtures
from test_watch import chromium  # noqa: F401 - a fixture

ADA, FLOW = {"name": "Ada Park", "email": "ada@example.com"}, "add-a-customer"
pytestmark = pytest.mark.usefixtures("chromium")


def renamed(site, new: str) -> None:  # noqa: F811
    site.form = FORM.replace("<button>Save</button>", new)


async def test_a_renamed_button_is_seen_asked_about_and_repaired_with_a_yes(app, site):  # noqa: F811
    saved(site)
    renamed(site, "<button type=button>Cancel</button><button>Save customer</button>")
    run = await app.ask("run", flow=FLOW, given=ADA)
    assert (run["status"], run["problem"], run["card"]) == ("failed", "missing", "c2") and site.saved == []
    flow, = await app.ask("flows")
    assert (flow["repair"]["label"], flow["repair"]["guess"], flow["repair"]["front"]) == ("Save", "Save customer", False)
    assert "Cancel" in [c["name"] for c in flow["repair"]["names"]] and "Name:" not in [c["name"] for c in flow["repair"]["names"]]
    look = await app.ask("repair.look", flow=FLOW)
    assert base64.b64decode(look["picture"].partition(",")[2])[:2] == b"\xff\xd8" and look["given"] == ADA
    there = look["controls"][look["pick"]]
    assert there["name"] == "Save customer" and 0 < there["x"] < look["width"] and 0 < there["y"] < look["height"] and there["w"] > 20
    after = await app.ask("repair.put", flow=FLOW, look=look["id"], pick=look["pick"])
    assert after["repair"] is None and after["cards"][2]["items"][0]["label"] == "Save customer" and site.saved == []
    assert (await app.ask("run", flow=FLOW, given=look["given"]))["status"] == "done" and site.saved[0]["name"] == "Ada Park"


async def test_auto_repair_goes_on_by_itself_and_can_be_taken_back(app, site):  # noqa: F811
    saved(site)
    assert await app.ask("settings") == {"auto_repair": False}
    assert await app.ask("settings", change={"auto_repair": True}) == {"auto_repair": True} == await app.ask("settings")
    renamed(site, "<button>Save customer</button>")
    run = await app.ask("run", flow=FLOW, given=ADA)
    assert run["status"] == "done" and run["repaired"] == [{"was": "Save", "now": "Save customer", "front": False}] and len(site.saved) == 1
    assert "repaired" in (await app.ask("history"))[0] and "Save customer" in W.load(FLOW).steps[-1]
    assert "repaired" not in await app.ask("run", flow=FLOW, given=ADA) and len(site.saved) == 2
    back = await app.ask("repair.undo", flow=FLOW)
    assert back["cards"][2]["items"][0]["label"] == "Save" and back["repair"]["guess"] == ""
    assert (await app.ask("run", flow=FLOW, given=ADA))["status"] == "failed" and len(site.saved) == 2  # what was taken back is not done again


@pytest.mark.parametrize("button", ["<button>Delete customer</button>", "<button>Save and pay</button>", "<button>Save draft</button><button>Save customer</button>"])
async def test_auto_repair_asks_when_there_is_a_doubt(app, site, button):  # noqa: F811
    saved(site)
    await app.ask("settings", change={"auto_repair": True})
    renamed(site, button)
    assert (await app.ask("run", flow=FLOW, given=ADA))["status"] == "failed" and site.saved == []
    assert (await app.ask("flow", flow=FLOW))["repair"]["names"]


async def test_auto_repair_needs_the_word_of_the_site_to_send(app, site):  # noqa: F811
    field = {"op": "type", "role": "textbox", "css": ""}
    job, _ = S.job_from([{"op": "open", "url": f"{site.url}/add"}, {**field, "name": "Name:", "value": "Ada Park"}, {"op": "click", "role": "button", "name": "Save"}], "Add", "")
    W.save(job)
    await app.ask("settings", change={"auto_repair": True})
    renamed(site, "<button>Save customer</button>")
    assert (await app.ask("run", flow="add", given={"name": "Ada"}))["status"] == "failed" and site.saved == []


async def test_a_window_in_front_is_closed_first_from_then_on(app, site):  # noqa: F811
    saved(site)
    site.form = FORM + "<div id=w style='position:fixed;inset:0;background:#fff'>News <a href='#' onclick='w.remove();return false'>More</a><button onclick='w.remove()'>Not now</button></div>"
    assert (await app.ask("run", flow=FLOW, given=ADA))["status"] == "failed"
    look = await app.ask("repair.look", flow=FLOW)
    assert look["front"] and look["controls"][look["pick"]]["name"] == "Not now" and "Save" not in [c["name"] for c in look["controls"]]
    await app.ask("repair.put", flow=FLOW, look=look["id"], pick=look["pick"])
    assert (await app.ask("run", flow=FLOW, given=ADA))["status"] == "done" and len(site.saved) == 1


async def test_a_renamed_field_is_found_and_keeps_its_input(app, site):  # noqa: F811
    saved(site)
    site.form = FORM.replace("Email:", "Email address:")
    assert (await app.ask("run", flow=FLOW, given=ADA))["status"] == "failed"
    look = await app.ask("repair.look", flow=FLOW)
    assert look["kind"] == "type" and look["controls"][look["pick"]]["name"].startswith("Email address")
    await app.ask("repair.put", flow=FLOW, look=look["id"], pick=look["pick"])
    assert "<<email>>" in W.load(FLOW).steps[2]
    assert (await app.ask("run", flow=FLOW, given=ADA))["status"] == "done" and site.saved[0]["email"] == "ada@example.com"


async def test_a_table_goes_on_after_a_repair(app, site, tmp_path):  # noqa: F811
    saved(site)
    file = tmp_path / "leads.csv"
    file.write_text("Name,Email\nBo Lee,bo@example.com\nCy Roe,cy@example.com\n")
    more = {"flow": FLOW, "path": str(file), "columns": {"name": "Name", "email": "Email"}}
    renamed(site, "<button>Save customer</button>")
    assert (await app.ask("table.run", **more))["rows"] == {"failed": 2} and site.saved == []
    look = await app.ask("repair.look", flow=FLOW)
    assert look["given"] is None
    await app.ask("repair.put", flow=FLOW, look=look["id"], pick=look["pick"])
    assert (await app.ask("table.run", **more))["rows"] == {"done": 2} and [c["name"] for c in site.saved] == ["Bo Lee", "Cy Roe"]


async def test_auto_repair_once_for_a_whole_table(app, site, tmp_path):  # noqa: F811
    saved(site)
    file = tmp_path / "leads.csv"
    file.write_text("Name,Email\nBo Lee,bo@example.com\nCy Roe,cy@example.com\n")
    await app.ask("settings", change={"auto_repair": True})
    renamed(site, "<button>Save customer</button>")
    run = await app.ask("table.run", flow=FLOW, path=str(file), columns={"name": "Name", "email": "Email"})
    assert run["rows"] == {"done": 2} and len(run["repaired"]) == 1 and len(site.saved) == 2


async def test_only_the_picture_that_was_seen_is_repaired(app, site):  # noqa: F811
    saved(site)
    renamed(site, "<button>Save customer</button>")
    await app.ask("run", flow=FLOW, given=ADA)
    with pytest.raises(AssertionError, match="looked at again"):
        await app.ask("repair.put", flow=FLOW, look="old", pick=0)
    await app.ask("change", flow=FLOW, changes=[{"do": "remove", "step": 3}])
    assert (await app.ask("flow", flow=FLOW))["repair"] is None


def test_a_password_only_goes_into_a_password_field():
    line = 'await page.getByRole("textbox", { name: "Password" }).fill("<<login.password>>");'
    field = {"field": True, "select": False, "type": "text", "secret": False}
    assert not repair._fits(field, "fill", line) and repair._fits({**field, "secret": True}, "fill", line)
    assert not repair._fits({**field, "secret": True}, "fill", line.replace("login.password", "name"))


def test_the_only_control_on_a_page_is_proposed_but_never_taken_without_a_yes():
    job = W.WebJob(name="x", description="x", site="crm.test", steps=['await page.goto("https://crm.test/");', 'await page.getByRole("link", { name: "Add a client" }).click();'])
    control = {"role": "link", "name": "New customer", "submit": False}
    was = {"role": "link", "label": "Add a client"}
    assert repair._guess(job, 1, was, [control], False) == (0, False)
    assert repair._guess(job, 1, was, [control, {**control, "name": "Help"}], False) == (-1, False)
    assert repair._guess(job, 1, was, [{**control, "name": "Delete everything"}], False) == (-1, False)
    assert repair._alike({**was, "label": "Add customer"}, {**control, "name": "New customer"}) >= repair.SURE > repair._alike({**was, "label": "Add customer"}, {**control, "name": "New invoice"})
    assert repair._alike({**was, "label": "Add"}, {**control, "name": "New"}) < repair.ALIKE, "one word alone says too little"
