"""Four pages where a click is blocked, what Playwright says about each, and what fixes it."""
import re
import time

from playwright.sync_api import Error, sync_playwright

STYLE = "<style>body{font:16px sans-serif;padding:40px} button{padding:10px 18px}</style>"
PAY = "<button id=pay onclick=\"document.title='paid'\">Pay now</button>"
PAGES = {
    "a dialog in front": PAY + """<div id=news role=dialog style="position:fixed;inset:0;background:#0008">
        <button aria-label=Close onclick="document.getElementById('news').remove()">x</button></div>""",
    "a loading mask that goes away": PAY + """<div id=mask style="position:fixed;inset:0;background:#fffb">Loading</div>
        <script>setTimeout(() => document.getElementById('mask').remove(), 1500)</script>""",
    "a sticky bar over the button": """<div style="height:1500px"></div>""" + PAY
        + """<div id=bar style="position:fixed;bottom:0;left:0;right:0;height:120px;background:#eee">Get our app</div>""",
    "a label over a hidden checkbox": """<input type=checkbox id=terms style="position:absolute;width:20px;height:20px">
        <span id=box style="position:absolute;width:20px;height:20px;background:#ddd"
              onclick="document.getElementById('terms').checked = true; document.title = 'paid'"></span>""",
}


def click(page, selector: str) -> str:
    began = time.monotonic()
    try:
        page.locator(selector).click(timeout=3000)
        return f"clicked after {time.monotonic() - began:.1f} s"
    except Error as error:
        front = re.findall(r"- (<.*) intercepts pointer events", str(error))
        return f"blocked by {front[-1][:70]}" if front else str(error).splitlines()[0]


with sync_playwright() as p:
    page = p.chromium.launch().new_page()
    for name, html in PAGES.items():
        page.set_content(STYLE + html)
        print(f"{name}: {click(page, '#terms' if 'checkbox' in name else '#pay')}")
