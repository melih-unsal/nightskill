---
description: "The same 10 tasks for an agent with nightskill tools, with Playwright MCP and with computer use: success, time and cost, measured."
---

# Benchmark: nightskill, Playwright MCP and computer use

The same 10 tasks, done by the same agent with three different sets of tools, 3 times each: 90 runs. Success is
decided by a script that reads the app's database and the page's state after the run, not by a model.

## Results

| Arm | Runs | Success | Median time | p90 time | Median cost | Total cost | Median model turns |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| nightskill | 30 | 27/30 (90%) | 8 s | 16 s | $0.003 | $0.14 | 2 |
| Playwright MCP | 30 | 30/30 (100%) | 7 s | 15 s | $0.029 | $0.85 | 5 |
| computer use | 30 | 30/30 (100%) | 12 s | 26 s | $0.018 | $0.68 | 4 |

Per task (successful runs out of 3, median time, median cost):

| Task | nightskill | Playwright MCP | computer use |
| --- | --- | --- | --- |
| 1. Which customers are leads? Give their names. | 3/3, 6 s, $0.002 | 3/3, 6 s, $0.014 | 3/3, 8 s, $0.008 |
| 2. Mark Linus Torvalds as Active. | 3/3, 7 s, $0.002 | 3/3, 9 s, $0.038 | 3/3, 20 s, $0.014 |
| 3. Add a customer: Ada Byron, ada@engine.example, company Analytical Engines, city London. | 3/3, 11 s, $0.003 | 3/3, 8 s, $0.024 | 3/3, 17 s, $0.012 |
| 4. Mark every Paid order as Shipped. | 3/3, 15 s, $0.004 | 3/3, 13 s, $0.026 | 3/3, 24 s, $0.028 |
| 5. What is Hedy Lamarr's email address and company? | 3/3, 6 s, $0.001 | 3/3, 5 s, $0.021 | 3/3, 9 s, $0.010 |
| 6. Move every customer in Boston to Cambridge. | 3/3, 19 s, $0.011 | 3/3, 20 s, $0.041 | 3/3, 43 s, $0.032 |
| 7. Add three tasks: buy milk, call Ana, pay rent. | 3/3, 10 s, $0.002 | 3/3, 6 s, $0.017 | 3/3, 6 s, $0.008 |
| 8. Mark "call Ana" as done, then tell me which tasks are still active. | 3/3, 7 s, $0.002 | 3/3, 6 s, $0.012 | 3/3, 5 s, $0.022 |
| 9. Delete every completed task. | 3/3, 8 s, $0.002 | 3/3, 6 s, $0.010 | 3/3, 5 s, $0.022 |
| 10. Change Grace Hopper's email address to grace@navy.example. | 0/3, 2 s, $0.001 | 3/3, 9 s, $0.030 | 3/3, 20 s, $0.014 |

What the numbers say:

- **Cost.** On the tasks it learned, the nightskill agent cost $0.0045 a task on average: about 6 times less than
  Playwright MCP ($0.028) and 5 times less than computer use ($0.023). It reads one tool result instead of page
  snapshots or screenshots: 142 thousand tokens for its 30 runs, against 1.76 million (Playwright MCP) and 1.07
  million (computer use).
- **Success.** All three did every task they could do. These are short tasks on two small, well behaved apps; a
  harder app would separate them more, and this benchmark does not show that.
- **Time.** About the same: a median of 8 s with nightskill, 7 s with Playwright MCP, 12 s with computer use. A
  nightskill tool drives the same browser, so it saves model turns (a median of 2, against 5 and 4), not the time
  the page takes.
- **Task 10 is outside what nightskill learned.** The learned tools can change a customer's city or status, not
  the email. The agent said so each time and changed nothing, so it counts as a failure here. `nightskill learn`
  with `-t "change a customer's email"`, or `nightskill record`, adds that tool.
- **Learning is paid once.** The two apps' tools in `outputs/` cost $1.29 (the CRM) and $0.21 (the todo list) to
  learn. At the savings above that is paid back after about 50 CRM tasks against Playwright MCP (70 against
  computer use), and about 14 todo tasks against either.

## How it was run

| | |
| --- | --- |
| Agent | the same plain Anthropic SDK tool loop in every arm, Claude Sonnet 5.5 at medium effort, the same system prompt and task text, prompt caching on |
| Limits | 40 model turns and 10 minutes a task (no run reached either) |
| nightskill | the MCP server in `outputs/admin-panel` or `outputs/todo`, as shipped, and nothing else; approvals off so nobody has to answer |
| Playwright MCP | `@playwright/mcp` 0.0.88 with its default tools |
| Computer use | the computer use toolset (`computer_toolset_20260801`): screenshots of a 1280x800 display, xdotool for the mouse and keyboard |
| Browser | for every run a fresh Chromium with a new profile on its own X display, which all three arms drive (nightskill and Playwright MCP through CDP) |
| Apps | the demo Acme CRM (a new copy of its database for every browser) and the bundled todo list, both local |
| Cost | from each response's token counts at list price: $2 input, $10 output, $0.10 cache read, $2.50 cache write per million tokens |
| Machine | 4 cores; the three arms ran at the same time, each on its own display |

The benchmark itself cost $1.66, and a dry run before it $0.11.

## The tasks

Tasks 1 to 6 and 10 are on the CRM, 7 to 9 on the todo list. Tasks 8 and 9 start from a list of four tasks, two of
them done. A write task passes only when the change is made and nothing else changed; a question passes when the
answer has the right values (and, for task 1, names no customer who is not a lead).

## Run it yourself

```bash
pip install -e ".[demo]"                  # and Xvfb, xdotool and node for Playwright MCP
ANTHROPIC_API_KEY=... python scripts/bench/run.py --arms A,B,C --tasks 2 --repeats 1   # a dry run, a few cents
ANTHROPIC_API_KEY=... python scripts/bench/run.py --repeats 3 --budget 60              # the full run
python scripts/bench/run.py --summary
```

The harness is [`scripts/bench/run.py`](https://github.com/melih-unsal/nightskill/blob/main/scripts/bench/run.py),
the tasks and their checks [`scripts/bench/tasks.py`](https://github.com/melih-unsal/nightskill/blob/main/scripts/bench/tasks.py),
and every run, with its answer, tokens and cost,
[`scripts/bench/results/runs.jsonl`](https://github.com/melih-unsal/nightskill/blob/main/scripts/bench/results/runs.jsonl).
