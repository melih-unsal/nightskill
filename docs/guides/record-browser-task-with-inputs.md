---
title: "Record a browser task and replay it with other inputs"
description: "Playwright codegen records your clicks with fixed values. How to turn such a recording into a function with inputs, wait for the right thing and read a result. With a map example: 3 routes in 3 to 8 seconds each."
image: guides/img/teach-calls.jpg
date: 2026-12-25
---

# How to record a browser task and replay it with other inputs

**Short answer.** `playwright codegen URL` writes a script while you click. The values that you typed are fixed in it, so change three things by hand: make the values arguments, wait for the result in place of the last click, and return what you came for. Browser extensions that record macros are quicker to start and give you less control.

<figure class="ns-fig" markdown>
![A recorded task as a function: get_driving_directions called for three pairs of cities](img/teach-calls.jpg)
<figcaption>One recording, Berlin to Munich. Then Istanbul to Ankara, Paris to Lyon, Madrid to Lisbon. Map data from OpenStreetMap contributors.</figcaption>
</figure>

## Record

```bash
python -m playwright codegen https://www.openstreetmap.org/directions
```

A browser and a window with code open. Do the task once. [Playwright's page about codegen](https://playwright.dev/python/docs/codegen).

You get something like this:

```python
page.goto("https://www.openstreetmap.org/directions")
page.get_by_role("textbox", name="From").click()
page.get_by_role("textbox", name="From").fill("Berlin")
page.get_by_role("textbox", name="To").click()
page.get_by_role("textbox", name="To").fill("Munich")
page.get_by_role("textbox", name="To").press("Enter")
```

## Make a function of it

```python
def driving_directions(page, start: str, end: str) -> str:
    page.goto("https://www.openstreetmap.org/directions")
    page.get_by_role("textbox", name="From").fill(start)
    page.get_by_role("textbox", name="To").fill(end)
    page.get_by_role("textbox", name="To").press("Enter")
    result = page.get_by_text("Distance:")
    result.wait_for()
    return result.inner_text()
```

```text
>>> driving_directions(page, "Berlin", "Munich")
'Distance: 585km. Time: 5:53.'
```

What changed:

1. **Values become arguments.** Look for them in names as well: a recording that clicked "Delete Ada Park" has to become `name=f"Delete {person}"`.
2. **Clicks into a field go.** `fill` does that itself.
3. **Wait for the result.** The recording ends with your last key press. The page needs a moment after that, and the recording does not know it.
4. **Return something.** You looked at the screen. The script has to read it.

The words on your page may be others than in this example. Take them from your own recording.

## What recordings never contain

- **What you looked at.** Why you chose the second entry in the list is not in it.
- **What can go wrong.** A town that does not exist, an empty list, an error message.
- **The second run.** The cookie banner that you closed is gone, or it was not there and comes tomorrow: [four ways to handle it](playwright-cookie-banner.md).

So run each recording once with other values and once with wrong ones, before you use it.

## Codegen, extension, agent

| | Playwright codegen | Macro extension | An agent does it once |
| --- | --- | --- | --- |
| You need | Python or Node | a browser | a model |
| You get | code | a macro in that extension | depends on the tool |
| Inputs | you add them | often from a CSV | found by comparing |
| Reads results | you add it | some can | yes |
| Runs on a server | yes | mostly not | yes |

## Questions

### Can codegen stay signed in?

Yes: `playwright codegen --save-storage=session.json URL` the first time, `--load-storage=session.json` after that. [More about sessions](save-login-session-playwright.md).

### The recorded selectors are ugly

If the page has no labels, codegen falls back to CSS classes and positions. [What survives a redesign and what does not](selectors-that-survive-a-redesign.md).

### Can I record a desktop app?

Not with Playwright. On Windows there is Power Automate Desktop, and for all systems [the accessibility tree](automate-desktop-app-without-api.md).

### May I do this with OpenStreetMap?

For a few routes in a browser, sure. For many, use a routing service that is made for it, such as your own OSRM server. Volunteers pay for theirs.

## An agent instead of your hand

<video class="ns-video" src="../../videos/teach.mp4" poster="../../videos/posters/teach.jpg" controls muted loop playsinline preload="none"
       aria-label="An agent gets driving directions on OpenStreetMap once, nightskill makes a tool of it, and the tool is called for three other pairs of cities"></video>

The picture at the top is from [nightskill](../developers.md), our own open source tool. You describe the task in words, an agent does it once, and the result is a function that was tested with other values:

```bash
nightskill teach https://www.openstreetmap.org/directions \
    "Get the driving directions from Berlin to Munich: the distance and the time"
```

<figure class="ns-fig" markdown>
![The finished function with its description, two arguments and four steps](img/teach-tool.jpg)
</figure>

That lesson cost $0.002. Calling the function costs nothing, and took 3 to 8 seconds in the video. `nightskill record URL` is the way without a model: you click, and the typed values become arguments. [Both ways](../record.md).

## Read next

- [Turn a Claude Code browser session into a script](claude-code-browser-session-to-script.md): let an agent find the steps.
- [Fill a web form from a CSV file](fill-web-form-from-csv.md): run it for every row of a table.
- [Playwright: element intercepts pointer events](playwright-intercepts-pointer-events.md): when a replayed click is blocked.
- [Bulk data entry without duplicates](bulk-data-entry-without-duplicates.md): go on after a crash without entering a row twice.
