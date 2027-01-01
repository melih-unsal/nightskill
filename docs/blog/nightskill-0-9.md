---
description: "What is new in nightskill 0.9: an agent does a task once in a web or desktop app, and it becomes a tested tool with a description, a plan and arguments."
---

# nightskill 0.9: do it once, then it is a tool

An agent that uses an app by looking at the screen starts from nothing every time. The tenth time costs as much as the
first. With 0.9 the first time is kept.

```bash
nightskill teach https://www.openstreetmap.org/directions \
    "Get the driving directions from Berlin to Munich: the distance and the time"
```

<video class="ns-video" src="../../videos/teach.mp4" poster="../../videos/posters/teach.jpg" controls muted loop playsinline preload="metadata"
       aria-label="An agent gets driving directions on OpenStreetMap once, nightskill makes a tool of it, and the tool is called for three other pairs of cities"></video>

The agent does the task once. What it did becomes a tool of the app's MCP server, and a skill, for any two places:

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

## What happens in between

1. **Every action is recorded** with a picture of the screen and with what changed on it: a window that opened, a new
   row, a field with another value.
2. **The description, the arguments and the plan are written from that.** What was typed or chosen this time becomes an
   argument. Each step says why it is done.
3. **Detours are taken out**: the wrong menu, the dialog that was opened and cancelled.
4. **The tool has to prove itself on a fresh copy of the app**, with the values that were shown and with other ones. If
   adding "Bed" gave a new row "Bed", then adding "Armchair" must give a new row "Armchair". A search box that holds the
   word is no proof. A shorter way that does not end where the demonstration ended is not taken.

A tool that does not pass is not added.

From then on it is one call. The same tool, called three times by an MCP client, with no model in it:

| From | To | Answer | Time |
| --- | --- | --- | ---: |
| Istanbul | Ankara | 443 km, 4:38 h | 7.4 s |
| Paris, France | Lyon, France | 464 km, 4:57 h | 4.5 s |
| Madrid, Spain | Lisbon | 629 km, 6:50 h | 4.0 s |

## Measured

One run each on a computer with four cores, some of them at the same time:

| App | Task shown | Actions | Time with its tests | Model cost |
| --- | --- | ---: | ---: | ---: |
| OpenStreetMap (web) | Get the driving directions from Berlin to Munich | 3 | 63 s | $0.037 |
| A to-do list (web) | Add a task and mark it as done | 3 | 38 s | $0.024 |
| GIMP | Create an image of 400 by 300 pixels | 5 | 95 s | $0.048 |
| Sweet Home 3D | Add a bed from the catalog to the home | 3 | 134 s | $0.031 |
| OpenRocket | Set the length of the nose cone to 12 | 3 | 146 s | $0.033 |
| HomeBank | Show the transactions of an account | 1 | 150 s | $0.024 |

## Your own agent can do it

Then nightskill calls no model and needs no key:

```bash
claude mcp add nightskill-teach -- nightskill teach --mcp
```

[How it works, and what it refuses to do](../record.md).

## Also in 0.9

- A row of a table is clicked where it is, also when the table has hidden columns, and one that is not in view is
  scrolled to with the mouse wheel. Before, a double click on such a row did nothing and reported success.
- A list that opens empty is read as empty. Before, the tool returned the table of the window behind it.
- When an app answers with a message box ("Duplicate payee name. Try another name."), the call fails with that text.
  Before, a tool that closes its window at the end closed the box too and reported success.
- A web page that says it is loading is waited for (up to 12 seconds), and a result read while it still loads comes with
  a warning. Before, a slow answer was read as the page without it.
- A line over a whole table ("Distance: 443km. Time: 4:38.") is read as a text of the page and not as a column's name.
- `nightskill install-skills` updates the skills of recorded, shown and described tasks too.

## 0.9.3: a lesson for less than a cent

