---
description: "Before a learning run clicks anything, nightskill reads about the app on the web: what it is for, the tasks people do with it, and what must never be done for real."
---

# Research before clicking

A person who opens an app for the first time learns it much faster after reading what it is for. Once they know
it is a messenger, they look for how to send a message, change the profile photo and set a status, instead of
clicking every button to find out. nightskill does the same: before a learning run explores anything, a small
research agent searches the web for the app and writes a brief.

```text
nightskill research slack
nightskill research gimp -t "remove the background of a photo" -t "resize an image to 800 pixels wide"
nightskill research https://web.whatsapp.com --json
```

The brief says:

- what the app is and its category ("team messenger", "raster image editor");
- its main features and the names it uses for its parts (channel, thread, layer);
- the tasks people do with it, most common first, each with where it is in the UI when the sources say
  ("Image > Scale Image", "Ctrl+K");
- its menus and their items, as its manual lists them;
- which of those reach other people or cannot be undone (sending, posting, liking, following, deleting your data,
  changing your profile on a shared account). A run learns where these are and fills them in, and never makes
  the final click;
- the pages it relied on.

The planner starts from those tasks, so exploration goes after what users actually do, and the tools that come out
match them. A run of Slack, for example, goes straight for messages, threads, status and search.

## Learn only what you need

An app like GIMP or Photoshop has far more to learn than one person uses. List your tasks and the run learns those
and stops when they are reached:

```text
nightskill learn gimp --lite -t "remove the background of a photo" -t "resize an image to 800 pixels wide"
nightskill learn calculator --lite --targets-file my-tasks.txt     # one task per line, # comments allowed
```

Without `-t`, `nightskill learn` asks in the terminal: "Is there anything in particular you want nightskill to learn?"
Type one task per line and press Enter on an empty line to start, or press Enter at once to learn the whole app.
It does not ask with `--yes`, with `--goal`, or when no one is at the terminal (a script, CI, or
`NIGHTSKILL_NO_ASK=1`). The Runs page of the control room has the same optional field ("What should it learn?"),
one task per line.

With targets:

- the research looks up how to do each one, and the first look at the app says where each starts;
- the planner makes one group per task (or per two tasks on the same screen); each group does its task end to end
  with example values, writes down the controls it used, and finishes; it does not wander into other menus;
- a task counts as reached when its group finished it, or when the planner says an earlier group did it on the way;
- the run ends when every task is reached (or after a few rounds that reach nothing new), and the tools built are
  those tasks, without the usual extra batches.

On Galculator, three targets (multiply two numbers, square root, memory store and recall) took 3 to 7 minutes and
$0.05 to $0.09 and gave a verified tool for each, where learning the whole app took about 15 minutes and $0.24.

Without targets the run still learns everything, but it starts from the tasks the research found instead of
clicking every control first.

### The steps your tasks need

