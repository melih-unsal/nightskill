---
description: "What nightskill does and does not do while it learns, which tools of a learned app run or never run, and the audit log of every call."
---

# Safety

Every MCP server nightskill generates checks each call against a policy that you can change, and writes down every call.

## What happens by default

- **You ask your agent for it, and the tool does it.** Nobody asks you a second time: a message is sent, a task is deleted,
  and when the app asks "Delete this task?", the tool answers yes.
- **A question no tool expects is yours or your agent's to answer.** In a desktop app the tool closes the question, tells it with
  its buttons, and your agent answers with `<app>_answer_question`. A button is pressed only when the same question comes up again.
- **While it learns, nothing is sent, posted or bought**, and a delete you ask it to learn on a website is never pressed
  ([below](#while-it-learns)).
- A tool that opens an entry by its name refuses a name that is a dangerous button of the app ("Delete all").

Your coding agent has its own question before it calls a tool. That one is not nightskill's: allow the tool there.

## To hold something back

There is no question before a call, and nothing to approve. What a tool may do is set once for the app:

```bash
nightskill policy APP --mode read-only      # only tools that read
nightskill policy APP --deny "*_send"       # never this tool; a pattern works too
```

Up to 0.9.11 a mode could ask you first (`ask-outward`, `ask-destructive`, `ask-writes`, `--ask`). That is gone. If you had set
one, the tools it held back do not run until you decide: `nightskill policy APP --mode allow` lets them run.

A tool is destructive when nightskill saw it remove rows in its tests, when it clicks a control that removes or wipes
data ("Delete", "Clear all", "Sign out"), when its name says so (`crm_remove_contact`), or when it acts for real. The
server marks it with `destructiveHint`, so your coding agent may still ask you itself before it calls it.

## While it learns

- **A delete is learned without pressing it.** Asked to learn "delete a task" on a website, with or without `--account`,
  nightskill finds the Delete button, notes which row or page it belongs to, and stops there. It adds nothing to delete either: a test
  account and your own account are treated the same. The tool ships untested and says so. An empty list shows no Delete button,
  so have at least one item on the site.
- An app you only gave the name of is treated the same.
- Examples it adds for other tasks ("add a task") have a name that starts with "nightskill", those of the tests always. It deletes
  them after the tests, and names those it could not delete at the end of the run and in `report.md`. In your own account
  the explorers only open, read and search.
- **A check box is put back.** Learning "mark a task as done" ticks one of your tasks, and so do the tests of the new tool.
  It adds no example for that when there is something to tick. It notes how each box was before its first click, and puts
  it back after each part of the learning and after each round of tests. One it could not put back is named at the end of the run and in `report.md`.
- Your own rules in the goal ("Never delete a part") always stand.
- [`teach`](record.md) does the task you describe, for real. "Delete the task Buy milk" deletes it.

## When the app asks back

A tool that deletes meets the app's question for the first time when you use it. It goes on in this order:

1. The browser's own question ("OK / Cancel") is answered with OK.
2. A new No and a new Yes ("Cancel" and "Yes, delete", in many languages) are recognised by their shape, and Yes is pressed.
3. Anything else ("Type DELETE to go on") goes to the small model, which sees the new texts and controls and says what to
   press or type. This step needs nightskill and a model key on the computer the tool runs on.

Then it looks whether the item is gone. When it is not, or nobody could answer, the tool fails and says what the app shows.

## Tools that act for real

Some tasks cannot be tested without doing them: sending a message, posting, replying, inviting, buying, and in a
run in your own account (`learn --account`) deleting or archiving too. nightskill still learns them, so an agent
can be asked to "send Ada a message":

- The explorers go up to the last control and stop there. They find the message box and the Send button (or note
  that the app sends with Enter) in the element tree, and look at a screenshot when the tree does not name it. That
  control is never pressed.
- Codegen builds the whole tool from those screens, final control included, and rates how sure it is that the steps
  do the task (`confidence`, 0 to 1), with the evidence behind it. When nightskill finds every control of the tool on a
  screen it recorded, the number is at least 0.85, whatever the model said.
- The tool is never tested, since its test would send. It ships when its controls were all seen and its confidence
  is at least `NIGHTSKILL_GEN_UNTESTED_MIN_CONFIDENCE` (0.8 by default); below that, it is reported as failed with
  the reason.
- It runs when your agent calls it. Its description tells the calling agent that it was not tested and how confident nightskill is, and `report.md`
  lists it under "Shipped without a test" with its confidence and evidence.

## The commands

```text
nightskill policy APP                 every tool of APP and what happens when an agent calls it
nightskill policy APP --mode MODE     allow (default) or read-only
nightskill policy APP --allow T --deny T    rules for single tools; T may be a pattern (todo_*)
nightskill policy APP --no-audit      stop writing the audit log; --reset goes back to the default
nightskill audit APP [--limit 20]     the last calls: when, which tool, with what, the decision, how it went
```

| mode | tools that only read | tools that change the app | tools that delete | tools that send, post or buy |
|---|---|---|---|---|
| `allow` (default) | run | run | run | run |
| `read-only` | run | never run | never run | never run |

Which tools only read is worked out from their names and steps ([how](outputs.md#destructive-and-read-only-tools)), and
`nightskill policy APP` lists what would run. After an update of nightskill it is worked out again for the apps you have.

Rules for single tools come before the mode: `deny` first, then `allow`.

```bash
nightskill policy espocrm --mode read-only --allow "espocrm_create_*"
```

## Where it is kept

Next to each server, in `outputs/APP/mcp_server/`:

| file | what |
|---|---|
| `policy.json` | the policy (`nightskill policy` writes it) |
| `audit.jsonl` | one line per call; long arguments are cut at 200 characters |
| `calls.jsonl` | the calls of the last day, whole and with their results, for [`nightskill job save`](jobs.md); only your user can read it |

None of them is shared when you publish an app to the hub. `NIGHTSKILL_POLICY_FILE` points a server at another
policy, for example one kept for a whole team. `NIGHTSKILL_POLICY=off` turns the layer off: nightskill does this
for its own tool checks, and the generated tests run without it.

## Who it trusts

[SECURITY.md](https://github.com/melih-unsal/nightskill/blob/main/SECURITY.md) says what happens with a hub app, a shared job, a saved login and a web page
that would like to use nightskill, what is still open, and what the command line sends (no telemetry).
