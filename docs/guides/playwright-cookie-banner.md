---
title: "Playwright cookie banner: four ways to handle it, tested"
description: "How to get past a cookie consent banner in Playwright: click it, a locator handler, setting the consent cookie first, or hiding it. All four run on the same page, with times and what the site stored."
image: guides/img/cookie1.png
date: 2026-12-25
---

# How to handle a cookie banner in Playwright: four ways, tested

**Short answer.** For your own site, set the consent cookie before the page loads: no banner, nothing to click, the fastest of the four. For other sites, use `page.add_locator_handler()`, which clicks "Reject all" whenever the banner gets in
the way. Do not hide the banner with CSS, since the site then never gets an answer.

<figure class="ns-fig" markdown>
![A small shop with a dark layer over the page and a bar: We use cookies, Accept all, Reject all](img/cookie1.png)
<figcaption>The test page. The banner comes 0.3 seconds after the page, as many do, and covers the button "Add to cart".</figcaption>
</figure>

## The four ways on one page

| Way | Time until "in the cart" | What the shop stored | Use it when |
| --- | ---: | --- | --- |
| Click it when it comes | 0.91 s | `consent=no` | the banner is what you test |
| Locator handler | 0.61 s | `consent=no` | you do not know if or when it comes |
| Consent cookie first | 0.57 s | `consent=no` | it is your site, or you know the cookie |
| Hide it with CSS | 0.58 s | nothing | never, or only for a screenshot |

Every run includes a pause of 0.5 seconds so that the banner is really there. One run each on one computer: the times show the order, not a benchmark. The [whole script](code/cookie_banner.py) is about 60 lines.

## Click it when it comes

```python
page.goto("https://shop.example/")
page.get_by_role("button", name="Reject all").click()
```

It waits for the button by itself. The weak spot: the second visit has no banner, and this line then waits for 30 seconds and fails. Do not repair that with `if button.is_visible()`: the check runs at once, before a banner that comes 0.3 seconds later.

## A locator handler

```python
page.add_locator_handler(
    page.get_by_role("dialog", name="Cookies"),
    lambda: page.get_by_role("button", name="Reject all").click(),
)
page.goto("https://shop.example/")
page.get_by_role("button", name="Add to cart").click()
```

You say it once, before the first page. Playwright looks for the dialog each time it is about to act, runs your function when it is there, and then goes on. With no banner it costs nothing. It runs only when you do something: if your next line is a
screenshot, the banner is in the picture. ([Playwright's own page about it](https://playwright.dev/python/docs/api/class-page#page-add-locator-handler).)

## The consent cookie first

```python
context.add_cookies([{"name": "consent", "value": "no", "url": "https://shop.example/"}])
```

To find the name, reject the banner by hand once and look at the cookies in the developer tools, or let Playwright tell you:

```python
page.get_by_role("button", name="Reject all").click()
print(context.cookies(), page.evaluate("JSON.stringify(localStorage)"))
```

Some banners keep the answer in `localStorage`. Then save the whole state once and load it in each test, as for [a login](save-login-session-playwright.md): `context.storage_state(path="consent.json")`.

## Hide it with CSS

It works, and the last column of the table is the reason against it: the shop got no answer. A site that loads things only after an answer behaves in another way than for your visitors, and your test is about a page that nobody sees.

## Questions

### Accept or reject in tests?

Test with what most of your visitors choose, and have one test for the other answer. A shop that breaks after "Reject all" is a common bug, and nobody in the company sees it, because everyone accepted years ago.

### The banner is in an iframe

Give the handler a locator inside of it: `page.frame_locator("iframe[title*='consent' i]").get_by_role("button", name="Reject all")`.

### Can I do it once for all tests?

Yes. Put the cookie or the handler into the fixture that makes the page.

## Agents and recorded jobs

An AI agent sees a banner and clicks it. A recorded script does not, if there was no banner on the day it was recorded. In [nightskill](../developers.md), the open source tool we make, a job that is blocked by a window asks a small model once which button closes it. That one look
cost $0.0004 and the first run took 15 to 20 seconds. After that the step is part of the job, and the next run took 1 to 2 seconds with no model. [How that works, and where it stops](../jobs.md).

## Read next

- [Playwright: element intercepts pointer events](playwright-intercepts-pointer-events.md): when it is not a banner that is in the way.
- [Record a browser task and replay it with other inputs](record-browser-task-with-inputs.md): a recording that takes inputs and waits for the right thing.
- [Find broken links and console errors in CI](find-broken-links-console-errors-ci.md): check a whole site in CI.
