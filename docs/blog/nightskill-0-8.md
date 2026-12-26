---
description: "What is new in nightskill 0.8: research before the first click, learn only the tasks you name, a first look at the home screen, GIMP and other GTK2 apps, and the skill hub on the docs site."
---

# nightskill 0.8: research first, then learn only what you need

nightskill turns an app, even one with no API, into tested MCP tools and Agent Skills for your coding agent. Until
0.7 it learned an app by clicking: everything on the first screen, then everything on the screens that opened.
That finds the controls, but not what people use the app for. 0.8 changes how a run starts.

## Learn only what you need

```bash
nightskill learn gimp --lite -t "flip the image horizontally" -t "rotate the image 90 degrees" \
                             -t "scale the image" -t "export the image as png"
```

Name the tasks you want with `-t` (or `--targets-file`, one per line). The run plans a group for each, does each
one end to end, and stops when every one is reached. The tools it builds are for those tasks only. Without `-t` it
learns everything, as before, starting with the tasks people use the app for most.

A target counts as reached when a group finishes it, when the planner reports it, or when a group ran the command
that does it on the way (Image > Transform > Flip Horizontally for "flip the image horizontally").

## Research before the first click

A person learning Photoshop reads about it first. A run now starts with a small research agent that searches the
web for what the app is for, the tasks people do with it and how (menu paths, shortcuts), and the actions that
would be harmful in a real account:

```bash
nightskill research slack
```

On Slack it marks sending a message, replying in a thread, reacting, uploading a file, starting a huddle, editing
or deleting a message and changing the profile photo as risky: the explorers learn where those are and how to fill
them in, and stop before the final click. On Instagram, liking, following, posting, commenting and changing the
profile are risky. Deleting a note the agent wrote itself in a local app is not.

