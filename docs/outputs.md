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
