"""Four ways to get past a cookie banner, on the same page. Each one ends with the same click."""
import time

from playwright.sync_api import Page, sync_playwright

SHOP = """<style>body{font:16px sans-serif;padding:40px}</style><h1>Shop</h1>
<button onclick="document.title='in the cart'">Add to cart</button>
<script>
if (!document.cookie.includes('consent=')) setTimeout(() => {
  document.body.insertAdjacentHTML('beforeend', `<div id=consent role=dialog aria-label="Cookies"
    style="position:fixed;inset:0;background:#000a"><p style="background:#fff;padding:20px">We use cookies.
    <button onclick="document.cookie='consent=all'; document.getElementById('consent').remove()">Accept all</button>
    <button onclick="document.cookie='consent=no'; document.getElementById('consent').remove()">Reject all</button></p></div>`)
}, 300);
</script>"""


def click_when_it_comes(page: Page) -> None:
    page.goto("http://shop.test/")
    page.get_by_role("button", name="Reject all").click()


def handler(page: Page) -> None:
    page.add_locator_handler(page.get_by_role("dialog", name="Cookies"),
                             lambda: page.get_by_role("button", name="Reject all").click())
    page.goto("http://shop.test/")


def cookie_first(page: Page) -> None:
    page.context.add_cookies([{"name": "consent", "value": "no", "url": "http://shop.test/"}])
    page.goto("http://shop.test/")


def hide_it(page: Page) -> None:
    page.add_init_script("""addEventListener('DOMContentLoaded', () => {
      const s = document.createElement('style'); s.textContent = '#consent { display: none !important }'; document.head.append(s) })""")
    page.goto("http://shop.test/")


with sync_playwright() as p:
    browser = p.chromium.launch()
    for way in (click_when_it_comes, handler, cookie_first, hide_it):
        page = browser.new_context().new_page()
        page.route("http://shop.test/**", lambda route: route.fulfill(content_type="text/html", body=SHOP))
        began = time.monotonic()
        way(page)
        page.wait_for_timeout(500)  # the banner of this shop comes after 0.3 s
        page.get_by_role("button", name="Add to cart").click(timeout=5000)
        said = page.evaluate("document.cookie") or "nothing"
        print(f"{way.__name__:22} {page.title():12} {time.monotonic() - began:.2f} s, the shop stored: {said}")
