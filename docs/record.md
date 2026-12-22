---
description: "Teach nightskill a task once: an agent does it, you do it in a browser window, or you describe it in words. It becomes a tested tool and a skill of the app."
---

# Teach by showing

`nightskill learn` explores an app on its own. When you already know the task you want, one time is enough: let an
agent do it, do it yourself, or describe it.

## An agent does it once

```bash
nightskill teach https://www.openstreetmap.org/directions \
    "Get the driving directions from Berlin to Munich: the distance and the time"
nightskill teach homebank "Show the transactions of the account Cheque account"
```

<video class="ns-video" src="../videos/teach.mp4" poster="../videos/posters/teach.jpg" controls muted loop playsinline preload="metadata"
       aria-label="An agent gets driving directions on OpenStreetMap once, nightskill makes a tool of it, and the tool is called for three other pairs of cities"></video>

nightskill opens a copy of the app of its own, its agent does the task, and what it did becomes a tool:

```text
  opening www-openstreetmap-org: the task, and then its tests, act on this site for real
  1. Type `Berlin` into textbox 'From': enter start point
  2. Type `Munich` into textbox 'To': Enter destination in To field
  3. Press `Return`: Submit the route search with Enter in the To field
  writing the description and the plan
  testing www_openstreetmap_org_get_driving_directions on the site itself (4 steps, 2 tests)
Saved www_openstreetmap_org_get_driving_directions: 3 of 3 tests passed.
Gets the driving route between a start place and a destination place. Returns the total distance and the travel time, along with the turn-by-turn steps.
Arguments: from_place, to_place
1. Type `{from_place}` into textbox 'From' (replacing its content): enter the start point in From
2. Type `{to_place}` into textbox 'To' (replacing its content): enter the destination in To
3. Press `Return`: submit the search to show the route with distance and time
4. Read the result (page)
Model cost: $0.037
```

- **Description, arguments and plan** are written from the actions and from pictures of the screens: what the tool
  does for any input, what differs the next time, and why each step is done, in order. The plan is in the tool's skill.
- **Detours are left out.** A wrong menu, or a dialog opened and cancelled, is not a step of the tool. When the tool
  does not do the same without them, they stay.
- **It is tested before it is added.** On a fresh copy of the app the tool runs with the values that were shown and
  with other ones. The app must then show the same changes ("new row 'Bed'"), with the other value ("new row
  'Armchair'"). A tool that fails is not added, and you are told why.
- **What acts for real is not repeated.** A control that sends, buys or deletes is refused unless the task asks for it,
  and a tool that sends is saved untested and waits for your approval. A password is never typed: sign in first with
  `nightskill login`.
- **A web app has no fresh copy.** The task and its tests act on the site for real: adding a contact adds a few. Use a
  test account. A tool that deletes on a site is never tested, and waits for your approval when it is used.

It needs a model key (`nightskill init`) and stops at `--budget` (default $0.50). It works with web apps and desktop
apps. On Windows and macOS a desktop app is shown on your own screen: start `nightskill daemon` in a terminal first, as
for `nightskill learn` ([Operating systems](platforms.md)).

### With your own agent

Your agent can be the one that does it. Then nightskill calls no model and needs no key:

```bash
claude mcp add nightskill-teach -- nightskill teach --mcp
claude "Open the CRM at https://your.app, add the contact Ada Lovelace, and save that as a tool"
```

The server has four tools: `open_app`, `act`, `see` (a picture of the screen) and `save_tool`.

## You do it once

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

Recordings and descriptions are kept in `outputs/APP/recordings/` (never published to the hub: they hold what was typed, and
pictures of the screens an agent saw), so a later `nightskill learn` or `repair` of the
app keeps the described skills, and you can see exactly what was recorded (`events`) and what it became (`spec`).
