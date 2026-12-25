"""Sign in once, keep the session in a file, and notice when it is over."""
import os
import sys
from pathlib import Path

from playwright.sync_api import Browser, Page, sync_playwright

SITE = sys.argv[1]
STATE = Path("session.json")


def sign_in(page: Page) -> None:
    page.goto(f"{SITE}/login")
    page.get_by_label("User").fill(os.environ["SITE_USER"])
    page.get_by_label("Password").fill(os.environ["SITE_PASSWORD"])
    page.get_by_role("button", name="Sign in").click()
    page.get_by_text("Signed in as").wait_for()
    page.context.storage_state(path=STATE)
    STATE.chmod(0o600)  # this file is as good as the password


def open_signed_in(browser: Browser) -> Page:
    page = browser.new_context(storage_state=STATE if STATE.exists() else None).new_page()
    page.goto(f"{SITE}/account")
    if page.get_by_label("Password").count():  # sent back to the login form: no session, or an old one
        print("signing in")
        sign_in(page)
        page.goto(f"{SITE}/account")
    return page


with sync_playwright() as p:
    page = open_signed_in(p.chromium.launch())
    print(page.get_by_role("heading").inner_text())
