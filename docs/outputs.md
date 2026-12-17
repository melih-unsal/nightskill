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
│       └── SKILL.md           # Agent Skills format: name, description, steps, warnings
└── mcp_server/
    ├── server.py              # FastMCP server with the verified tools only
    ├── ns_runtime.py          # tiny runtime that drives the app through the sandbox daemon
    ├── tool_specs.json
    ├── requirements.txt
    └── tests/test_calculator_tools.py
```

<p align="center">
  <img class="ns-shot" src="../screenshots/learned.png" alt="Learned page: five verified tools generated for the todo web app, each with its description, parameters and L2 evidence" width="85%">
  <br>
  <sub>What a real run on the todo web app produced: five tools, all verified by their generated tests.</sub>
</p>

Tools are generated only from L2 knowledge above `GEN_MIN_CONFIDENCE` and must cite it as evidence.
Every tool gets a test that runs against a fresh sandbox slot; only tools whose tests pass are put in
`server.py` and get a skill. Run the tests yourself:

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
- **It uses its input**: a lookup (a filter, a search, opening a record) is called again with another input
  that the app really showed next to the tested one while it was explored (the "Paid" filter next to "Shipped",
  another order), or with a search that matches nothing. If both answers are the same, the tool ignores its input
  and fails, whatever the expected value says. A filter that ends on the unfiltered list passes "expect Shipped",
  but not this.

Tools that change the app (save, add, delete) are not called with a second input.

### Destructive and read-only tools

Every tool in `server.py` carries MCP tool annotations, so a client such as Claude Code can ask before it runs a
tool that removes data. They are set from what the tool does, not from a hand-kept list of names:

- **`destructiveHint: true`** when a step clicks a control an explorer flagged as dangerous and never clicked
  (it is in `app_graph.json`), a control or key that removes or wipes data ("Delete {title}", "Clear all",
  ctrl+w), or the tool's own name says it removes something (`crm_remove_contact`, whatever request is behind it).
- **Rows that disappear** in a tool's own test mark it destructive too: the test of every tool that changes the app
  compares the rows on the screen before and after the call, and a tool that took rows away is marked, even when
  its buttons have harmless names.
- **`readOnlyHint: true`** for lookups that change nothing (search, filter, open, read).

A destructive tool says so in its docstring and its `SKILL.md`, and `report.md` lists each one with the reason.
