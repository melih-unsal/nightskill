---
title: Find broken links and console errors in CI with a real browser
description: "A 35 line Playwright script opens every page of your site and fails the build on broken links, failed requests and script errors. Tested on a shop with planted bugs, with what it misses."
image: guides/img/qa-terminal.jpg
date: 2026-12-25
---

# How to find broken links and console errors in CI

**Short answer.** Let a browser open every page of your own site and collect four events: script errors, `console.error`, responses with status 400 or more, and requests without an answer. The script below does that in 35 lines and ends with exit code 1 when it found something. A link checker without a browser is faster and sees only the first kind of problem.

## The script

```python title="check_site.py"
--8<-- "docs/guides/code/check_site.py"
```

```bash
pip install playwright && python -m playwright install --with-deps chromium
python check_site.py http://localhost:3000 50
```

The second number is the largest number of pages. It stays on your site and does not submit anything.

## The test

We built a small shop with bugs in it:

<figure class="ns-fig" markdown>
![A product page: Oak chair, NaN](img/chairs.png)
<figcaption>One of the pages. The price is "NaN", and the picture has no alt text.</figcaption>
</figure>

```text
http://127.0.0.1:8492/chairs: 404 for http://127.0.0.1:8492/shipping
http://127.0.0.1:8492/about: 500 for http://127.0.0.1:8492/api/team
http://127.0.0.1:8492/about: console: team failed SyntaxError: Unexpected token 'o', "not here" is not valid JSON
5 pages, 5 problems
```

(Two lines are left out here, since the browser reports each failed request in the console as well.)

| Planted bug | A plain link checker | The script | A check that also clicks |
| --- | --- | --- | --- |
| Link to a page that is gone | found | found | found |
| The team list answers with 500 | no | found | found |
| `console.error` after that | no | found | found |
| The price is "NaN" | no | no | found |
| The button "Show details" throws an error | no | no | found |

The first column is what such checkers do by design, we did not run one. The last column is a run of `nightskill qa`, see below.

Read the line about `/shipping` carefully: it names the page the browser was on when the request started, here `/chairs`. The link itself is on the start page. If you need that, remember for each address where you found it.

## In GitHub Actions

```yaml
jobs:
  site:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: npm ci && npm run build
      - run: npx serve -l 3000 dist &
      - run: pip install playwright && python -m playwright install --with-deps chromium
      - run: npx wait-on http://localhost:3000 && python check_site.py http://localhost:3000
```

Three pieces of advice:

- **Check your build, not the public site.** Then the pull request that breaks something is the one that gets red.
- **Leave out other people's sites.** Their pages are down now and then, and your build is red for nothing. Check those once a week in a job of its own.
- **Begin with what is there.** If the first run finds 60 old problems, write them into a file and fail only for new ones. Else the check is turned off after a week.

## Questions

### How do I ignore one message?

Add a condition where the problem is collected: `if "favicon" not in r.url`. Write the reason next to it.

### What about pages behind a login?

Load a saved session: `browser.new_context(storage_state="session.json").new_page()`. [How to make one](save-login-session-playwright.md). Take care that the script then does not follow a link to "Log out".

### Does it check accessibility?

No. For that add `axe-core`, which has a package for Playwright. It finds missing labels and low contrast, about a third of what matters.

### How long does it take?

The five pages of the shop took 2.5 seconds, with the start of the browser. A real site is slower: count with a second or two for each page.

## The version that clicks

<video class="ns-video" src="../../videos/qa.mp4" poster="../../videos/posters/qa.jpg" controls muted loop playsinline preload="none"
       aria-label="nightskill qa on a small shop with planted bugs: a table of high, medium and low findings"></video>

[nightskill](../developers.md), our open source tool, is made for agents that use apps, and has the same explorer for finding bugs. `nightskill qa` also clicks each button that is safe to click and looks for texts such as "NaN" or a stack trace. On this shop it found all five in 4.2 seconds, and four small accessibility faults. It uses no model and costs nothing:

```yaml
- run: pip install "nightskill[lite]" && python -m playwright install chromium
- run: nightskill qa http://localhost:3000 --fail-on high --out qa
```

It writes a JUnit file that GitLab and Jenkins can show, and the steps to repeat each finding. It does not press Save, Send, Pay or Delete, and fills in no forms, so it does not replace your tests. [What it checks](../qa.md).

## Read next

- [Playwright and cookie banners](playwright-cookie-banner.md): keep the banner out of the check.
- [When automation breaks after an app update](tools-break-after-app-update.md): the same nightly check for scripts and tools.
- [Playwright: element intercepts pointer events](playwright-intercepts-pointer-events.md): for tests that also click.
