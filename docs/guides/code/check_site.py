"""Opens every page of a site in a browser and fails when something is broken. For CI."""
import sys
from urllib.parse import urldefrag, urljoin, urlparse

from playwright.sync_api import sync_playwright

start = sys.argv[1]
limit = int(sys.argv[2]) if len(sys.argv) > 2 else 50
problems: list[str] = []

with sync_playwright() as p:
    page = p.chromium.launch().new_page()
    page.on("pageerror", lambda e: problems.append(f"{page.url}: script error: {e}"))
    page.on("console", lambda m: m.type == "error" and problems.append(f"{page.url}: console: {m.text}"))
    page.on("response", lambda r: r.status >= 400 and problems.append(f"{page.url}: {r.status} for {r.url}"))
    page.on("requestfailed", lambda r: problems.append(f"{page.url}: no answer from {r.url}"))
    queue, seen = [start], {start}
    while queue and len(seen) <= limit:
        page.goto(queue.pop(0), wait_until="load")
        page.wait_for_timeout(300)  # scripts that load data
        for href in page.locator("a[href]").evaluate_all("links => links.map(a => a.getAttribute('href'))"):
            url = urldefrag(urljoin(page.url, href)).url
            if urlparse(url).netloc == urlparse(start).netloc and url not in seen:
                seen.add(url)
                queue.append(url)

print("\n".join(problems) or "nothing found")
print(f"{len(seen)} pages, {len(problems)} problems")
sys.exit(bool(problems))