Search uses [Tavily](https://app.tavily.com) by default (1000 free searches a month, about 150 apps), the
[Brave Search API](https://api-dashboard.search.brave.com), or DuckDuckGo with no key. `nightskill init` finds the
keys you already have. A brief costs about $0.003, takes about 20 seconds, and is kept for two weeks.
`--no-research` skips it. See [Web research](../research.md).

## A first look at the home screen

Then the app is opened once and a vision model reads its first screen together with the brief: where each task
starts, what to handle first (a dialog, a login wall, a tour), and what a fresh copy needs before any task works.
GIMP opens with no image, so its Image menu does nothing: every group now starts by creating a blank image with
File > New. The first look waits for a splash screen to go.

The [pipeline](../pipeline.md) now starts with these two stages.

## Real apps, real fixes

Every number here is a real run in lite mode, with Claude Haiku exploring and Claude Sonnet writing the code.

| App | Targets | Verified tools | Time | Cost |
| --- | --- | ---: | ---: | ---: |
| GIMP 2.10 | flip, rotate 90 degrees, scale, export as PNG | 5, nothing skipped | 10.3 min | $0.16 |
| Excalidraw | draw a rectangle, add a text label, change the stroke color, export as PNG | 4, nothing skipped | 6.0 min | $0.10 |

A full run of an app without targets takes about 15 minutes and $0.24.

Learning GIMP found the problems a toy app never shows, and 0.8 fixes them:

- GTK2 apps such as GIMP 2.10 never mark an open menu's items as showing. An item now counts as shown
  when it lies inside a visible popup menu window.
- Typing into a one-line field or a number field sets its value, as in a browser: 1080 and 540 no longer make
  1080540.
- With a dialog open over a big main window, the dialog's controls are listed first, and unnamed icon buttons are
  named by their tooltip ("Delete this layer").
- Save and Export dialogs open in a folder on a fresh desktop, so a typed file name is saved.
- Prompts an earlier session left behind (Image Recovery, "Restore pages?") are dismissed without restoring.

## The skill hub on the docs site

The [Hub](../hub.md) page lists every app and tool in the hub, with a search box, the install command, and who
taught each app. It is rebuilt whenever the hub changes and after every release. Installing needs only nightskill:

```bash
pip install nightskill
nightskill install calculator --agent claude
```

`nightskill install` now installs what the app's MCP server needs too. The GitHub account whose pull request adds
an app or a tool to the hub is credited on the page, next to each tool it added: `nightskill hub publish APP`
opens that pull request for you.

## Upgrade

```bash
pip install -U "nightskill[lite]"
nightskill init        # finds TAVILY_API_KEY or BRAVE_API_KEY, or offers DuckDuckGo
```

## 0.8.1: your own account, and a few questions first

- **Signed in as you, in its own window.** `nightskill learn slack --lite --account` (or a link such as
  `https://web.whatsapp.com`) learns an app with your account on your own computer. A web app opens in a browser
  window nightskill keeps for the site: sign in once (WhatsApp: scan the QR code), and later runs and the learned
  tools stay signed in. On Linux a desktop app runs with your own HOME on a private desktop shown as a window. The
  driver itself refuses Send, Post, Reply, Delete, typing into a message box and Enter outside a search field, so
  the run only opens, reads and searches. See [Your own account](../accounts.md).
- **It asks what to learn.** Without `-t`, `nightskill learn` asks whether there is anything in particular to learn;
  the Runs page of the control room has the same optional field, and the control room now ships in the pip package.
- **It asks for a Tavily key.** When no search key is found, `learn` says in a few lines what Tavily is for and asks
  for one (hidden, Enter to skip), checks it and saves it in `.env`.
- **Fixes.** A run whose tools all failed no longer leaves them behind for the next run to keep as verified, and an
  app named like a number (`127.0.0.1`) gets tool names that are Python names.

## 0.8.2: a clean pip install that works

- **The todo example works from pip.** `nightskill learn todo --lite` serves the bundled page on `127.0.0.1`, during
  the run and later for its tools; Docker Compose is unchanged.
- **An app it cannot reach stops the run early.** A link whose host does not resolve, or where nothing answers,
  ends the run before anything is planned, with the reason. Slow pages, bot checks and logins work as before.
- **No screen, no problem.** `nightskill daemon --web-only` opens the browser headless when the machine has no
  display, and an error starts with its real cause.
- **Claude Code everywhere.** `--connect claude` registers the MCP server for every folder (`-s user`), and connecting
  the same app again replaces it instead of failing.
- **An honest `doctor`.** It uses the same provider check as `learn`, says once when no role has a model, suggests
  `nightskill init --provider ollama` when Ollama runs but is not set up, and skips the Docker services check on a
  pip install.
- **Choices are enums.** A parameter whose options the run saw on screen (a status: Lead, Active, Churned) is an
  enum in the tool's schema, so a wrong value fails before the app is touched.
- **Names.** Long app names are cut at a word, not in the middle of one; names already in use do not change.
- **Tested as you install it.** CI installs the wheel in clean environments with `[demo]` and `[lite]`, calls tools
  over MCP with no API key, and installs on Windows and macOS.
- **A shorter README.** The details moved to the [documentation](../developers.md).

## 0.8.3: WhatsApp with your account

- **The sign-in is saved whole.** After you press Enter, the sign-in window stays open until the site has stopped
  loading and saving your data (at most two minutes), then closes by itself. WhatsApp Web syncs your chats right
  after the QR code; a window closed in the middle left a half saved profile, and the run then opened WhatsApp on
  "An unexpected error occurred".
- **The same browser as the window you signed in from.** In your own account the run browser starts with the same
  settings and adds no scripts of its own. Elsewhere, the notification permission fix keeps the browser's own
  answer, which WhatsApp Web listens to.
- **An app that shows its own error stops the run.** An error card with a Reload button is never clicked: the page is
  reloaded twice, and if the error stays the run ends before planning, saying to run
  `nightskill session delete web.whatsapp.com` and sign in again. See [Your own account](../accounts.md).

## 0.8.4: the same window in a lite run

- **Your account, as you left it.** `learn --lite --account` hands the kept sign-in to the browser in a way the
  0.8.3 fix did not catch, so the run still added its own scripts there. It now runs the site exactly as the window
  you signed in from.
- **Signing in again.** The "signed in before" line of `learn` says how to sign in again, and
  `nightskill session delete` names the folder it searched when it finds nothing: the sign-in is kept in `./data` of
  the folder you ran `learn` in.

## 0.8.5: tasks in a messenger

- **It finds the person first.** `learn whatsapp --lite --account -t "send a message to Ada"` searches for the person,
  opens the chat and stops at the message box. A chat is known by its title, not by its last message, so the tool
  finds it again tomorrow, and works for any contact: the name is an argument, read without regard to case, accents
  or emoji. A name that fits no chat, or more than one, sends nothing.
- **Your account is safe in other languages.** The rules that refuse Send, Delete or typing a message in your account
  knew English only. They now know other languages, the send icon, and any rich text field that is not a search. If
  you use `--account` with an app that is not in English, upgrade before the next run.
- **A tool that sends is never tested.** It ships untested and waits for `nightskill approve` on every call, which now
  shows the name and the message in their own letters.
- **Better decisions on your tasks.** Tasks you ask for with `-t` run on the medium model tier (the role
  `task_explorer`), and the agent decides again when a click opens a new screen. `NIGHTSKILL_ROLE_TASK_EXPLORER=ANTHROPIC.SMALL`
  goes back to the cheapest one.
- **Names stay here.** In your own account the words of your tasks are not searched on the web.
- **`learn todo --lite` learns again.** On a pip install the run took the example page for another site and left it.

## 0.8.6: a tool that sends is for anyone

- **Not tied to one person.** A task such as "send a message to Ada" sometimes came back as a tool that could write to
  Ada only. The person is now always an argument of a tool that sends.

## 0.8.7: nothing to start

- **Just ask your agent.** A learned tool opens its app by itself, in the background and from any folder, and closes it
  after half an hour without use. No `nightskill daemon` to keep running, no tool to name. `NIGHTSKILL_AUTOSTART=0`
  turns it off; desktop apps on macOS and Windows still need `nightskill daemon`.
- **Signed in once is enough.** The tools use the sign-in you gave `learn --account`, wherever they are called from. They
  used to look for it in the daemon's own folder and could show a QR code again.
- **Your account is not reloaded.** A run in your own account opens the page once, instead of again before the first
  look, every task and the test.
- **Approvals.** `nightskill approve ID` works in any folder, and an approval is kept when the app could not be opened.
  A tool that only opens a chat no longer asks for one, once the app is learned again.

Apps you already learned get this without learning again. Stop the daemon you started by hand, then, in the folder you
learned in:

```bash
pip install -U "nightskill[lite]"
nightskill install-skills whatsapp
```

## 0.8.8: learned apps update themselves, and "sent" means sent

- **`pip install -U` is all.** The apps you already learned get the new version by themselves; the
  `nightskill install-skills` step of 0.8.7 is no longer needed. Coming from 0.8.7 or older, run any `nightskill` command
  once, in any folder, and start a new session of your agent:

```bash
pip install -U "nightskill[lite]"
nightskill version
```

- **A tool that sends says so.** It now answers `"status": "sent"` with the chat and the message, once the app shows the
  message and its box is empty. When it cannot see that, it says "not confirmed" and why, so your agent neither guesses
  nor sends twice. This works for the messengers you already learned.

## 0.8.9: tools that work in steps

- **The steps your tasks need.** You say "message my wife"; the app has her as "Canim Karicigim". You say "rotate the
  photo in my Downloads"; the tools act on the image that is open. A run with `-t` now thinks each task through
  first and also learns up to four supporting tasks: finding a contact or chat by part of its name, opening a file
  from a path, reading what is open (an image's size), exporting to a path. The terminal shows them
  (`plan   your tasks also need: ...`), and the tools say how they chain, so your agent looks up before it acts.
  On GIMP, "invert the colors" and "rotate the image 90 degrees" also gave `open_image` and `read_image_info`:
  four verified tools in 6.7 minutes for $0.69.
- **Files to learn with.** Desktop apps get a colorful sample picture and a text file before every launch, so open
  and export tools are learned and tested on a real file, not a blank image.
- **`nightskill hub publish`** calls only GitHub's REST API and works for the hub's owner too.

```bash
pip install -U "nightskill[lite]"
```

## 0.8.10: edits on a real picture

Learning all of GIMP on 0.8.9 gave 28 verified tools in 43 minutes for $1.36, and showed what to fix:

- **Edits are tested on content.** GIMP opens with no image, and some tests rotated or cropped an empty window. Codegen
  now knows what a fresh copy needs, and the tests of an edit open the sample picture first (or create an image).
  Groups open it too, instead of an empty document whose edits show nothing.
- **Exports do not meet old files.** The sample folder is cleaned before every launch and reset, so an export test
  is never asked "Replace?" about a file an earlier group saved.
- **`CLAUDE_CONFIG_DIR` is respected** by `--connect claude` and `install-skills`.

Rotate, crop to content and export as PNG on GIMP now ship with an open tool, an image info tool and a check that a
file exists: 6 verified tools, none failed, in 10 minutes.

```bash
pip install -U "nightskill[lite]"
```

## 0.8.11: a failed setup is not a failed tool

Learning all of GIMP on 0.8.10 shipped 14 verified tools and failed 21, and 17 of those never ran: their tests open
the sample picture first with `open_image`, whose first version failed and was fixed one round later. Those tools
went back to codegen with nothing to fix and were not tested again. A test that fails in its setup now waits for the
fix of the tool it calls first, and runs again with it, unchanged.

```bash
pip install -U "nightskill[lite]"
```

## 0.8.12: the path box is always there

Learning all of GIMP on 0.8.11 shipped 32 verified tools and failed none, in 40 minutes for $0.89. Then Claude Code
asked it to open a picture, and `open_image` failed: it types the path into the Location box of the Open dialog, and
the fresh desktop that served the tool showed a row of folder buttons instead. GTK hides that box until someone
clicks its pencil button once, and remembers the choice: that had happened on the desktop the tool was learned on.
Every private desktop now shows the box, so a path typed during learning is typed the same way later.

With it, one request ran six tools in a row: open the picture and read its size, mirror, rotate, scale to half,
brighten and export.

```bash
pip install -U "nightskill[lite]"
```

## 0.8.13: a published app is in its pull request

`nightskill hub publish gimp-2-10` opened a pull request that changed the hub's index and nothing else. The hub's
`.gitignore` hides the outputs of your own runs and lists the apps it holds, so `git add` skipped the new app's
folder without a word. The folder is now added on purpose, and the app joins the list in `.gitignore`. A test runs
the real `git` with the hub's `.gitignore` to check what goes into the commit.

The README now opens with the GIMP run: 32 tools learned with no targets, then one Claude Code request that uses six
of them in a row.

```bash
pip install -U "nightskill[lite]"
```

## 0.8.14: GIMP with 128 tested tools

A run with no targets now surveys every menu first and opens every dialog it finds, so it reaches deep entries such
as Filters > Artistic > Cubism by their route. On GIMP 2.10 that run explored 1005 screens with 2010 actions in
2 h 16 min for $2.94 and shipped 108 tools, each passed its test. With 20 tools of an earlier run, the hub's
gimp-2-10 now has 128.

```bash
nightskill install gimp-2-10
```

Desktop tools are more reliable:

- A tool is done only when the app finished: it waits for a dialog to close once its file is written, then reads
  again.
- Export replaces a file that is already there, and a path relative to the agent's folder works.
- A tool that saves a file says what it saved, and for an image its color, and when it is one flat color.
- A tool's visible text starts with the window it acted in.
- An app that asks a question as it opens gets an answer, so its tools and tests can reach it.

The README now opens with one Claude Code request that makes five Mona Lisa remixes in GIMP: 20 tool calls,
4 min 13 s, $0.36.

```bash
pip install -U "nightskill[lite]"
```

## 0.8.15: painting in GIMP, and desktop apps that keep their work

GIMP's hub copy has 135 tools now. `nightskill learn` added seven that paint on the open image: brush strokes
through points, a filled free-form shape, a filled ellipse, a gradient, the foreground color by its hex code, the
default colors and the image's size. Every point is in the image's own pixels, whatever the zoom.

```bash
nightskill install gimp-2-10
```

What changed for every app:

- A desktop app stays as the last session left it. A new MCP session (a new Claude Code chat) goes on with the
  image or document that is open, instead of starting the app again. A test still starts it clean.
- A drawing tool says what the canvas looks like now: where it changed and the main colors of each ninth of it,
  so an agent that cannot see the canvas knows what is on it. A tool that fills the shape it drew measures the
  fill, not the clicks.
- A tool that opens the same menu path as the last one through that menu skips it while the field or canvas it
  leads to is still on the screen: the second call of a painting tool is about 3 s faster in GIMP.
- A canvas behind a toolbox that has the focus is found too.

```bash
pip install -U "nightskill[lite]"
```

## 0.8.16: whole forms, on the desktop and on the web

A learning run now opens the forms of an app before any agent explores, changes each field, confirms, opens the form
again and compares. The fields that kept their value become optional arguments of one tool, without a model call. In a
web app it does the same with lists, their records and the forms behind them; on a public site or in your own account
this step submits nothing.

OpenRocket, the model rocket simulator, is the first example: 420 settings found, 132 proven, 31 tools in the hub.

```bash
nightskill install openrocket
```

What changed for every app:

- A tool that changes something says what changed: `"explanation": "Thickness: 0.2 -> 0.1 cm"`.
- Calls an agent sends at the same time run one after the other.
- When the app crashed or was closed, and had to be started again, the next tool that would change something does
  nothing once and says that unsaved changes are gone.
- The memory keeps a page per screen, merges notes that say the same, and retires the ones that are out of date.
- Java apps need no special launch options any more: nightskill loads Java's accessibility bridge itself.
- A list or tree whose rows its app draws itself (the furniture catalog of Sweet Home 3D) is read from the screen with
  OCR, and its rows can be clicked by name, also when the app shows the name cut short.
- The form survey tells a toolbar's own window ("Edit preferences") from the forms of rows, and never tries settings of
  the whole app: with another language no button has its name any more.
- Fixed: an argument named after a Python word (`from`) broke the whole generated server, a failing test could be
  blamed on another tool, and a changed document's title (`*report`) was taken for a window left open.

Learning is more thorough, not faster: OpenRocket took 129 minutes and $1.68, against 27 minutes and $0.29 for 8 tools
before.

```bash
pip install -U "nightskill[lite]"
```

## 0.8.17: repairs that know more

Sweet Home 3D, the interior design app, is in the hub with 20 tools: Claude Code with Haiku 5.5 furnished a flat with
them for $0.02 ([the video](../videos/flat.mp4)).

```bash
nightskill install sweethome3d
```

Learning it, and repairing the tools that failed at
first, showed these problems, all fixed for every app:

- A drawn list (a catalog of pictures) is read with its selected row too, and without the tooltips that covered names.
- Of rows with the same name the selected one is meant: of two equal chairs, the one that was just added. A table row
  also comes before a catalog picture of the same name.
- A question an app asks only sometimes ("Overwrite?") is named with its buttons, and the fix may answer it.
- `nightskill repair` knows the forms the learning run found, and why each tool failed its last test.
- A tool that deletes is tested with one call: the second one looked for the row that was just deleted.
- A generated test may name a table row by its first cell ("Armchair" for the row "Armchair 120").

```bash
pip install -U "nightskill[lite]"
```

## 0.8.18: tool calls on Linux desktops are faster

A tool paused for a fixed time after each click and key, long enough for a slow app. Now nightskill watches the screen
and goes on once the app is done; the old pause is only the limit. "Add furniture" in Sweet Home 3D, 11 steps, went
from 14.3 seconds to 6.8.

- A form's fields are found where they were a moment ago, when the same windows are open and the field has not moved.
  The whole window is not read again for each one.
- Lists that an app draws itself (read by OCR) are read only when a step needs a row.

The tools you have get this with the new version; nothing has to be learned again.

## 0.8.19: faster again, and lists are read from the right window

- The mouse and the keyboard use one open connection instead of a new program for each click, and a field that has the
  focus is typed into at once. The same "Add furniture" call went from 7.4 to 6.2 seconds, both measured one after the
  other on the same computer.
- A tool that opens a list reads that list. It used to read the longest table on the screen, also when that was in the
  window behind it: HomeBank's payees came back as scheduled payments.
- A list without column headers is read by its entries. GIMP's layers came back empty.

With these, all HomeBank and GIMP tools of the hub pass their tests again.

```bash
pip install -U "nightskill[lite]"
```
