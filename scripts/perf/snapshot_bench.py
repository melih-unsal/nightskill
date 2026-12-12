"""Time the web driver's in-page snapshot script (SNAPSHOT_JS) on real pages.

For each URL: the DOM size, how long SNAPSHOT_JS takes in the page, how many elements and
texts it returns and how big its JSON is (what goes over HTTP from the sandbox every step).

    python scripts/perf/snapshot_bench.py http://drawio:8080/?offline=1 http://gitea:3000/explore/repos
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time

from nightskill.drivers.browser import SNAPSHOT_JS


async def bench(urls: list[str], repeat: int) -> list[dict]:
    from playwright.async_api import async_playwright

    out = []
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page(viewport={"width": 1280, "height": 720})
        for url in urls:
            await page.goto(url, wait_until="load")
            await page.wait_for_timeout(1500)
            nodes = await page.evaluate("document.querySelectorAll('*').length")
            times, data = [], None
            for _ in range(repeat):
                t = time.perf_counter()
                data = await page.evaluate(SNAPSHOT_JS)
                times.append((time.perf_counter() - t) * 1000)
            out.append({"url": url, "dom_nodes": nodes, "elements": len(data["elements"]), "texts": len(data["texts"]),
                        "json_kb": round(len(json.dumps(data)) / 1024, 1), "median_ms": round(statistics.median(times), 1),
                        "max_ms": round(max(times), 1)})
        await browser.close()
    return out


def cli() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("urls", nargs="+")
    ap.add_argument("--repeat", type=int, default=7)
    args = ap.parse_args()
    for row in asyncio.run(bench(args.urls, args.repeat)):
        print(json.dumps(row))


if __name__ == "__main__":
    cli()
