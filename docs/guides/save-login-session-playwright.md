---
title: Save a login session in Playwright and notice when it is over
description: "Keep a signed-in session with Playwright's storage_state, load it in the next run and sign in again only when it expired. A tested script of 40 lines, and what the file gives away."
image: guides/img/session-flow.png
date: 2026-12-25
---

# How to save a login session in Playwright

**Short answer.** After signing in, call `context.storage_state(path="session.json")`. In the next run open the browser with `browser.new_context(storage_state="session.json")`. Then check for the password field: if it is there, the session is over, so sign in and save again. Treat the
file like a password, because whoever has it is signed in as you.

<figure class="ns-fig" markdown>
![Steps: open the page with session.json, is there a password field, sign in and save, do the work](img/session-flow.png)
</figure>

## The script

```python title="save_login.py"
--8<-- "docs/guides/code/save_login.py"
```

Run it three times, with the session ended on the server before the third:

```text
$ python save_login.py http://127.0.0.1:8491
signing in
Account of ada
$ python save_login.py http://127.0.0.1:8491
Account of ada
$ python save_login.py http://127.0.0.1:8491      # the server forgot the session
signing in
Account of ada
```

<figure class="ns-fig" markdown>
![A plain sign in form with the fields User and Password](img/login.png)
<figcaption>What the script looks for: a password field means nobody is signed in.</figcaption>
</figure>

## Why look for the password field?

You could look at the cookie's end date instead. It is often wrong: the server may end a session earlier, after a password change, a restart or ten idle minutes. The page knows best. A site that shows a login form at your address says clearly enough that you are not signed in.

If your site keeps its address and shows a small "Sign in" button instead, look for that.

## What is in the file

`session.json` holds all cookies, and the `localStorage` of each site. It does not hold `sessionStorage`. For a site that keeps its token there, you need [this small extra step](https://playwright.dev/python/docs/auth#session-storage) from Playwright's own guide. Data in IndexedDB is left out as well unless you
ask for it with `indexed_db=True`.

## Keep it safe

- The script gives the file mode `600`, so that other users of the computer cannot read it.
- Put `session.json` into `.gitignore` before you run it, not after.
- The password comes from the environment and is never in the code. A password manager can put it there: `SITE_PASSWORD="$(pass show site)" python save_login.py ...`
- Do not send the file to a colleague to "share the login". Make them an account.
- When you are done, sign out on the site. That ends the session, and the file is worthless.

## Two factor codes

Sign in by hand once in a real window, and save the state after that:

```python
context = p.chromium.launch(headless=False).new_context()
page = context.new_page()
page.goto("https://site.example/login")
input("Sign in in the window, then press Enter here ")
context.storage_state(path="session.json")
```

The code is asked for again when the site wants it. That is the point of a second factor, so do not build a way around it.

## Questions

### storage_state or a persistent profile?

`launch_persistent_context("my-profile")` keeps a whole browser profile in a folder, with sessionStorage, cache and extensions. It is closer to a real browser, and only one process can use it at a time. For tests that run in parallel, `storage_state` is better.

### How long does a session last?

As long as the site says: ten minutes for a bank, months for a forum. The script does not need to know.

### Does this work for AI agents with Playwright MCP?

Yes. Start it with `--isolated --storage-state=session.json`, and the agent is signed in without ever seeing the password.

## In our own tool

[nightskill](../developers.md) keeps logins in a file that only you can read and takes a password out of everything it records: a saved job says `<<login.password>>` where it was typed. If you only need one script for one site, you do not need nightskill for that. [Accounts and logins](../accounts.md).

## Read next

- [Playwright and cookie banners](playwright-cookie-banner.md): keep the consent choice as well.
- [Export a web table to CSV](web-table-to-csv.md): export a list behind the login.
- [Fill a web form from a CSV file](fill-web-form-from-csv.md): fill in a form behind the login.