- **`teach` and `learn -t` run on the small model tier** (Claude Haiku 5.5). Ten tasks in seven apps, taught twice each:
  20 of 20 lessons ended in a tested tool, for $0.001 to $0.003 each ([the numbers](../record.md#which-model)). The
  table above was measured with Claude Sonnet 5.5.
- **The right one of several links with the same name.** A page with three "Add" links had the first one clicked.
- **"Already exists" is an answer.** A form that does not take the same thing twice no longer makes a working tool fail
  its test.
- **The second test value is one the app has.** A made-up account name failed a lesson in HomeBank.
- **Codex does not give up on the tests.** It waits 60 seconds for a tool; `save_tool` now answers after 40 at the
  latest, and the new `test_result` brings the rest.

## 0.9.52: a job that comes back in your project becomes one call

`nightskill watch` learned from what an agent did in the browser. Now it also looks at git projects: a release, a version bump, one more example. When Claude Code has done such a job
and the project had a commit like it before, nightskill writes a script of it in the background, and the next time Claude makes one call. The script first has to make the same commit
on a copy of the project, and then the right one for other values. [How it works, and what it does not do](../jobs.md#jobs-that-come-back-in-a-git-project).

We tried it on eight jobs in projects it had never seen. Claude Code used 18% fewer tokens with it, and 34% fewer than with the `CLAUDE.md` of its own `/init`. It
helps only with jobs that come back: in ten public projects, 1% to 28% of the commits were like an earlier one.

- **A wider idea did not work, so it is not in nightskill.** Past sessions in a project often begin with the same steps. We ran those before each request and handed over the result.
  Over seven old bug fixes, three times each, that saved 16% of the tokens, with a range from 39% less to 17% more. That is [no proof](../numbers.md#once-with-an-agent-then-a-command).
- **A very long session no longer fills the memory.** One of 858 MB took 7 GB, and now 43 MB.
- **A project cannot put its own files in the place of nightskill's.** With a `json.py` or an old copy of nightskill in the folder, Python took that one.

## 0.9.51: learning an app from its name alone

`nightskill learn` was given the names of apps it had never seen and nothing else. Most of what went wrong was not in the tools, but in how they were tested. What was fixed is
general, and no app has a rule of its own:

- **It makes an example first.** Many apps open empty, and then half of their menus are grey. nightskill now makes a small file in the app itself (two notes, a project with two
  tasks), and explores and tests with that. Audio apps get a short sound, image apps a picture.
- **Every test starts from the same place.** The app is opened again after the old one has closed, its settings are put back, and the windows of the very first start are gone.
- **It goes to the right view.** A button that only one tab, view or panel has is reached the way the exploration reached it.
- **More failed tools are corrected without a model.** The reason a test gives often says what is missing: a field, a closing button, a file that has to be open.
- **Everyday jobs come first**, also those no manual mentions, so a small budget is spent on what people do with the app.
- **`teach` reads the web too**, before it does your task in the app.
- **It says so when it cannot.** An app that tells the system nothing about its buttons, or that ends with an error, is refused at once, before anything is paid for.

The last run was Zim, a note app that had played no part in this work: 19 tools passed their tests in 36 minutes for $0.30, among them make, link, find and delete a page. 29 did not
and were left out. All runs, also the weak ones, are in [the numbers](../numbers.md#learning-an-app).

## 0.9.50: apps that show two tables at once, and apps you cannot read

nightskill learned three apps it had never seen: Typora and PDF Studio Viewer, which are closed source, and the football manager game Bygfoot. It got the names of the tasks and nothing
about how to do them. What it could not learn at first was fixed in nightskill itself, not for one app:

- **Several tables on one screen.** Each tool reads its own table, by one of its columns, and an empty table is answered as empty.
- **A tool is tested where you will use it.** One that clicks rows runs its test on the screens the other tools leave, too. In the game, a tool that swapped two players put both up for
  sale when the transfer list was open. Now such a tool goes to a screen it works from, or does not ship.
- **An app that asks something is heard.** "There are injured players in one of the teams. Continue?" used to be cancelled without a word. The agent now gets the sentence and can
  settle it. Boxes that only tell something are closed one after the other, and the answer starts with what they said.
- **And it is answered.** Each desktop server has one more tool, `<app>_answer_question`. When an app asks something in the middle of a call ("Do you still want to buy the player?"), the
  agent gets the question and its buttons, and chooses one. The button is pressed only when the same question comes up again. A read-only policy does not allow it.
- **A tool that reads goes back to its page first.** A tool that reads the panel "Your next opponent" gave back the league table when another tool had opened that. It now sees that its label is
  missing, goes back and looks again. If the label is still not there, the answer says so.
- **Texts and menus an app only draws** are read from the screen, and a tool whose effect no text tells is tested by the picture.
- **A task without a tool is asked for again** when a tool for something near it only looked like it.
- **A description promises only what the test saw.** The game's command "Rearrange team" was described as "the best line-up". It only puts the players in order, and an agent that
  believed it left better players on the bench. Now the descriptions of the tools that act are read once more, next to what changed in their tests.
- **Rows keep the number the app gives them**, so an agent sees who starts and who sits on the bench. When a value was entered and nothing on the screen followed, the answer says so.
- **A refused value is not reported as done.** The game takes back a new formation while a banned player starts, and the answer read "442 -> 433". Now it also says that the line-up is
  the same as before, when other rows of the screen changed, too.
- **A tool that swaps two rows is not marked as read-only.** It was, so its answer kept quiet about what the swap changed, and a client could have run it without asking.
- **Saving is proved on the disk.** Ctrl+S shows nothing on the screen. A tool that saves the file the app was started with now looks at the file and says that it was written.
- **A message in front of the app is told, not hidden.** "Element not found" was all an agent heard when a file opened with a warning. Now it hears the warning. An app whose first window
  is such a message is found, too.
- **`nightskill run TOOL --fresh`** opens the desktop app anew first. In a script that builds one version of an app after the other, each run has to see the version just built.

All three are in the hub: `nightskill install typora`, `pdf-studio-viewer` or `bygfoot`. The app itself has to be on your computer. [What the runs cost](../numbers.md#learning-an-app).

## 0.9.49: three rows with the same factor

In a short list, three prices for a whole pack are too few for the rule of 0.9.48: at least 5 rows, and more than 20%. But they have something in common. When at least 3 new rows
changed by about the same factor, such as 12 times or half, the app now enters nothing of the list by itself, and says the factor. It looks at changes from 40% more or less, so a normal
rise does not stop it, and a small change of all prices, such as another currency, is not seen.

Tried with made-up data in Odoo Community. 3 of 10 new rows had the price of a pack of twelve, and nothing went in. After the right list was saved under the same name, all 10 went in by
themselves, with the right prices. The idea came from a reader on Reddit. How it works is in [the app](../app.md#the-same-two-lists-each-day).

## 0.9.48: it stops when a list looks strange

One wrong price can be a slip. Many of them mean that something is wrong with the list: a column moved, or the prices are for a whole pack. Then the rows that look right can be
wrong too. When more than 20% of the new rows do not fit, and at least 5, the app enters nothing of the list by itself, says how many rows it was, and asks you. When a better
list comes, it goes on by itself.

- **A name you chose counts for that list only.** "Lamp big" can be one thing for one supplier and another for the next. In the list of another supplier the app shows your choice and asks.
- **You see where it knows a name from:** the day, the file and the row. **Forget this name** takes it back. What you chose in an older version counts for every list until you forget it.

Tried with made-up data in Odoo Community. In a list of 42 lines, 8 of the 28 new rows had the price of a pack of twelve, and nothing went in. After the right list was saved
under the same name, the app entered 27 new prices, all of them right, and left 3 rows to a person. How it works is in [the app](../app.md#the-same-two-lists-each-day).

## 0.9.47: the right row, and the wrong price

A row can belong to the right product and still have a wrong price: a comma in the wrong place, or the price of a whole pack. The app now compares the new
price with the price now. From 40% more or less it does not enter the row by itself, and asks you. You can change the number or switch it off, and for a stock or for hours
you can switch it on.

- **Each choice says what it does:** "New price: 297.00 becomes 3086.20 (+939.1%)".
- **The rows that wait are in groups:** which one it is, whether the new value is right, whether it is in already, and what is not in your second list.
- **Rows that nobody looks at are said again** after two days, and the flow shows since when they wait.

Tried with made-up data in Odoo Community, with a price of 308.62 written as 3086.20 in the list. The app entered the 26 other new prices by itself, all of them right, and left that
one to a person. The ideas came from people who answered a question on Reddit. How it works is in [the app](../app.md#two-lists-what-belongs-together).

## 0.9.46: two lists, each day

Match two lists once, then give it a time under **Schedule**. The app reads both files again at that time, enters what is new and sure, and leaves the rest to you:
the flow says how many rows wait, and one click opens them. Nothing goes in twice, also when the list of yesterday comes again with a few lines more.

It also remembers more of what you chose. When a payer can be two of your customers and you say which one, it knows the next time. When the same payer
paid for two of them, it asks.

Tried with made-up data in Odoo Community: 12 lines of a price list were entered with a person, and a minute later the file had 42. The app entered 27 more by itself, all of them
right, and left 3: one with the number of another product, and two that the shop does not have. How it works is in [the app](../app.md#the-same-two-lists-each-day).

## 0.9.45: two lists, any two

The matching of payments and invoices now works for any two lists: new prices and products, tracking numbers and orders, hours and people. Give the app the
list with the new values and the list from your program. It finds the columns that both share, says which rows belong together, and asks about those it is not sure of.
Then the flow that you taught once enters them. No AI is asked, and both lists stay on your computer.

Tried with made-up data in Odoo Community: 42 lines of a supplier's price list and 60 products. Some lines had no number, one written in another way, or the number of
another product. 37 lines were sure, and all 37 were right. For 3 more the right product was one of the buttons, and 2 were products that the shop does not have. All 40 new prices
are in the right product, and the other 20 products are as they were. How it works is in [the app](../app.md#two-lists-what-belongs-together).

## 0.9.44: which payment is for which invoice

Give the app the list from your bank and your open invoices. It finds the invoice of each payment, also when the reference is wrong or only a part was
paid, and enters them with the flow that you taught once. No AI is asked, and both lists stay on your computer.

Tried with made-up data in Odoo Community: 38 lines of a bank list and 47 open invoices. 17 lines were sure, and all 17 were right. For 18 more the right invoice
was one of the buttons. Three stayed out: two payers are not on the list, and one could be for either of two invoices with the same amount. We stopped the app in the middle of entering them and started it again: at the end all 36 entries
were in the right invoice with the right amount, and none was there twice. How it works is in [the app](../app.md#payments-and-open-invoices).

## 0.9.43: payments and emails, once

Tried on made-up invoices in Odoo Community: 18 payments from a table, each in the right invoice with its amount and date.

- **Nothing goes out twice.** Emails and payments cannot be taken back when a later step does not work. nightskill now looks at
  what the browser sent, whatever the button is called, and such a row waits for you.
- **What did not arrive is not called done.** When the connection breaks while a payment is sent, or the window of the site stays
  open, the row is unsure.
- **Tick what is missing.** The app lists the unsure rows. You look at the site, tick those that are not there, and only they run.
- **An amount that is typed is one of the row**, also when the site had filled in the same number.
- **Try the first row** runs one row, and not the whole table.

## 0.9.42: twenty rounds as a person who types data every day

We used the app like somebody who enters data for a living, on shops, forms, an encyclopedia and a CRM, and changed what got in the way. The app has it from version 1.0.17.

- **The answer belongs to what you asked.** When a list is searched, the app waits for the new list. What stood there before is not the answer.
- **An answer that moved is found, on long pages too.** The app shows its picture and asks, and remembers the place.
- **Tables from real life.** Any CSV that Excel writes, a title above the table, a name in two columns for one field, column names in another language than the site, empty cells, and the
  result file dropped in again to finish the rest. A schedule can do just the new rows of a file.
- **What will be different next time?** After "Show me" you say what changes and what stays the same.
- **Plain words.** A run that stops says whether something was changed on the site already, and what to do now. "Do it again and let me watch" shows it once more.
- **Quicker.** A page that came to rest is not waited for: 29 deals in a CRM took 83 seconds, with each one opened again and compared.

## 0.9.41: which rows

- **After a table the app lists the rows that are not as typed**: the first value of the row, its number and the field. The first five are in the app, the result file has all.
- [A video of it](../app.md#is-it-really-saved): 27 deals in a CRM that loses a field now and then, and the 3 that it lost.

## 0.9.40: is it really saved?

- **It opens the record again.** A site can say "Saved" and lose a field. After a job saved something, nightskill opens the record in a new tab and
  [compares each value with what was typed](../app.md#is-it-really-saved). No model is asked, and nothing is sent.
- **Written in another way is the same.** "2027-01-20" is "Jan 20, 2027", and "1200" is "$1,200.00".
- **It says what it could not compare**, and when it did not find the record. Tried with a CRM that was made to lose the summary, and then to keep the old salesperson: both were
  found in each row.
- **You decide.** "That is fine" leaves a field out from then on. A switch, or `--no-compare`, turns it off.

## 0.9.39: which column goes where

- **Your choice is kept.** Say once that "Deal" goes into "Search", and the next table of that flow gets the same. A table that runs by itself does, too.
- **It looks at the values.** You typed "Priya Nair" when you showed the job, and one column has that name in it: that column is suggested. A date goes to the only column of dates.
- **With your key, it asks for the rest.** "Temsilci" is "Salesperson". A small model gets the names of the fields and columns, [never a row of the table](../privacy.md#when-you-use-an-ai).
- **A guess is marked as one**, and you look at it before anything runs. When two columns could be meant, you choose.

## 0.9.38: cards, and fields that suggest names

- **A card can be clicked on.** CRMs and boards show a customer or a deal as a card. Shown once in the window ("Show me"), such a click is now a step, wherever on the
  card it was. If the card says what you searched for, the next run clicks on the card of the next one.
- **Fields that suggest names.** You type "Pri" and pick "Priya Nair". The flow now asks for one value, the whole name, and picks it from the list again.
- **What the site filled in is not yours.** A field that had a value already and was only passed is not part of the flow any more.

## 0.9.37: clicks in any order

- **Mixed clicks are taken apart.** An assistant does not always finish one field before the next. It may press a digit, click "+1 year" ten times, and press the next digit. The flow still
  gets one step for the year and one for the number. If anything else was clicked in between, the order stays as it was.
- **A short list of steps.** When a flow cannot be saved yet, the assistant gets the steps with their numbers, and the same click many times is one line. It can leave out what went
  wrong on the way without guessing.

## 0.9.36: values that a page takes with clicks

- **Click until it is there.** A calendar arrow or a plus button is clicked as often as the value needs, not as often as the first time. An assistant that clicked "Next month"
  three times to get to April saves one step: click until the page says the month that you give. If the page never says it, the run stops and tells you what it says instead.
- **Keys on the page.** A number that is put in on a number pad of the page is an input like any other, also when the keys change their places after every press. Spaces and
  dashes in the number are left out.
- **A button that does not hold still.** The last button of a flow gets as much time as any other step, as long as it is on the page. Until now a flow gave up on it after three
  seconds and said that there was nothing to click.
- **It asks before it tries again.** When a job reads something and the page also sent something, your assistant is asked whether that changed anything on the site. An order
  with an order number is not sent a second time.
- **Names in an answer.** `{name}` in the answer finds the input "Full name". A name that could mean two things, or nothing, is told before the flow is saved.

## 0.9.35: a flow is tried without sending anything twice

- **What the page sends decides.** A new flow is run again before it is kept, to see that it works. Whether it changes something was told by the words of its button, so
  "Return gift" looked like reading. Now nightskill looks at what the page sends: the moment a flow would send something, that request is held back, nothing reaches the site,
  and the flow is marked as one that changes something.
- **The same in the app, in "Say it" and for your assistant.** A form that you teach once is sent once.
- **A table finds its columns.** The column "Amount" now goes to the field "Amount (USD)" by itself. When two could be meant, you choose.

## 0.9.34: a flow that looks something up works for the next value, too

- **Tried with a second value.** When your assistant or "Say it" saves a flow that reads something, it is run with another value as well, such as another city. When the
  answer is not found there, nightskill looks for words that are on both pages. If there are none, nothing is kept, and it says why.
- **"Say it" ends with a flow.** When the answer was found but no flow was saved, it is asked for once more.
- **A clear word when the browser part is missing.** `nightskill run JOB --from FILE` says what to install before the first row begins.

## 0.9.33: the record that was saved is the one you typed

- **The site has to name what was typed.** A job that saves something ends with the site's own words, such as "The customer Owen Weber was added". In every run they
  have to name the input of that run. When the site names something else, the run ends as "unsure", with both names, and is not done again. No model is
  asked. Jobs that you have already learn it in their next run with a new value. [How it works](../jobs.md#without-a-lesson-what-your-agent-does-in-its-browser)
- **A field that does not notice its text gets it key by key.** When an editor stays empty, or its button stays grey, the text is typed like a person does it, and
  the job remembers that.

## 0.9.32: watch with verbose on

- **`nightskill watch` works with every setting of Claude Code.** With `verbose` turned on in Claude Code, the answer comes as a list of messages. It is read
  now, for learning a job and for helping with a step that changed.

## 0.9.31: see a job travel as a link

<video class="ns-video" src="../../videos/share.mp4" poster="../../videos/posters/share.jpg" controls muted loop playsinline preload="none"
       aria-label="Claude Code looks up a forecast once, the job becomes a link, and a second install without Claude and without a key runs it for other cities"></video>

- **A video of the whole way**: Claude Code does a job once, `nightskill job share` makes a link of it, and a clean install without Claude and without
  a key runs it. It is on the [page about sharing](../share.md) and in the README. The program is the same as 0.9.30.

## 0.9.30: send a job as a link

```bash
nightskill job share city-forecast             # a link. The job is in the link itself, nothing is uploaded
nightskill run LINK city="Austin, TX"          # on any computer: no Claude, no API key, no model
```

- **What Claude did once, others run with one command.** They see what the job opens, does and needs, say yes once, and after
  that its name is enough. The forecast above took 5.3 seconds, the first run from the link.
- **The link opens in a browser too.** The [page](../share.md) shows the same, with the command to copy. The job is in the part of
  the address that a browser does not send to a server. Three jobs to try are there.
- **Your logins are never in a link**, and the values you used are not in a job that sends or saves something.
- **A stranger's job gets little.** It runs in a window where you are signed in nowhere. A login is typed at its own site only,
  and a password only into a password field. No agent is offered the job.

## 0.9.29: the demo starts, also when GitHub is busy

- **A second place for the tools of the hub.** `nightskill demo` and `nightskill install` download an app from GitHub. When
  that is busy, the files come from this site, and only when their checksums are the ones in the hub's list.
- **It waits when it has to**, up to half a minute, and says so. No internet is still said at once.

## 0.9.28: read-only means read-only

- **`nightskill policy APP --mode read-only` knows what reads.** It goes by the tool's name and by each of its steps. In
  HomeBank all 13 lists and reports run now, and `homebank_add_transaction` does not. In the demo CRM the five searches and
  lists run, and the four tools that change something do not.
- **When in doubt, a tool does not run in this mode.** A button that stores something, a ticked box, a filled in field or a
  key such as ctrl+z counts as a change, whatever the tool is called.
- **Your agents see the same.** The marks are the `readOnlyHint` that Claude Code and other clients get.
- **Apps that you learned before** get the new marks with the update, without learning them again
  ([Safety](../safety.md)).

## 0.9.27: a step that does not work costs one look

- **A page that is different.** A news window or a cookie banner is in front, or a field has another name. The command has a small model look at the page once, for
  that one step, and goes on. In a CRM that cost $0.0004.
- **Then it is $0 again.** What helped is kept in the command. The next run took 1.9 seconds, with no model.
- **It never sends.** The model points at what to close or at the field that is meant. It types nothing, and a button that saves, orders or pays is not pressed on
  its word. After something was sent it is not asked at all.
- **In a table and in your own words, too.** One row pays for it, the others do not. `--no-model` turns it off.
- [How it works](../jobs.md#without-a-lesson-what-your-agent-does-in-its-browser).

## 0.9.26: say it, or give it a list

<video class="ns-video" src="../../videos/words.mp4" poster="../../videos/posters/words.jpg" controls muted loop playsinline preload="none"
       aria-label="Real runs: Claude Code orders three products in a demo web shop once, in 23 seconds for $0.009; nightskill reads the steps in the background and turns them into a command that takes a list; the command orders the five products of input.csv in 2 seconds with no model; the same shop with a plain sentence takes nightskill 7 seconds and $0.0004, and Claude Code 24 seconds and $0.0085"></video>

- **In your own words.** `nightskill run "order what we still need from input.csv for Ada Park, zip 80202"`. A small model reads the sentence and the file and fills
  in the inputs, once. The command does the clicking. In a demo shop that took 7 seconds and $0.0004; Claude Code took 24 seconds and $0.0085 for the same request.
- **It can work for the inputs.** It reads CSV, Excel and text files, runs Python or a shell command to filter and count, and does a job for each row of a
  table. `--no-code` leaves the code out.
- **The command for next time.** After each request it prints the same as a command that needs no model.
- **Lists.** Claude ordered three products once, and the command takes any number: `products=@input.csv:Item`. No model, $0.
- [How it works, and the numbers](../jobs.md#in-your-own-words).

## 0.9.25: it learns what worked, on the shortest way

- **Only what was done.** When Claude could not finish a job in its browser, `nightskill watch` learns nothing from it. When you write
  "no, that was wrong" next, the command is taken back.
- **No detours.** Wrong pages, looks at something else and things put into the cart and taken out again are left out of the command. In
  one order 22 steps became 12.
- **A command knows whether it worked.** One that orders, sends or saves waits for the site's own words that it is done, and otherwise
  stops and tells what the site says, such as "Customer with this Email already exists."
- **Whole lists.** Every row of a forecast or a list of stories is read, also one that is worded in another way. When a run cannot read one,
  the answer says so.
- A run still asks no model: $0. [How it learns](../jobs.md#without-a-lesson-what-your-agent-does-in-its-browser).

## 0.9.24: Claude does it once, then it is a command

<video class="ns-video" src="../../videos/watch.mp4" poster="../../videos/posters/watch.jpg" controls muted loop playsinline preload="none"
       aria-label="Real runs, shown 3x faster: Claude Code with Haiku 5.5 orders one backpack in a demo web shop, in 22 seconds for $0.011; nightskill was watching and writes a command from it; the command places a list of 30 other orders in 23 seconds, with no model"></video>

- **No lesson any more.** `nightskill watch --connect claude`, once. What Claude Code then does in its browser becomes a command by itself, and a
  tool that Claude can call the next time. In seven web jobs the command was right in 42 of 42 runs on new data, and 3.5 to 11 times as fast as Claude's first
  run ([the numbers, and how it learns](../jobs.md#without-a-lesson-what-your-agent-does-in-its-browser)).
- **No API key needed.** Without one, your own `claude` command reads the session, once for each job.
- **A whole table.** `nightskill run JOB --from orders.csv` does such a job for each row, with a progress bar. `--show-browser` lets you watch.

## 0.9.23: text stays as written

- **Office apps keep the text of an agent as it is.** " - ", straight quotes, "1/2" and a small first letter arrive in
  LibreOffice Calc, Writer and Impress the way they were written. This is set in nightskill's own desktop; your settings stay yours.
- **Java apps get the newer accessibility library.** `nightskill learn` and `nightskill doctor --fix` offer version 0.44 of
  `libatk-wrapper-java`, which keeps OpenRocket open through long series of simulations.
- **"Select all" works on any list.** A tool that was shown on one row and then pressed ctrl+a starts from the first row when the
  list holds other names.

## 0.9.22: five more jobs

We let an agent do [five different jobs](../jobs.md#five-jobs) in six apps, saved each, changed the data and ran it again.

- **Names and texts follow the data, too.** "Product: C manual" on the slide of an order is read again at each run, like the
  numbers before.
- **Changes in an app that are not saved stay.** A job that only reads there goes on with them; another one asks first, with
  `--keep-open` and `--fresh` as the answers.
- **Saving a file a second time.** An export is done once the file is written, also when the app has nothing left to ask, and
  "Save anyway?" is answered when the open document is the file that the call names.
- **An agent hears that a page or a drawing changed** when no text in the window says so.
- **Teach a tool again.** `nightskill teach APP "TASK" --name TOOL --replace` puts a new lesson in the place of a tool, once
  it passed its tests.
- **Desktop apps after `uv tool install`.** When nightskill runs on another Python than the system's, it says so with the command
  that puts it right.

## 0.9.21: a job prints its answer

- `nightskill run NAME` prints what the job looked up also when an older nightskill learned the app, as in `nightskill demo`.
  0.9.20 made the calls and did not show the answer.

## 0.9.20: the first five minutes

We followed the README on a clean computer and fixed what got in the way.

- **`nightskill job save` works after the demo** and with every app that an older nightskill learned. Before, it said that no tool
  was called.
- **A saved job runs from any folder**, and a job that looks something up prints what it found.
- **`nightskill demo`** downloads one browser and not two (210 MB, it was 340), checks that the browser starts before it says
  "Ready", and has a command to try a tool without an agent.
- **Install with `uv tool install "nightskill[lite]"`**: newer Linux distributions and Homebrew refuse a plain `pip install`.
- Lite mode starts for the second user of a computer too.

## 0.9.19: a steadier download

- `nightskill install` and `nightskill demo` wait and ask again when GitHub answers that it is busy, and write an app only when
  all of its files are here. Before, a download that broke off left half an app.

## 0.9.18: one command, no model

- **`nightskill job save NAME`** makes one command of what your agent just did with the learned tools, in one app or across
  several, and `nightskill run NAME` does it again with no model. It is not a replay of old text: what was read is read again, and
  the table, the range of the chart and the total are made again from it. An idea of a reader on Reddit.
  [One command, no model](../jobs.md)
- On video: OpenClaw makes a report in two apps for $0.007, then the command makes it on new data for $0.

## 0.9.17: three apps on video

- **OBS Studio, Inkscape and Audacity, one message each**: [three recorded runs](../examples.md#one-message-each-obs-studio-inkscape-audacity)
  of Claude Haiku 5.5 with the tools from the hub, in 21 to 46 seconds and for $0.001 to $0.002.
- **`nightskill hub publish` opens no empty pull request.** When the hub already has every tool as it is under your name, it says
  so and stops.

## 0.9.16: teach reaches more of a desktop app

- **OBS Studio (5 tools) and Audacity (4) are new in the hub**, and Inkscape can set the size of the page and the opacity of the
  objects (10 now).
- **Controls that were invisible before.** The menu that opens from a button in Qt apps (OBS), two buttons with the same name in
  two panels (now "Add" and "Add (Sources)"), and a field whose label sits in a box of its own (Inkscape's opacity).
- **`teach` proves what an app only draws**, such as a sound wave, by comparing the picture before and after. The tool then
  tells the agent that the picture changed.
- **A settings window without an OK button** counts as done when its values are set, and is closed.
- **A window whose title changes is the same window.** Before, a lesson that switched to another project closed the app at its
  end, and the settings it left behind made the test fail.
- **A check box is left as it was shown.** An app may remember it (OBS does), and the next call would have clicked it back.
- **A tool that saves a PDF says how many pages it has.** "I wanted one page" is now something the agent can check.
- **`nightskill hub` never cuts a date in half.**
- [The same message in OpenClaw with and without nightskill](../examples.md#one-message-two-apps-openclaw), three runs each:
  $0.005 instead of $0.055, and 1:28 instead of 2:09 minutes.

## 0.9.15: OpenClaw, stronger office apps and a report on Telegram

- **OpenClaw is an agent like the others.** `nightskill install homebank --agent openclaw` gives it the tools of an app: one skill
  for the whole app and its MCP server. `--connect openclaw`, `--agent all`, `doctor` and the control room know it too
  ([OpenClaw](../coding-agents.md#openclaw)).
- **Two desktop apps at the same time.** Each gets a private desktop of its own. Before, opening the second one closed the first.
  [One message in OpenClaw](../examples.md#one-message-two-apps-openclaw) read the spending in HomeBank and made a chart and a PDF
  in LibreOffice Calc, for $0.006.
- **More tools in the hub.** LibreOffice Calc has 13 (tables, charts, formulas, sort, filter, PDF and CSV), HomeBank 14, and
  Inkscape (8) and LibreOffice Impress (6) are new. `nightskill hub` shows the day each app was last verified.
- **`teach` works in spreadsheets, slides and file dialogs.** It types a table into cells, chooses a range, fills the boxes
  of a slide, and answers the question an app asks before it replaces a file.
- **Telegram** next to Slack and WhatsApp, with no public address and no open port, and `--notify telegram` for `learn`, `heal` and
  `schedule`: a report when the run ends. A scheduled heal writes only when something broke or was repaired
  ([Chat](../chat.md)). Tested against a local copy of the Bot API, not yet with a real bot.
- **`nightskill export APP --as clawhub`** writes a skill for ClawHub, the skill registry of OpenClaw. It publishes nothing
  ([Export](../export.md#for-clawhub)).

## 0.9.14: a whole table, one row after the other

- **`nightskill run TOOL --from bank.csv`** calls a learned tool once for each row of a CSV or Excel file. No model is asked,
  so 100 rows cost nothing. A progress bar shows how far it is and how long it still takes ([Tables](../tables.md)).
- **No row is entered twice**, also after Ctrl-C, a crash or a power cut: the same command goes on where it stopped. A row that
  was interrupted halfway is "unsure" and waits for you.
- **`nightskill ui`** opens the control room on its own. Its new Tools page runs a tool once or for a table, with the same
  progress bar, and installs an app into Claude Code, Codex, Cursor, Gemini CLI or GitHub Copilot CLI with one button.
- **Desktop forms: suggestions no longer take the next click.** A list that opens under a field while it is typed in took the click
  on the next field or on the last button. The entry was never added, and the tool said it was done. The list is closed first now.
- **Faster**: web tools do not pause after a page that is quiet already, and a desktop window that was only read is closed at once
  from the second call on.

Tried with 100 expenses in HomeBank: all 100 are in the file HomeBank saved, each once, in 15 minutes and 22 seconds.

## 0.9.13: a "What's new" window no longer stops a tool

- **An announcement over the page is closed**, with its Close, Not now or X, or with the only button it has (OK, Continue).
  Then the step goes on. Before, the click waited 4 seconds and the tool gave up.
- **A loading screen is waited for**, up to 15 seconds, and the hint a message field draws over itself is no obstacle.
- **A popup that wants something is left alone**: a question, an error, terms to accept, a form. The error now says what the
  popup says and which buttons it has, not "Timeout 4000ms exceeded".

Reported from a messenger where a message was not sent. Tried on our own copy of such a page, not on the site itself.

## 0.9.12: ask from Slack or WhatsApp, and no more approvals

- **The learned tools work from a chat.** Write "tell Ada the offer is ready" to the bot of `nightskill chat serve`. A small
  model picks the tool and its arguments, says which call it makes, and answers in your language
  ([Slack and WhatsApp](../chat.md#in-your-own-words)). `run TOOL NAME=VALUE` calls one without a model.
- **`learn` in the chat needs no Docker.** Without the nightskill API it runs as `learn --lite` on the same computer, and may name
  one task: `learn todo 0.3 add a task`. `runs`, `status` and `heal` follow.
- **An answer that does not arrive is no longer silent.** Slack refuses a message with a "200 OK". The log now says why, and
  what to do, and the tokens are checked when the server starts.
- **`nightskill approve`, `deny` and `approvals` are gone.** You asked for it, so the tool runs. The modes that asked first
  (`ask-outward`, `ask-destructive`, `ask-writes`) are gone too. If you had set one, what it held back stays off until you say
  `nightskill policy APP --mode allow`. `--mode read-only` and `--deny TOOL` still hold tools back ([Safety](../safety.md)).

Tried with signed messages and a stand-in for Slack and Meta, not with a real workspace or number: an app was learned from
the chat for $0.04 with Claude Haiku 5.5 alone, then used in Turkish and English, with 304 learned tools to choose from.

## 0.9.11: a saved login is enough

- **`nightskill credentials set URL` now serves `teach` and the tools too**, not only `learn`. The lesson logs in by
  itself, and a tool logs in again when the site has ended its session. A refused login is sent once.
- **The login may sit behind a "Log in" link or button**, in a dialog, in web components, with a slow answer or with a
  code in a picture.
- **A taught tool begins where its lesson began.** After a post the site opens another page, and the second call in the
  same session did not find the form.

Tried on a small forum of our own with all of that in its login, not on a public site: one lesson with nobody there, then
the tool four times, with the session ended by the server before two of them.

## 0.9.10: CAPTCHAs in teach and in the tools

- **The solver of `learn` works in `teach` too**, and in the tools that `teach` and `learn` saved. What it does not get
  through twice in a row is left to you: the lesson waits, a tool has your agent ask you. The settings are the same
  ([CAPTCHAs](../web-apps.md#captchas)): `NIGHTSKILL_CAPTCHA_SOLVER=off` turns it off. Some sites forbid automated use of an account: their rules are yours to follow.
- **CAPTCHAs are read by the small model.** Claude Haiku 5.5 read 19 of 20 pictures of the CAPTCHA lab right, for about
  $0.0001 each. It was Claude Sonnet before.

## 0.9.8: files, sign-ins and web components

- **Files.** `teach` can give a file to a website: "Post /home/ada/tour.mp4 to show and tell, titled My tour". The tool
  takes the path, the title and the place as arguments, and waits until the site has the file before it presses Post.
  Only a file that the task names is uploaded, never one in a hidden folder.
- **Your own account.** `nightskill teach URL "TASK" --account` opens a window where you sign in once. The lesson and the
  tool then work there as you. `nightskill login URL --headed` does the same now on sites whose first page has no login
  form; it used to close at once.
- **A site that asks for a person gets one.** At "Prove your humanity" the lesson pauses, tells you, and goes on when you
  have done it in the window. A tool stops there and has your agent ask you, instead of failing with "element not found".
- **Web components.** Many sites keep their buttons and fields inside components (open shadow roots). nightskill did not
  see those at all. Now it does, in `learn` as well as in `teach`.
- **A button that sends is pressed when the task asks for it.** "Send Ada the picture" may press Send. "Add a task called
  Buy milk" still does not press Buy.

## 0.9.7: a delete is learned every time

- **"Delete a task" no longer depends on how sure the model feels.** Such a tool is never tested, so it ships when nightskill
  saw every control it uses. That check gave up when the tool searched with Return or opened a page first, and a low number
  from the model then dropped the tool. Now it counts these steps too. A button nobody saw is still refused.
- **A delete that worked says so.** A tool that searched for the item first answered that a message "does not look sent". Now it
  returns what the app shows after the delete.

## 0.9.6: your items stay as they were

- **"Mark as done" is learned without a trace.** Learning it ticked some of the tasks on your site, and they stayed ticked. Now
  nightskill notes how each check box was before its first click, and puts it back after each part of the learning and each
  round of tests. One it could not put back is named at the end of the run.
- **No example is added for it.** It learns on a task that is there. Only a site without any check box gets one, which is
  deleted afterwards.
- **What the tests add is always found again.** Its name starts with "nightskill" also when the model forgot that, so the
  cleanup deletes it ([Safety](../safety.md#while-it-learns)).

## 0.9.5: reading without opening the page

- **Lists are read from the site's own data.** A page that lists something usually asks its server for it, as JSON. nightskill
  now notices that request while it checks a reading tool, and the tool makes it directly from then on. On crates.io a search
  went from 2.5 seconds or more to 0.6, with ten whole results where four cut ones came back before. No model is needed. When the site
  changes, the tool reads the page as before ([how it is found, and what is refused](../outputs.md#reading-a-site-without-opening-it)).
- **Nothing is added to be deleted.** Asked to learn "delete a task", nightskill used to add an example to an empty site or a test
  site. Now a test account is treated as your own: it learns on what is there, up to the button, and adds nothing.
- **"Mark as done" leaves it done.** Called twice, such a tool took the tick away again. This also holds for tools you
  learned before.
- **Searches are tried with a word that is on the screen**, not with "Test", which finds nothing. The same search is not
  repeated without end.

## 0.9.4: you ask, it does

- **No second question.** Up to 0.9.3 a tool that sends or deletes waited for `nightskill approve`, though you had just asked
  for it. Now it runs, and when the app asks "Delete this task?", it answers yes. Apps you learned before change too.
  `nightskill policy APP --mode ask-destructive` brings the old behaviour back ([Safety](../safety.md)).
- **Learning still sends nothing.** A message, a post or an order is learned up to its last control, which is never pressed.
  Its tool is not tested, and says so.
- **It learns a delete without pressing it.** Asked to learn "delete a task" on a website, nightskill stops at the button and
  notes whose row it is in. When you use the tool, it presses the button and answers what the app asks: a plain yes or no by
  itself, anything else ("Type DELETE to go on") with a small model, when a key is there. Then it looks whether the item is gone.
- **It cleans up.** Examples it added to a site for other tasks are deleted after the tests, and what is left is named.
- **`learn -t` runs on Claude Haiku 5.5 alone.** The tools for the tasks you name are written by the small model too. On a
  CRM, a to-do list and a messenger every task became a tool, for $0.02 to $0.08 a run
  ([the numbers](../models.md)). When a whole app is learned, Claude Sonnet 5.5 still writes the tools.
- **No task is dropped quietly.** When the tool for a task you named fails, it is written once more, and what is still
  missing is named at the end of the run and in `report.md`.
- **A tool that makes the item it works on is right.** "Add a task and mark it as done" was refused, because the task it
  marks did not exist before.
