---
title: "Playwright: \"element intercepts pointer events\", four causes and fixes"
description: "What Playwright's 'intercepts pointer events' error means and how to fix it: a dialog, a loading mask, a sticky bar, or a label over a hidden checkbox. With a page to try for each."
image: guides/img/overlays.png
date: 2026-12-25
---

# Playwright "intercepts pointer events": four causes and how to fix each

**Short answer.** Another element lies over the one you want to click, and Playwright names it in the error: `<div id="news" role="dialog">...</div> intercepts pointer events`. Look at that element, not at
your button. Close it if it is a dialog, wait if it is a loading mask, use a taller window if it is a sticky bar, and click it instead if it is the drawn part of a checkbox. `force=True` hides the problem in all four cases.

```text
playwright._impl._errors.TimeoutError: Locator.click: Timeout 3000ms exceeded.
Call log:
  - waiting for locator("#pay")
    - locator resolved to <button id="pay">Pay now</button>
  - attempting click action
    2 x waiting for element to be visible, enabled and stable
      - element is visible, enabled and stable
      - scrolling into view if needed
      - done scrolling
      - <div id="news" role="dialog">...</div> intercepts pointer events
    - retrying click action
```

Before each click Playwright checks that the point it is about to click really belongs to your element ([the list of checks](https://playwright.dev/python/docs/actionability)). A person could not press that button either.

<figure class="ns-fig" markdown>
![Four small pages: a dark layer over a button, a white loading mask, a bar at the bottom, a drawn checkbox](img/overlays.png)
<figcaption>The four test pages: a dialog, a loading mask, a sticky bar, a drawn checkbox.</figcaption>
</figure>

## What Playwright does with each

| What is in front | What happened with a timeout of 3 s | Fix |
| --- | --- | --- |
| A dialog | blocked by `<div id="news" role="dialog">` | close it |
| A loading mask that goes after 1.5 s | clicked after 1.9 s | nothing, Playwright waits |
| A sticky bar at the bottom | blocked by `<div id="bar">Get our app</div>` | a taller window |
| A drawn box over a hidden checkbox | blocked by `<span id="box">` | click the label |

The pages and the script are in [overlay_causes.py](code/overlay_causes.py), if you want to see the errors yourself.

## 1. A dialog is open

Newsletters, "What's new" windows, cookie banners. Close it as a person would:

```python
page.get_by_role("dialog").get_by_role("button", name="Close").click()
```

When it comes at a random moment, register a handler once. Playwright runs it whenever the dialog is in the way:

```python
page.add_locator_handler(
    page.get_by_role("dialog", name="Newsletter"),
    lambda: page.get_by_role("button", name="Close").click(),
)
```

Cookie banners have [a page of their own](playwright-cookie-banner.md).

## 2. A loading mask

You need nothing for a mask that goes away in time. If your page is slow, give that one click more time instead of a `sleep`:

```python
page.get_by_role("button", name="Pay now").click(timeout=30_000)
```

If it never goes away, the page has a bug or a request failed. Look at the console before you look at your test.

## 3. A sticky header or footer

Playwright scrolls the element into view and tries another position by itself when a bar is over it. That fails only when there is no room left to scroll: your button is the last thing on the page and the bar lies
exactly there. We tried `scrollIntoView({block: 'center'})`, the fix that is passed around most: in that case it does not help, since the page cannot scroll any further. These two did:

```python
page = browser.new_page(viewport={"width": 1280, "height": 2000})     # room for both
page.add_style_tag(content="#bar { display: none !important }")       # or no bar in this test
```

It is also worth a bug report. A person with a small screen cannot press that button either.

## 4. A drawn checkbox or upload button

Many design systems hide the real `<input>` and draw a nice box over it. Use the label, since a person clicks that:

```python
page.get_by_text("I accept the terms").click()
```

`check()` on the hidden input fails for the same reason as `click()`.

## Why not force=True?

`click(force=True)` skips the check and clicks at that point of the page all the same. The click lands on whatever is in front. In the first case that is the dialog: no error, no payment, and a test that is
green for the wrong reason.

```python
page.locator("#pay").click(force=True)   # no error
page.title()                             # still not "paid"
```

`dispatch_event("click")` does reach the button, and proves that your button works for somebody who can click through a wall.

## Questions

### Why does it fail in CI and not on my computer?

Mostly the window is smaller there, so a sticky bar covers more, or the machine is a new visitor and gets the cookie banner that you closed months ago.

### The element in front is an iframe. What now?

It is often a chat widget or a payment window. If it is a third party's, block its script in tests: `page.route("**/widget.js", lambda r: r.abort())`.

### How do I see what is in front?

`page.evaluate("document.elementFromPoint(400, 300).outerHTML")` gives the element at a point. The trace viewer shows it as well.

## When an agent clicks instead of a test

An AI agent with a browser meets the same dialogs, and each one costs it a look at the page and some tokens. Saved scripts just stop. We build [nightskill](../developers.md), where a saved job that finds a window in front of its
button asks a small model once what closes it, keeps the answer, and needs no model the next time. With a cookie window or a renamed field in the way, 14 of 14 test runs ended with the right record. It never lets the model press Save
or Pay, so with a renamed Save button it stops. [More about that](../jobs.md).

## Read next

- [Selectors that survive a redesign](selectors-that-survive-a-redesign.md): find the right element first.
- [Record a browser task and replay it with other inputs](record-browser-task-with-inputs.md): turn clicks into a function.
- [Find broken links and console errors in CI](find-broken-links-console-errors-ci.md): collect the script errors of every page.
