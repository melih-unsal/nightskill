"""What lies over the control of a step: an announcement is closed, a loading screen waited for, a question left alone."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, AsyncIterator

import pytest

from nightskill.drivers.base import Action
from nightskill.drivers.in_the_way import way_out

PAGE = (Path(__file__).parent / "fixtures" / "messenger.html").as_uri()
BOX = {"role": "textbox", "name": "Komşular sohbetine bir mesaj yazın", "css": '[data-testid="compose-box-input"]'}
POPUP = """([text, buttons, sheet]) => {
  const d = document.createElement('div'); d.id = 'pp'; window.pressed = [];
  const card = '<div style="margin:80px auto;width:420px;background:#fff;padding:20px"><h1></h1></div>';
  d.style = 'position:fixed;inset:0;background:#0008;z-index:99'; d.innerHTML = card;
  if (sheet) d.setAttribute('role', 'dialog');
  d.querySelector('h1').textContent = text;
  for (const b of buttons) { const e = document.createElement(b === '<input>' ? 'input' : 'button');
    if (b === 'icon') e.innerHTML = '<span data-icon="x">.</span>', e.setAttribute('aria-label', 'Kapat'); else e.textContent = b;
    e.onclick = () => { if (b !== '<input>') { window.pressed.push(b); d.remove(); } }; d.firstChild.append(e); }
  document.body.append(d); }"""


@pytest.fixture
async def chat() -> AsyncIterator[Any]:
    pytest.importorskip("playwright.async_api")
    from nightskill.drivers.browser import BrowserDriver

    drv = BrowserDriver(headless=True, profile_dir="", cdp_url="")
    try:
        await drv.launch({"name": "t", "kind": "web", "url": PAGE})
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"no browser: {exc}")
    await asyncio.sleep(0.3)
    await drv.snapshot()
    assert (await drv.act(Action(kind="click", selector={"role": "button", "name": "Komşular"}))).ok
    try:
        yield drv
    finally:
        await drv.close()


async def write(drv: Any) -> tuple[Any, str]:
    done = await drv.act(Action(kind="type", selector=BOX, text="❤️"))
    return done, (await drv.page.evaluate("() => document.querySelector('.box').innerText")).strip()


@pytest.mark.parametrize("text, buttons, dialog, pressed", [
    ("WhatsApp Web'de yenilikler", ["Devam"], True, "Devam"),
    ("What's new", ["Learn more", "Continue"], False, "Continue"),
    ("Turn on notifications", ["Turn on", "Not now"], True, "Not now"),
    ("Yeni özellik", ["Dene", "icon"], True, "icon"),
])
async def test_an_announcement_is_closed_and_the_step_goes_on(chat: Any, text: str, buttons: list[str], dialog: bool,
                                                              pressed: str) -> None:
    await chat.page.evaluate(POPUP, [text, buttons, dialog])
    done, box = await write(chat)
    assert done.ok, done.error
    assert box == "❤️" and await chat.page.evaluate("() => window.pressed") == [pressed]
    assert "closed a popup" in done.note and text in done.note


@pytest.mark.parametrize("text, buttons, why", [
    ("Discard the draft?", ["Cancel", "Discard"], "asks a question"),
    ("Message could not be sent", ["OK"], "reports a problem"),
    ("We updated our terms", ["Continue"], "wants an agreement"),
    ("Sign in", ["<input>", "Close"], "a field to fill in"),
    ("Pro is here", ["Upgrade"], "none of its buttons"),
])
async def test_a_popup_that_wants_something_is_left_alone_and_named(chat: Any, text: str, buttons: list[str], why: str) -> None:
    await chat.page.evaluate(POPUP, [text, buttons, True])
    done, box = await write(chat)
    assert not done.ok and box == "" and await chat.page.evaluate("() => window.pressed") == []
    assert why in done.error and text in done.error and "Timeout" not in done.error


async def test_a_loading_screen_is_waited_for(chat: Any) -> None:
    await chat.page.evaluate("""() => { const d = document.createElement('div'); d.textContent = 'Mesajlar yükleniyor';
      d.style = 'position:fixed;inset:0;background:#fff;z-index:99'; document.body.append(d); setTimeout(() => d.remove(), 5500); }""")
    done, box = await write(chat)
    assert done.ok and box == "❤️", done.error


async def test_the_hint_a_field_draws_over_itself_is_no_obstacle(chat: Any) -> None:
    await chat.page.evaluate("""() => { const b = document.querySelector('.box'), w = document.createElement('div'), p = document.createElement('div');
      w.style = 'position:relative;flex:1'; b.replaceWith(w); w.append(b, p); p.textContent = 'Bir mesaj yazın';
      p.style = 'position:absolute;inset:0;padding:4px'; b.addEventListener('input', () => p.style.display = 'none'); }""")
    done, box = await write(chat)
    assert done.ok and box == "❤️", done.error


async def test_a_control_that_a_popup_hides_is_found_after_it_is_closed(chat: Any) -> None:
    await chat.page.evaluate(POPUP, ["Yenilikler", ["Tamam"], True])
    done = await chat.act(Action(kind="click", selector={"role": "button", "name": "Muhasebe - Ece"}))
    assert done.ok, done.error
    assert await chat.page.evaluate("() => document.querySelector('[data-testid=conversation-info]').innerText") == "Muhasebe - Ece"


async def test_the_page_op_closes_only_an_announcement(chat: Any) -> None:
    assert await chat.page_op("close_announcement") == {"ok": False}
    await chat.page.evaluate(POPUP, ["Delete the chat?", ["Cancel", "Delete"], True])
    assert await chat.page_op("close_announcement") == {"ok": False}
    await chat.page.evaluate("() => document.getElementById('pp').remove()")
    await chat.page.evaluate(POPUP, ["Yenilikler", ["Devam"], True])
    assert await chat.page_op("close_announcement") == {"ok": True}


def test_a_close_beside_a_question_is_no_way_out() -> None:
    assert way_out({"text": "Leave the group", "buttons": ["Close", "Cancel", "Leave group"]})[0] is None
    assert way_out({"text": "New stickers", "buttons": ["Try them", "Close"]}) == (1, "")


def test_a_popup_in_the_way_is_no_reason_to_relearn_the_tool() -> None:
    from nightskill.runtime import ns_runtime as rt

    app, tool = {"name": "chat"}, {"name": "chat_send"}
    assert rt.self_repair(app, tool, 'type failed: a popup is in the way: "Delete?" (its buttons: \'Cancel\')') == ""
    assert "repair chat" in rt.self_repair(app, tool, "type failed: element not found")
