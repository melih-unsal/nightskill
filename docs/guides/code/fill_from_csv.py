"""Fills in one web form for every row of a CSV file."""
import csv
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1]  # the page with the empty form
TABLE = sys.argv[2]

with sync_playwright() as p, open(TABLE, newline="", encoding="utf-8-sig") as file:
    page = p.chromium.launch().new_page()
    for number, row in enumerate(csv.DictReader(file), 1):
        page.goto(URL)
        page.get_by_label("Name:").fill(row["name"])
        page.get_by_label("Email:").fill(row["email"])
        page.get_by_label("Company:").fill(row["company"])
        page.get_by_label("City:").fill(row["city"])
        page.get_by_label("Status:").select_option("Lead")
        page.get_by_role("button", name="Save", exact=True).click()
        # The site's own words, not "no error was raised"
        page.get_by_text("was added successfully").wait_for(timeout=10_000)
        print(number, row["name"], "saved")
