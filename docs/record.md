---
description: "Teach nightskill by doing a task once in a browser window, or by describing it in words: it becomes a tool and a skill of the app."
---

# Teach by showing

`nightskill learn` explores an app on its own. When you already know the task you want, show it once instead.

```bash
nightskill record http://localhost:3000 --name add-contact --describe "Add a contact with a name and a kind"
nightskill record crm --name close-ticket --describe "Close a ticket with a note"   # a configured or learned app
```

A browser window opens at the app. Do the task once, then close the window (or press Enter in the terminal).
Every click, typed text, choice in a list and Enter becomes a step of one tool:

```text
Recorded crm_add_contact (5 steps, arguments: contact_name)
  1. type textbox Contact name {contact_name}
  2. select combobox Kind Work
  3. click button Add contact
  4. click button Remove {contact_name}
  5. read page
```

<video class="ns-video" src="../videos/record.mp4" poster="../videos/posters/record.jpg" controls muted loop playsinline preload="metadata"
       aria-label="nightskill record: a task done once in a browser window becomes the tool todo_add_done"></video>
<span class="ns-caption">A real recording: add a task and tick it in the window, close the window, and <code>todo_add_done</code> is a tool with 4 steps.</span>

- The text you typed becomes the tool's arguments, named after their fields (`contact_name`), with what you typed
  as the example its test uses.
- A control named after something you typed ("Remove Ada Lovelace") follows the argument ("Remove
  {contact_name}"), so the tool works for any contact.
- Controls are found by their role and name, like learned tools, with a stable selector (`#id`,
  `[data-testid]`, `[name]`) when the page has one.
- A tool that clicks something that deletes is marked destructive, so the [safety layer](safety.md) asks you
  before it runs.

The tool joins the app's MCP server and skills (a new app is made for a link nightskill has not learned):

```bash
nightskill test crm                   # run its test on a fresh copy of the app
nightskill install-skills crm         # give it to your coding agent
```

Recording the same `--name` again replaces the tool. Recording opens a real window, so it needs a screen: on a
server, describe the task instead.

## Teach by describing

Some tasks are a routine more than a tool: "every Friday, list the open tickets and close the ones older than a
month". Describe it, and it becomes a skill the agent follows with the app's tools:

```bash
nightskill describe crm --name weekly-cleanup "Every Friday, list the open tickets. Close the ones older than a month with the note 'stale'."
```

The skill (`skills/crm-weekly-cleanup/SKILL.md`) has your words and the list of the app's tools to use.

## Where it is kept

Recordings and descriptions are kept in `outputs/APP/recordings/` (never published to the hub: they hold what you typed), so a later `nightskill learn` or `repair` of the
app keeps the described skills, and you can see exactly what was recorded (`events`) and what it became (`spec`).
