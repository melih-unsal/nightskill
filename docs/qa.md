---
description: "QA mode: walk a web app, click what is safe to click, and report its bugs and gaps as Markdown, JSON and JUnit XML. No model, no cost."
---

# QA mode

`nightskill learn` turns an app into tools. `nightskill qa` uses the same browser to find what is wrong with it:
for QA engineers, and for a CI job that should fail when a page breaks.

```bash
nightskill qa http://localhost:3000
nightskill qa crm --pages 50 --fail-on medium      # a configured or learned web app
```

<video class="ns-video" src="../videos/qa.mp4" poster="../videos/posters/qa.jpg" controls muted loop playsinline preload="metadata"
       aria-label="nightskill qa on a small shop with planted bugs: a table of high, medium and low findings"></video>
<span class="ns-caption">A sweep of a small shop with planted bugs: 5 pages, 4 high, 5 medium and 5 low findings in 4.3 seconds, with no model.</span>

It needs no model and costs nothing. A headless Chromium visits the app's pages (same site, breadth first, up to
`--pages`), clicks each button that is safe to click once, from a fresh load of the page, and writes down:

| kind | severity | what |
|---|---|---|
| `js-exception` | high | an uncaught exception in the page |
| `error-text` | high | an error shown to the user: a stack trace, `Internal Server Error`, `NaN`, `[object Object]` (one finding per page; text in code and hidden text are left out, so a docs page that quotes an error is not one) |
| `http-error` | medium (high for 5xx) | a request of the app that answered 4xx or 5xx; a broken link is one |
| `request-failed` | medium | a request that got no answer, a page that did not load |
| `console-error` | medium | `console.error` output |
| `gap` | medium | a learned app only: a tool nightskill could not build, or one that fails now |
| `slow-page` | low | a page slower than `--slow-ms` (3000) |
| `a11y` | low | an image without alt text, a button or link without a name, a field without a label, no page title or language, duplicate ids |

Every finding has the steps to reproduce it ("open /, follow the link 'About us', click the button 'Show
details'").

## What it never does

It does not follow links that log out or delete, leave the site, or download files. It does not click buttons that
delete, clear, reset, save, submit, send, pay, buy, publish or end the session: those are listed at the end of the
report as not clicked. It fills no form. Point it at a test instance all the same.

## The reports

In `outputs/qa/NAME/` (or `--out DIR`):

| file | for |
|---|---|
| `qa_report.md` | people: a summary, each finding with its steps, every page with its load time and what was clicked |
| `qa_findings.json` | tools: the same as data |
| `qa_junit.xml` | CI: one test case per page and kind of check, failed when it has findings |

The exit code is 1 when there is a finding at `--fail-on` or worse (`high` by default; `never` always exits 0).

```yaml
# .github/workflows/qa.yml (a step after your app is up)
- run: pip install "nightskill[lite]" && python -m playwright install chromium
- run: nightskill qa http://localhost:3000 --fail-on high --out qa
- uses: actions/upload-artifact@v4
  if: always()
  with: {name: qa, path: qa}
```

QA mode tests web apps. For a desktop app, `nightskill heal APP --check-only` tests its learned tools.

## Guide

[Find broken links and console errors in CI](guides/find-broken-links-console-errors-ci.md) has a 35 line script for the simple cases, and what it misses.
