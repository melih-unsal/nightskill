---
description: "What a nightskill run produces: a report, the app graph, Agent Skills, a FastMCP server and the tests that verified it."
---

# What you get: outputs

```
outputs/calculator/
├── report.md                  # what was learned, coverage, cost, verified and failed tools with reasons
├── app_graph.json             # screens and transitions, dangerous actions marked
├── skills/
│   └── calculator-multiply/
│       └── SKILL.md           # Agent Skills format: name, description, steps, workflows, warnings
└── mcp_server/
    ├── server.py              # FastMCP server with the verified tools only
    ├── ns_runtime.py          # tiny runtime that drives the app through the sandbox daemon
    ├── tool_specs.json
    ├── requirements.txt
    └── tests/test_calculator_tools.py
```

Next to the report, `badge.svg` and `badge.json` are the app's "learned by nightskill: N tools" badge, for its
README ([`nightskill badge APP`](cli.md#the-learned-by-nightskill-badge) prints the snippet).

<p align="center">
  <img class="ns-shot" src="../screenshots/learned.png" alt="Learned page: five verified tools generated for the todo web app, each with its description, parameters and L2 evidence" width="85%">
  <br>
  <sub>What a real run on the todo web app produced: five tools, all verified by their generated tests.</sub>
</p>

Tools are generated only from L2 knowledge above `GEN_MIN_CONFIDENCE` and must cite it as evidence.
Every tool gets a test that runs against a fresh sandbox slot; only tools whose tests pass are put in
`server.py` and get a skill. A tool whose passing test first called other tools to set the app up (set the motor,
run the simulations, then read the apogee) is part of a real sequence: the skills of the tools in that chain get a
short "Common workflows" section with the chain in order, what each step hands on, and the test's own calls as an
example. Only chains of verified tools are listed, and no model writes them. Run the tests yourself:

```bash
nightskill test calculator           # generated pytest suite against http://localhost:7001
nightskill test calculator --e2e     # plus a headless Claude Code check (skipped if `claude` is missing)
```

### What a test checks

The model that writes a tool also writes its test's expected value, so a test could share the tool's mistake. The
generated tests add checks the model does not write and cannot argue with:

- **The result is the expected one**, read from the real app after a fresh start.
- **The tool did something**: a tool that acts must read something other than what was there before it acted.
- **It is repeatable**: a tool that needs no setup is called a second time and must give the same result.
- **It passes twice** (desktop apps): when all tools are done, every test runs again, each on another fresh start of
  the app. A tool that fails the second time does not ship. A site has no fresh copy and its tests would add their
  records again, so the tests of a web app run once.
- **It uses its input**: a lookup (a filter, a search, opening a record) is called again with another input
  that the app really showed next to the tested one while it was explored (the "Paid" filter next to "Shipped",
  another order), or with a search that matches nothing. If both answers are the same, the tool ignores its input
  and fails, whatever the expected value says. A filter that ends on the unfiltered list passes "expect Shipped",
  but not this.
- **It returns only what was asked**: a filter is called once more with the tested option, right after the other
  one. When its answer is a list of records and some record shows the tested option ("Shipped"), no record may
  show the other option ("New") instead. A filter that keeps the previous choice, or reads the list before it
  updates, fails here even when its answers differ.

Tools that change the app (save, add, delete) are not called with a second input.

### The best value in one call

A server that has a tool that sets a number, and one that says what came of it, also gets `<app>_try_values`. It calls the
first tool with each set of inputs, reads the result after each, and leaves the best one set:

```json
{"tool": "openrocket_set_ignition_delay", "read": "openrocket_run_simulations", "column": "apogee",
 "tries": [{"mount": "Sustainer tube", "delay_seconds": "0"}, {"mount": "Sustainer tube", "delay_seconds": "8"},
           {"mount": "Sustainer tube", "delay_seconds": "16"}]}
```

Your agent gets one table back, so eight values are one turn of its model and not sixteen. `keep` is `highest`, `lowest` or
`last`. One call goes on for about 50 seconds and then names the values it did not come to. A tool that deletes, sends or posts
is never called this way. It is in the servers of desktop apps.

### What a tool answers

A tool that acts returns its result and an `explanation`: what it set, with the value before, and what changed on the
app's screen.

```json
{"result": "*A simple model rocket (simple-rocket.ork)",
 "explanation": "Length: 10 -> 5 cm; the document has unsaved changes now"}
```

An agent would otherwise have to look again to learn whether the call did what it meant. The explanation comes from
the app's own controls and tables before and after the call, so it costs no model call and needs no key: one more
look at the app, about half a second. `NIGHTSKILL_EXPLAIN=off` in the server's environment turns it off. Tools that
only read return the result alone.

An app can also write on a drawing, where no control tells it. When a call changed the picture, the explanation of a desktop
app's tool ends with that text: OpenRocket's `Simulation Aborted: Stage began to tumble under thrust.` stands nowhere else.
It is read on your computer with tesseract, without a model.

### Destructive and read-only tools

Every tool in `server.py` carries MCP tool annotations, so a client such as Claude Code can ask before it runs a
tool that removes data. They are set from what the tool does, not from a hand-kept list of names:

- **`destructiveHint: true`** when a step clicks a control an explorer flagged as dangerous and never clicked
  (it is in `app_graph.json`), a control or key that removes or wipes data ("Delete {title}", "Clear all",
  ctrl+w, unless it only closes the window that the tool opened to read), or the tool's own name says it removes something (`crm_remove_contact`, whatever request is behind it).
- **Rows that disappear** in a tool's own test mark it destructive too: the test of every tool that changes the app
  compares the rows on the screen before and after the call, and a tool that took rows away is marked, even when
  its buttons have harmless names.
- **`readOnlyHint: true`** for lookups that change nothing (search, filter, open, read). The tool's name has to say so, and
  each step has to fit: one that saves, confirms, ticks a box or types into a form makes it a tool that changes the app,
  whatever its name. When in doubt a tool counts as one that changes the app.

A destructive tool says so in its docstring and its `SKILL.md`, and `report.md` lists each one with the reason.

A tool that acts for real (sends, posts, or deletes on a website) ships without a test when nightskill is
confident enough in it, and is always destructive: see [Tools that act for real](safety.md#tools-that-act-for-real).
In `tool_specs.json` it has `untested` (why it was not tested), `confidence` and `confidence_why`.

### Reading a site without opening it

A page that lists data usually asks its server for it, as JSON. After the tests, nightskill calls each verified tool that
only reads once more and looks at what the page asked for. When one of those answers is the list on the screen, the tool
gets that address (`direct` in `tool_specs.json`) and asks it from then on. No model is needed for this, neither to find the
address nor to use it.

On crates.io a search took 2.5 to 4.9 seconds on the page, depending on the steps, and 0.6 to 0.7 seconds this way. Read from the page, it
returned the four results that fit on the screen, with their texts cut. The address gives all ten, whole.

An address is taken only when:

- its entries are the rows of the page, in the same order, and everything a row says is in its entry;
- each argument of the tool is a part of it, seen with two different values;
- the same request, made again without the page, gives the same entries;
- it holds no key or token. Cookies are never saved either: when a list needs your sign-in, the signed-in browser reads it.

When the site changes and the answer is not as learned, or it is empty, the tool reads the page as before. Tools that change
something always use the page. A site that sends its lists as finished pages, and not as JSON, has no such address, and its
tools stay as they are. `report.md` lists the addresses with both times. `NIGHTSKILL_DIRECT=0` turns this off.

## When the app changes

A tool clicks the app's own controls, so an update that renames or moves one breaks it. The generated server
notices: a tool call that fails on the app (a control it uses is gone) is written to
`mcp_server/failures.jsonl`, and the error the coding agent sees ends with what to run:

```bash
nightskill repair crm                      # every tool that failed since it shipped
nightskill repair crm --tool crm_read_order --lite
```

A repair run starts where a normal run's repair round starts: with those tools and how each one failed. It explores
only what they need, regenerates only them, and tests them again on a fresh copy of the app. A repaired tool ships
again and its failures are forgotten; the other tools stay as they are. A tool that still fails is taken out of
the server rather than shipped broken. On our small example site, moving the notes behind an "All notes" link
broke `open_note`; the repair run added that click and shipped it again for $0.03.

### Self-repair

A failure that suggests the app changed (a control not found, a window left open) is also counted in nightskill's
data folder (`data/self-repair/failures.jsonl`, with the tool, the error, the time and the app's version when it is
known). The error then says how often the tool failed in the last 7 days and the one command that fixes it, and
`nightskill failures` (and `nightskill doctor`) lists the tools that broke lately.

```bash
nightskill failures                        # the tools that broke in use, how often, and the fix for each
nightskill failures --auto-repair on       # relearn a broken tool by itself, in the background
```

Self-repair is off by default, because a repair spends model money. Turned on (or with `NIGHTSKILL_AUTO_REPAIR=1`
in the server's environment), the server starts `nightskill repair APP --tool TOOL --lite` in the background for
just the broken tool, never twice at once for the same tool, and at most twice a day per tool (`--per-day`, or
`NIGHTSKILL_AUTO_REPAIR_PER_DAY`). Its log is in `data/self-repair/logs/`.

### Healing on a schedule

Waiting for an agent to hit a broken tool is not needed: `nightskill heal` runs every tool's generated test on the
app now and repairs what broke, together with what failed for an agent.

```bash
nightskill heal crm --check-only           # test the tools, write mcp_server/health.json, repair nothing
nightskill heal crm --lite                 # test, then repair the broken ones (web apps without Docker)
nightskill schedule crm --at 03:00 --lite  # every day at 3 am: cron on Linux and macOS, Task Scheduler on Windows
nightskill schedule crm --print            # only show the line; --remove stops it
nightskill schedule crm --lite --notify telegram   # and a message in Telegram when something broke or was repaired
nightskill diff crm                        # what the last repair or run changed in the tools
```

The report goes to your own bot, which takes two minutes to make: [Telegram](chat.md#telegram).

<video class="ns-video" src="../videos/heal.mp4" poster="../videos/posters/heal.jpg" controls muted loop playsinline preload="metadata"
       aria-label="nightskill heal: after the app renamed its controls, three broken tools are relearned and ship again"></video>
<span class="ns-caption">The todo app renamed its controls and three tools broke. <code>nightskill heal todo --lite</code> found them, relearned only those three and shipped them again for $0.03.</span>

A test that first calls another tool to set things up (a task to mark done before showing the done tasks) blames
that other tool when it fails, so only the tool that broke is relearned. Every time a run, a repair or a combine
replaces `tool_specs.json`, the earlier version is kept in `mcp_server/history/` (the last 20), and `nightskill diff
crm --back 2` compares with an older one. `health.json` and `history/` stay on your machine: they are never
published to the hub. When every tested tool works, `heal` writes the day into `report.md` ("Last verified"), and the hub
shows it.

## Tool names and descriptions

Every tool name and description is read by the coding agent each time it picks a tool, so they are kept short.
A new tool's name is the app prefix and the words that say what it does: filler (`the`, `current`) and the kind of
control (`button`, `dialog`) are dropped, so `writer_open_word_count_dialog` ships as `writer_open_word_count`. Its
description is the sentence that says what it does, a sentence naming a tool to call first when there is one, and
the sentence that says what it returns; the clicks and keys the tool makes are left out. Tools shipped by earlier
runs keep their names, since agents may already call them.


An argument that picks one of a fixed set of controls by its name (the filter links All, Active and Completed, a
status list) lists them as an enum in the tool's schema, when every one of them was seen while exploring. The
coding agent sees the allowed values, and a value outside them is refused before the app is touched. Free text and
data (task titles, names) stay plain strings.
