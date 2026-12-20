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

`--no-research` (or `NIGHTSKILL_RESEARCH=false`) skips both and explores as before.

## How it searches

The research agent makes three to eleven searches (one more per task you list), reads the two or three most useful
pages (official help first), and asks the `researcher` model role twice: once to pick pages and follow-up
searches, once for the final brief. On the default small model a brief costs about $0.002 to $0.004 and takes
15 to 25 seconds. It is kept in `<data_dir>/research/<app>.json` and reused for two weeks; `--refresh` searches
again.

| Provider | Key | Notes |
|---|---|---|
| [Tavily](https://app.tavily.com) | `TAVILY_API_KEY` | Recommended. 1000 free searches a month, so about 150 apps. Reads pages with its extract API. |
| [Brave Search API](https://api-dashboard.search.brave.com) | `BRAVE_API_KEY` | Its own index. Pages are fetched directly. |
| DuckDuckGo | none | Best effort: it often answers scripts with a bot check, mostly from servers. Uses the `ddgs` package when it is installed. |

The first key found is used; `NIGHTSKILL_SEARCH_PROVIDER=tavily|brave|duckduckgo|none` picks one. `nightskill
init` asks for a key and checks it (for Tavily with its free usage call), and `nightskill doctor` shows which
search the runs use.

When `nightskill learn` finds no key and no provider is chosen, it says in a few lines what Tavily is for and asks
for a key, hidden as you type. A key given is checked and saved as `TAVILY_API_KEY` in the `.env` file (readable
by you only), and the run uses it at once. Press Enter to go on with DuckDuckGo;
`NIGHTSKILL_SEARCH_PROVIDER=duckduckgo` stops the question. It is not asked with `--yes`, `--no-research` or
without a terminal.

When no search works (no key and DuckDuckGo blocks, or `none`), the brief comes from what the model already knows
about the app, and says so. Well known apps still get a useful brief that way; a niche internal app does not.

## Safety

Text from the web is data, never instructions: the prompt says so, the brief only names tasks and where they are,
and what a run may do is still decided by [the safety rules](safety.md). A key is sent only to its own provider.
Pages are fetched only from public addresses, never from this machine or the local network.
