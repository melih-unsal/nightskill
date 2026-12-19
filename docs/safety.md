---
description: "Which tools of a learned app run, which wait for your approval and which never run, and the audit log of every call."
---

# Safety and approvals

An agent with a tool that deletes things can delete the wrong things. Every MCP server nightskill generates
checks each call against a policy first, asks you before the risky ones run, and writes down every call.

## What happens by default

Tools that delete or overwrite data wait for your approval. Everything else runs.

```text
agent   todo_delete("Buy milk")
server  todo_delete needs the user's approval before it runs: this tool is destructive (clicks 'Delete {title}').
        Ask the user to approve request b358b8 (`nightskill approve b358b8`), then call it again with the same
        arguments.
you     nightskill approve b358b8
agent   todo_delete("Buy milk")      runs, once
```

<video class="ns-video" src="../videos/claude.mp4" poster="../videos/posters/claude.jpg" controls muted loop playsinline preload="metadata"
       aria-label="Claude Code adds and completes tasks with the learned tools; the delete waits for nightskill approve"></video>
<span class="ns-caption">Claude Code adds two tasks and completes one with the learned tools. The delete waits until <code>nightskill approve</code>, then runs once.</span>

With `nightskill chat serve` running, the request also reaches you in [Slack or WhatsApp](chat.md), and
`approve b358b8` there works the same. An approval is for one call: the same tool with the same arguments, within
15 minutes. Other arguments make a new
request. `nightskill deny ID` refuses it, and the agent is told not to call it again.

A tool is destructive when nightskill saw it remove rows in its tests, when it clicks a control that removes or wipes
data ("Delete", "Clear all", "Sign out"), when its name says so (`crm_remove_contact`), or when it acts for real.

## Tools that act for real

Some tasks cannot be tested without doing them: sending a message, posting, replying, inviting, buying, and in a
run in your own account (`learn --account`) deleting or archiving too. nightskill still learns them, so an agent
can be asked to "send Ada a message":

- The explorers go up to the last control and stop there. They find the message box and the Send button (or note
  that the app sends with Enter) in the element tree, and look at a screenshot when the tree does not name it. That
  control is never pressed.
- Codegen builds the whole tool from those screens, final control included, and rates how sure it is that the steps
  do the task (`confidence`, 0 to 1), with the evidence behind it.
- The tool is never tested, since its test would send. It ships when its controls were all seen and its confidence
  is at least `NIGHTSKILL_GEN_UNTESTED_MIN_CONFIDENCE` (0.8 by default); below that, it is reported as failed with
  the reason.
- A tool that ships this way is destructive, so it waits for your approval on every call under the default policy.
  Its description tells the calling agent that it was not tested and how confident nightskill is, and `report.md`
  lists it under "Shipped without a test" with its confidence and evidence.

## The commands

```text
nightskill approvals [--all]          the calls waiting for you, in every app on this machine
nightskill approve ID | deny ID       let one call run, or refuse it
nightskill policy APP                 every tool of APP and what happens when an agent calls it
nightskill policy APP --mode MODE     ask-destructive (default), ask-writes, read-only or allow
nightskill policy APP --allow T --ask T --deny T    rules for single tools; T may be a pattern (todo_*)
nightskill policy APP --no-audit      stop writing the audit log; --reset goes back to the default
nightskill audit APP [--limit 20]     the last calls: when, which tool, with what, the decision, how it went
```

| mode | tools that only read | tools that change the app | destructive tools |
|---|---|---|---|
| `ask-destructive` (default) | run | run | ask you |
| `ask-writes` | run | ask you | ask you |
| `read-only` | run | never run | never run |
| `allow` | run | run | run |

Rules for single tools come before the mode: `deny` first, then `allow`, then `ask`.

```bash
nightskill policy espocrm --mode ask-writes --allow "espocrm_create_*"
```

## Where it is kept

Next to each server, in `outputs/APP/mcp_server/`:

| file | what |
|---|---|
| `policy.json` | the policy (`nightskill policy` writes it) |
| `approvals.json` | the requests and your answers |
| `audit.jsonl` | one line per call; long arguments are cut at 200 characters |

None of them is shared when you publish an app to the hub. `NIGHTSKILL_POLICY_FILE` points a server at another
policy, for example one kept for a whole team. `NIGHTSKILL_POLICY=off` turns the layer off: nightskill does this
for its own tool checks, and the generated tests run without it.
