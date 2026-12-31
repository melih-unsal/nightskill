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
  1. Type `Berlin` into textbox 'From': enter the start point in the From field
  2. Type `Munich` into textbox 'To': enter the destination city in the To field
  3. Press `Return`: Start the search to get the route with distance and time
  writing the description and the plan
  testing www_openstreetmap_org_get_driving_directions on the site itself (4 steps, 2 tests)
Saved www_openstreetmap_org_get_driving_directions: 3 of 3 tests passed.
Gets the driving route between two places in OpenStreetMap and shows the total distance, the total time and the turn-by-turn steps for any pair of places.
Arguments: from_place, to_place
1. Type `{from_place}` into textbox 'From' (replacing its content): enter the start point in the From field
2. Type `{to_place}` into textbox 'To' (replacing its content): enter the destination city in the To field
3. Press `Return`: start the search to get the route with distance and time
4. Read the result (page)
Model cost: $0.002
```

`nightskill teach` needs `pip install "nightskill[lite]"`, also with your own agent.

- **It reads first.** While the app opens, nightskill searches the web for how the task is done there and reads up to three
  pages: the menu, the fields, what must be selected before. The searches are in general words, without the names and
  texts of your task. An app on your own network is not searched for, and `--no-research` turns it off.
- **Description, arguments and plan** are written from the actions and from pictures of the screens: what the tool
  does for any input, what differs the next time, and why each step is done, in order. The plan is in the tool's skill.
- **Detours are left out.** A wrong menu, or a dialog opened and cancelled, is not a step of the tool. When the tool
  does not do the same without them, they stay.
- **It is tested before it is added.** On a fresh copy of the app the tool runs with the values that were shown and
  with other ones. The app must then show the same changes ("new row 'Bed'"), with the other value ("new row
  'Armchair'"). A tool that fails is not added, and you are told why.
- **What acts for real is not repeated.** A control that sends, buys or deletes is refused unless the task asks for it,
  and a tool that sends is saved untested. A password is never typed: sign in first with
  `--account` (below).
- **A web app has no fresh copy.** The task and its tests act on the site for real: adding a contact adds a few. Use a
  test account. A tool that deletes on a site is not tested: a site does not bring back what a test deletes.

It needs a model key (`nightskill init`) and stops at `--budget` (default $0.50). It works with web apps and desktop
apps. On Windows and macOS a desktop app is shown on your own screen: start `nightskill daemon` in a terminal first, as
for `nightskill learn` ([Operating systems](platforms.md)).

### A task that needs something to be there

Every lesson starts on a fresh copy of the app, and there is nothing to sort in an empty sheet. `--after` calls a tool the
app already has first, with its arguments, and the tests of the new tool start with it too. Repeat it for more than one.

```bash
nightskill teach libreoffice-calc "Sort A1:B3 by the column Price, the highest first" \
  --after "libreoffice_calc_write_table start_cell=A1 table_text='Item	Price
Bread	3.20
Milk	1.10'"
```

### In place of a tool

A learned tool that does its task only partly is taught again. With `--replace` the new one takes its name and its place,
so your agents and your saved jobs go on with it. A lesson that does not pass its tests leaves the old one as it is.

```bash
nightskill teach openrocket "Run all flight simulations of the design: select every simulation first" \
  --name openrocket_run_simulations --replace
```

### Spreadsheets

In a spreadsheet the agent names a cell or a range by its address, `B2` or `A1:C5`, and writes a whole table at once: a tab
between the columns, a line break between the rows. The table is one argument of the tool, its place another. A range
that is chosen last is what the tool returns, as rows.

### On a site that needs your account

```bash
nightskill teach https://your-site.example "Post /home/ada/tour.mp4 to the community show and tell, titled My tour" --account
```

A browser window of nightskill's own opens on the site. You sign in there once, press Enter in the terminal, and the
agent does the task as you. The sign-in is kept on your computer, so the next lesson and the tool do not ask again. For
sites such as Reddit or Slack `teach` asks for this by itself. Without a task, `nightskill teach URL --account` only signs
in: do that first when your own agent teaches (`--mcp`). The agent acts in your account for real, and some sites have
rules about automated use: read them, and try in a place of your own first. When a site asks to prove that a person is
there, the lesson says so and waits up to five minutes: do it in the window, and it goes on where it was. A tool that meets
the question stops and has your agent ask you. More on [your own account](accounts.md).

With the login saved (`nightskill credentials set URL`), nobody has to be there: the lesson logs in by itself, and so does
the tool when the site has ended the session. More on [logins](web-apps.md#sites-behind-a-login-2fa-included).

### Files

Name a file in the task with its full path and the agent gives it to the site: a picture, a video, a document. The path
becomes an argument of the tool. Only a file that the task names is uploaded, and never a hidden one or one in a hidden
folder (`.ssh`, `.env`). When the site keeps its button grey until the file has arrived, the tool waits for it, up to
three minutes. A tool that uploads counts as one that reaches other people: it is saved untested. Files work on websites.

### Which model

`teach` runs on the small tier, Claude Haiku 5.5. Ten tasks (three in a CRM, a to-do list, OpenStreetMap, GIMP, HomeBank
twice, OpenRocket and Sweet Home 3D), taught twice each with 0.9.3: all 20 lessons ended in a tool that passed its tests,
in 35 to 157 seconds, for $0.001 to $0.003 each. The three CRM tasks on Claude Sonnet 5.5 passed as well, in the same
time, for $0.049 to $0.066. For a task the small model does not manage, use the bigger one:

```bash
NIGHTSKILL_ROLE_DEMONSTRATOR=ANTHROPIC.MEDIUM NIGHTSKILL_ROLE_TEACHER=ANTHROPIC.MEDIUM nightskill teach APP "TASK"
```

### With your own agent

Your agent can be the one that does it. Then nightskill calls no model and needs no key:

```bash
claude mcp add nightskill-teach -- nightskill teach --mcp
claude "Use nightskill-teach: open https://your.app, add the contact Ada Lovelace, and save that as a tool"
```

```bash
codex mcp add nightskill-teach -- nightskill teach --mcp
codex "Use nightskill-teach: open https://your.app, add the contact Ada Lovelace, and save that as a tool"
```

`open_app` takes `look_up`, a web search in general words ("sort rows by a column"): your agent gets the matching parts of
the pages with the first screen, and still no model is called.

The server has five tools: `open_app`, `act`, `see` (a picture of the screen), `save_tool` and `test_result`. The tests
take longer than some agents wait for one answer (Codex: 60 seconds), so `save_tool` answers after 40 seconds at the
latest, and `test_result` brings the rest.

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
- A tool that clicks something that deletes is marked destructive: the [safety layer](safety.md) can ask you
  before it runs, and it tells your coding agent.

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