A person does not talk like the app. "Message my wife" means a contact saved as "Canim Karicigim"; "rotate the photo
in my Downloads" means an image that has to be opened from that path first; "make it half as big" means a width and
a height the agent has to read. One tool per task cannot finish such a request, so before exploring, a run with
targets thinks each task through step by step and adds up to four supporting tasks: finding the person or chat by
part of its name, opening a file from a path, reading what is open (an image's size), saving or exporting to a path.
The terminal shows them (`plan   your tasks also need: ...`), they are learned and built like your own tasks, and
the tool descriptions say how they chain ("Call gimp_open_image first", "pass one of the names as `contact` to
whatsapp_send_message"). A task that sends to a person always gets the contact search. Supporting tasks never send,
post or delete; in your own account they only open, search and read. The model role is `task_planner` in
`config/models.yaml`.

Desktop apps get two sample files on the machine that runs them, written before every launch: a 640x400 PNG
picture (a sky, a sun, a hill and a house, so every edit shows) and a short text file, in the temp folder under
`nightskill-samples`; anything else saved there is removed before each launch and reset, so an export never meets
a "Replace?" question it did not learn. Groups open them instead of an empty document, codegen is told what a fresh
copy needs (an image open in GIMP), and the tests of an edit, an open or an export tool set up with them.

## What a run does first

```text
research   web search, the brief                  nightskill research APP shows the same
first look the app is opened once, after its splash screen; a vision model reads its first screen with the
           brief: where each task starts, what to handle first (a dialog, a login wall, a tour)
example    an app that keeps its work in files gets a small file of its own, made and saved in the app itself
survey     (a whole app, no targets) every menu and submenu is opened once and written down; the menus, the
           screen and the brief's tasks go on the todo list, each once
plan       groups for the tasks, then exploring and generating as before
```

Some apps need something before any task can be done: GIMP opens with no image, so its Image menu does nothing.
The brief and the first look say so ("create a blank image with File > New, then OK"), and every group starts with
that step. A target counts as reached when a group finishes it, when the planner reports it, or when a group ran
the command that does it on the way (GIMP's Image > Transform > Flip Horizontally for "flip the image
horizontally"). Words every target shares, or the app's own name has ("image" in GIMP), do not make a control
relevant to a target.

A real run on GIMP 2.10 with four targets (flip horizontally, rotate 90 degrees, scale, export as PNG) shipped five
verified tools, those four and the blank image they start from, with nothing skipped, in 10.3 minutes for $0.16.
A full run of an app without targets takes about 15 minutes and $0.24.

`--no-research` (or `NIGHTSKILL_RESEARCH=false`) skips all four and explores as before.

## The example file

Many programs open empty: a notebook without a note, a password manager without a database. Their menus then only say
"select a note first", and a run learns little. So with `--lite` on Linux, a run first does what a person does with a new
program: it makes a small file with two or three things in it, saves it, and checks that the app shows it when it is opened
with it. A small model does this in the app itself, as in [`nightskill teach`](record.md), with at most 26 actions and $0.04.

| App | What was made | Time | Cost |
|---|---|---|---|
| CherryTree 1.1 | a notebook with two notes | 57 s | $0.006 |
| KeePassXC 2.7 | a password database with two entries | 59 s | $0.006 |
| Planner 0.14 | a project with two tasks and a resource | 46 s | $0.004 |

From then on the app opens with a new copy of that file at every start: for the survey, for each group and for each test. So
the run may also learn to delete and change things. The file is kept in `<data_dir>/lite/working/` for the next run of the app.
The tools you get start the app as always, without it.

It is skipped for an app without files (a calculator), for an image editor (it has the sample picture), when the app's
command in `apps.yaml` already opens a file, on a Mac, with `--account` and with `--sandbox`.

## How it searches

The research agent reads the way a person would, in up to three rounds, and every step is a call to the
`researcher` model role:

1. **Plan.** It names the app the way people search for it, with the installed version ("GIMP 2.10" for GNU Image
   Manipulation Program 2.10.36), and writes ten different searches: the official manual, a reference of the menus,
   the menus with the most items, common tasks by name, shortcuts, a beginner tutorial. The version comes from the
   app's `version` in `apps.yaml`, else from the package that installed it (Debian or RPM), else from its launch
   command (`gimp-2.10`).
2. **Filter.** The model reads every result's title, address and snippet and drops what is not about this app and
   this version: another program with a similar name, another major version whose menus differ (GIMP 3.0 pages for
   GIMP 2.10), a page in another language, a download mirror, a page that sells a service. It picks the pages worth
   reading in full, the official manual first.
3. **Read.** Each picked page is read in full, a manual that is one long page in up to eight parts of 14,000 characters,
   and the model takes notes on it alone: the
   features, the tasks with their menu paths, every menu it lists with its items, the app's words for its parts.
   A page that turns out to be about something else, or about another version, is dropped there.
4. **Next.** The model looks at the notes so far, names what is missing ("the Filters menu items", "how to add
   text") and writes new searches or picks more pages, until the notes cover the main menus and at least 15 tasks
   with how to do them.
5. **Brief.** The brief is written from the notes. The menus and the tasks are merged from every page in code, so
   nothing a page explained is lost on the way.

On GIMP 2.10 one pass makes 20 searches, reads 15 pages (11 of them from the official 2.10 manual), drops 60
results (GIMP 3.0 and 2.8 pages, Persian, Japanese and Dutch copies of the manual, service sites) and writes a
brief with 40 tasks and 10 menus, for $0.02 on the default small model. Every page read and
every result dropped is kept with why, in `<data_dir>/research/<app>.json` (`read`, `dropped`, `notes`), and the
brief is reused for two weeks; `--refresh` searches again.

| Provider | Key | Notes |
|---|---|---|
| [Tavily](https://app.tavily.com) | `TAVILY_API_KEY` | Recommended. 1000 free searches a month, so about 150 apps. Reads pages with its extract API. |
| [Brave Search API](https://api-dashboard.search.brave.com) | `BRAVE_API_KEY` | Its own index. Pages are fetched directly. |
| DuckDuckGo | none | Best effort: it often answers scripts with a bot check, mostly from servers. When it gives nothing, the `ddgs` package is tried, when it is installed. |

The first key found is used; `NIGHTSKILL_SEARCH_PROVIDER=tavily|brave|duckduckgo|none` picks one. `nightskill
init` asks for a key and checks it (for Tavily with its free usage call), and `nightskill doctor` shows which
search the runs use and how many Tavily searches are left this month.

When the searches of a plan are used up, or a key is refused, the research goes on with the next provider that has a
key, then with DuckDuckGo, and says so. If you set `NIGHTSKILL_SEARCH_PROVIDER`, it stays with that one.

When `nightskill learn` finds no key and no provider is chosen, it says in a few lines what Tavily is for and asks
for a key, hidden as you type. A key given is checked and saved as `TAVILY_API_KEY` in the `.env` file (readable
by you only), and the run uses it at once. Press Enter to go on with DuckDuckGo;
`NIGHTSKILL_SEARCH_PROVIDER=duckduckgo` stops the question. It is not asked with `--yes`, `--no-research` or
without a terminal.

When no search works (no key and DuckDuckGo blocks, or `none`), the brief comes from what the model already knows
about the app, and says so; such a brief is not kept, so the next run searches again. Well known apps still get a useful brief that way; a niche internal app does not.

## The survey

Exploring finds a menu's entries by clicking through it one screen at a time, and an entry deep in a submenu is
easy to miss: GIMP's Filters > Blur holds twelve filters. Before exploring a whole app, a run does what a person
does at a new app: it opens every menu, reads it, and only then starts working.

1. **Crawl.** With the app on its first screen, every menu of the menu bar is opened, then every submenu in it,
   depth first, and each entry is written down with its route ("Filters > Blur > Gaussian Blur..."), enabled or
   not. Only menus are clicked, never a command, so nothing in the app changes. When a submenu is greyed out until
   a document is open, the app is opened again with the sample picture or text and those menus are read again.
2. **Dialogs.** Every entry whose label ends in "..." opens a dialog. Each one is opened once, its fields are
   read, and it is closed again with Escape (or Cancel) without changing anything. The clicks go into the app
   graph the way an explorer records them, so the catalog knows each dialog's fields (Gaussian Blur's two
   standard deviations, Canvas Size's width, height and offsets) without a group spending steps on it. Entries
   that print, send, or remove something are left to the groups. When the menus are greyed out without a
   document, the app is opened with the sample picture or text first. A plug-in's dialog runs in a process of
   its own (GIMP's Script-Fu and legacy filters); its window is read too.
3. **Forms.** On every page of the main window each row of a tree, a list or a table is selected and the button
   that edits it (Edit, Properties, Configure) pressed, and in an app with few plain menu entries those are opened
   too ("Preferences", "Component analysis"). The form that opens is read tab by tab and cancelled. Then every
   field is proven: it gets another value, OK, the form is opened again, and a field that kept the value is one a
   tool can set. A field that did not hold is tried once alone, and one that is hopeless in one form is not tried
   alone in the next. None of this calls a model. Each form becomes one tool with an optional argument per proven
   field, and one more reads them all; the generated tests check them like any other tool. Tasks a proven form does
   are taken off the list, so the groups spend their steps on what no form does. `NIGHTSKILL_FORMS=false` skips it.
4. **Look.** A vision model reads a screenshot of the main window for what the menus do not name: the toolbox, the
   panels, the canvas, each tool with what it does.
5. **Merge.** One model call reads the menus, the screenshot's tools and the brief's tasks and writes one list of
   tasks, each once, with the exact menu route that does it when there is one.

Every menu entry goes on the app's todo list with its route. An explorer sent to it opens the menus on the way by
name from any screen (Filters, then Blur), so a deep entry is reached even when the window title changes as the
image does. A task that a menu entry does is written on that entry ("for: blur an image") instead of a second item;
a task no menu does (the Crop tool's fixed aspect ratio, a filter's split preview) goes on the list as a task,
and groups of their own do those end to end, then undo them.

On GIMP 2.10 the crawl opens 63 menus and lists 590 entries in about four minutes, with no failure: the whole
Filters tree (Blur 12, Distorts 19, Artistic 17, Enhance 11 and so on), Colors with 25 entries, every tool of the
Tools menu. With the sample picture open it then opens 201 to 205 of the 241 dialog entries (the rest need a
selection, a path or a named buffer first) in about 15 minutes, Script-Fu and legacy plug-in filters included, and
the catalog gets a path with its fields for each. The look names 25 tools and panels, and the merge turns the brief's 40 tasks and the screen into 55
tasks, 38 of them on a menu route and 17 new, for under a cent. `NIGHTSKILL_SURVEY=false` skips it; a run with
`--target` does not survey, as it learns only its tasks.

## Forms of a web app

A web app has no menus to survey, so a run looks for its lists and forms instead, before any agent explores and
without a model call:

- **Lists.** It follows the links of the app, one or two pages per kind of address, and notes each table of records
  with its columns, its search field and its filters.
- **Forms.** The page that adds a record and the page that changes one are read: every labelled field, its options,
  and which ones are required.
- **Proof.** Only on an app at a local or private address, and never in your own account: a record is added with test
  values and looked for in the list, and each field of a record gets another value, is saved, read again and put back.
  **On a public site this step submits nothing**: its lists and forms are only read.

The tools that come out are tested like any other: one lists the records with the filters as optional arguments, one
reads a record, one adds one, and one changes any proven field of a record named by the caller. Two records with the
same name are never guessed between: the tool stops and lists them.

What it does not do yet: drop-downs built in JavaScript, date and file fields, lists longer than one page, and card
lists without a table. The agents still explore those.

## Safety

Text from the web is data, never instructions: the prompt says so, the brief only names tasks and where they are,
and what a run may do is still decided by [the safety rules](safety.md). A key is sent only to its own provider.
Pages are fetched only from public addresses, never from this machine or the local network.
