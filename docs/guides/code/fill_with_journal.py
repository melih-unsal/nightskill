"""Fills in one web form for every row of a CSV file, and never the same row twice."""
import csv
import hashlib
import json
import sys
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

URL, TABLE = sys.argv[1], Path(sys.argv[2])
JOURNAL = TABLE.with_suffix(".journal.jsonl")


def key(row: dict) -> str:
    return hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()[:16]


def note(row: dict, status: str) -> None:
    with JOURNAL.open("a") as f:
        f.write(json.dumps({"key": key(row), "status": status, "email": row["email"]}) + "\n")


last = {}
if JOURNAL.exists():
    for line in JOURNAL.read_text().splitlines():
        entry = json.loads(line)
        last[entry["key"]] = entry["status"]

with sync_playwright() as p, TABLE.open(newline="", encoding="utf-8-sig") as file:
    page = p.chromium.launch().new_page()
    for row in csv.DictReader(file):
        if last.get(key(row)) == "done":
            continue
        if last.get(key(row)) == "sending":
            print("LOOK AT THIS ONE FIRST:", row["email"], "may be in the app already")
            continue
        try:
            page.goto(URL)
            for field in ("name", "email", "company", "city"):
                page.get_by_label(f"{field.capitalize()}:").fill(row[field])
            note(row, "sending")  # written before the click: after a crash we know it was close
            page.get_by_role("button", name="Save", exact=True).click()
            page.get_by_text("was added successfully").wait_for(timeout=10_000)
            note(row, "done")
            print("done   ", row["email"])
        except Error as error:
            print("problem", row["email"], str(error).splitlines()[0])
