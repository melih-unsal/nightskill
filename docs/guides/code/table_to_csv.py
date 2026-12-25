"""Reads a table that is spread over several pages into a CSV file, and checks that no row is missing."""
import csv
import re
import sys

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    page = p.chromium.launch().new_page()
    page.goto(sys.argv[1])
    rows = []
    while True:
        table = page.get_by_role("table")
        table.locator("tbody tr").first.wait_for()
        columns = table.locator("thead th").all_inner_texts()
        rows += [r.locator("th, td").all_inner_texts() for r in table.locator("tbody tr").all()]
        following = page.get_by_role("link", name="Next", exact=True)
        if not following.count():
            break
        following.click()
        page.wait_for_load_state()
    total = int(re.search(r"(\d+) customers", page.locator("body").inner_text()).group(1))

if len(rows) != total:
    sys.exit(f"the site says {total} rows, but {len(rows)} were read")
with open("customers.csv", "w", newline="", encoding="utf-8") as f:
    csv.writer(f).writerows([columns, *rows])
print(f"{len(rows)} of {total} rows in customers.csv")
