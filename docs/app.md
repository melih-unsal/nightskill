---
title: The nightskill app
description: "Show a boring job in the browser once. The app keeps it as a flow you can see, and does it again without AI: once, for a whole table, or every morning."
---

# The app

The app is nightskill for people who never open a terminal. It learns a job in the browser from one time: you do it, your
assistant does it, or you say it. It keeps the job as a flow of cards, and does it
again as often as you like, without AI.

![The first page of the app with three flows](screenshots/app-home.png)

## See it work

From the download to a finished list, in a video of 41 seconds: say which website, do one deal by hand, drop in the sheet. The app does the other 28 in about 2 minutes, without AI,
and opens each one again to compare it with the sheet.

<video class="ns-video" src="../videos/nightskill-app.mp4" poster="../videos/posters/nightskill-app.jpg" controls muted loop playsinline preload="none"
       aria-label="A real run of the app from the start: get the app, say which website, hand over one deal in a CRM by hand while the app looks on; the steps become a flow of cards; a sheet is dropped in, and the app does the other 28 deals in about 2 minutes without AI and opens each one again to compare it with the sheet"></video>

A real run in a CRM (Odoo Community) with made-up deals, sped up where it says so.

The same job with a clock on it. A salesperson leaves the team, and 30 open deals need a new owner, a date and a next step. One deal is done by hand, 11 clicks and 5 fields, while the app looks on.
Then it does the other 29 from a sheet in 73 seconds, without AI. All 30 were right in the CRM's own database afterwards.

<video class="ns-video" src="../videos/deals.mp4" poster="../videos/posters/deals.jpg" controls muted loop playsinline preload="none"
       aria-label="A real run of the app in Odoo, a CRM: one deal is handed over by hand, with a new salesperson, a date and a next step, and the app keeps the steps as a flow of cards; then the app does the same for the other 29 deals of a sheet in 73 seconds without AI"></video>

A real run in a CRM (Odoo Community) with made-up deals, sped up where it says so.

41 expense receipts: Claude submits the first one for $0.0013 and asks before it sends it. The app keeps the steps and submits the other 40 from a table in 12 seconds, without AI.

<video class="ns-video" src="../videos/receipts.mp4" poster="../videos/posters/receipts.jpg" controls muted loop playsinline preload="none"
       aria-label="A real run of the app: Claude submits one expense receipt, asks before it sends it, and the app keeps the steps as a flow of cards; then the app submits the other 40 receipts of a table in 12 seconds without AI"></video>

A real run on a demo expense page with made-up receipts. The waiting is cut out, and some parts are sped up, as the badge says.

## Get it

| Your computer | Download |
| --- | --- |
| Windows | [nightskill for Windows](https://github.com/melih-unsal/nightskill/releases/download/app-v1.0.32/nightskill-1.0.32-win-x64.exe) |
| Mac with an Apple chip (M1 or newer) | [nightskill for Apple chips](https://github.com/melih-unsal/nightskill/releases/download/app-v1.0.32/nightskill-1.0.32-mac-arm64.dmg) |
| Mac with an Intel chip | [nightskill for Intel](https://github.com/melih-unsal/nightskill/releases/download/app-v1.0.32/nightskill-1.0.32-mac-x64.dmg) |
| Ubuntu | [nightskill for Ubuntu](https://github.com/melih-unsal/nightskill/releases/download/app-v1.0.32/nightskill-1.0.32-linux-amd64.deb) |
| Another Linux | [nightskill as an AppImage](https://github.com/melih-unsal/nightskill/releases/download/app-v1.0.32/nightskill-1.0.32-linux-x86_64.AppImage) |

It needs Chrome or Edge, which most computers have. This first version is not signed by Microsoft or Apple yet, so the computer asks once if you trust it:

- **Windows:** choose "More info", then "Run anyway".
- **Mac:** open it once and close the message. Then go to System Settings, Privacy & Security, scroll down and choose "Open Anyway".
- **Ubuntu:** open the file and choose "Install". If nothing opens, type this in a terminal:
  `cp ~/Downloads/nightskill-1.0.32-linux-amd64.deb /tmp && sudo apt install /tmp/nightskill-1.0.32-linux-amd64.deb`

[All files and their checksums](https://github.com/melih-unsal/nightskill/releases/tag/app-v1.0.32)

## New versions

When there is a new version, the app says so at the top of its page. Click **Update**: it gets the new version, waits until no flow is running, closes and opens
again. Your flows, logins and settings stay as they are. Ubuntu asks for your password. In Settings, "Look for a new version" looks right away.

Versions before 1.0.6 do not have this button yet. Download the new one above and install it over the old one. An app from the Microsoft Store gets new versions
from the Store.

## Three ways to teach

| | What you do | What it needs |
| --- | --- | --- |
| **Show me** | A browser opens. You do the job once, and the app watches. | nothing |
| **Let your assistant do it** | Claude, Codex, Cursor, OpenClaw or another assistant does it once with the app's browser. | the assistant you already have |
| **Say it** | You write what you want in a sentence. | your own key from Anthropic, OpenAI or Google |

After "Show me", the app asks **What will be different next time?** Everything that you typed is on the list. Leave on what changes, such as the name, and switch off what
stays the same. **New flow** also has a practice page with a made-up customer list, for a first try where nothing can go wrong. Has somebody sent you the link of a flow?
Choose **Open a link**, paste it, look at the steps and keep it.

For "Say it", write one job on one website, with real values, and what will be different next time. For example: *On www.selenium.dev/selenium/web/web-form.html write Ada Park
into the text input, choose Two in the dropdown and submit the form. I do this every day with other names.* That page is a public form for trying things out.

When your assistant or "Say it" teaches a job that looks something up, it is tried with a second value, such as another city, before it is kept. If the answer has no fixed place on the page, the app says so and keeps nothing.

Some pages take a value with clicks: a calendar arrow, a plus button, or a number pad on the page. When your assistant or "Say it" teaches such a job, the flow knows what
the clicks were for. The next time it clicks until the new value is there, and presses the keys of the new number.

After that no run needs an AI. A flow does the same steps every time.

## What you can do with a flow

![A flow while it runs: each card gets a check when it is done](screenshots/app-flow.png)

- **Run it once** and type the new values. **Fill in the rest as last time** saves typing what stays the same. An answer can be copied with one click.
- **Run it for a table.** Drop a CSV or Excel file. Each row is one run, and the result file says how each row went.
  [How it knows which column is which](#which-column-goes-where)
- **Run it by itself**, at the time and on the days that you choose, while the computer is on. With a table it does only the rows that are new, so add rows to the file and save
  it under the same name. The first page says when each flow runs next.
- **Change it.** Click a card to change what it types, make a value one that you are asked for, or take the card out.
- **Let it repair itself.** See below.
- **Share it** as a link. The link has the steps and never your logins or your values. [More about links](share.md)

## When the site can do it itself

Some sites import a file, or change many rows at once: a CRM often gives 30 deals a new owner in two clicks. Where you have that, use it, it is quicker. The app is for what is
left: sites without an import, a user account that is not allowed to import, or a job that goes over several pages for each row.

## Which column goes where

Each value that you typed while you showed the job is a field of the flow, named as the site names it. For a table the app looks for the column of each field:

1. **The same name.** "due date" is "Due Date", and "Amount (USD)" is "Amount".
2. **What you chose the last time.** Ran a table with "Deal" for "Search"? The next table of this flow gets the same.
3. **A guess from the values.** You typed "Priya Nair", and one column has that name in it. Or you typed a date, and there is one column of dates.
4. **A guess from the names, with your AI key.** Only when you saved a key in the app and a field is still open. A small model gets the names of the fields and columns and
   what kind of value is in them, never a row of your table. It costs a small part of a cent.

A guess is marked, so that you can look at it before anything runs. When two columns could be meant, the app leaves the choice to you. For a field you can also choose
**The same text for all rows** and type it once. **Try the first row** does just one, to see that it is right.

- **A name in two columns.** Your table has "First Name" and "Last Name", and the site one field for both? The app offers "First Name + Last Name".
- **Any table.** A CSV may come from any Excel, with commas or semicolons, and a title above the table is passed over.
- **Empty cells.** The app says before the run which columns have some, and you choose whether these rows are run with the field left empty.
- **Rows that did not work.** The result file says why. Correct them there and drop the result file in: the rows that are done are not done again.

## Two lists: what belongs together

Often the new values are in one list, and what they belong to is in another: new prices from a supplier and the products of your shop, tracking numbers and
orders, hours and people, payments and invoices. Teach the app once how to enter one of them on the site. Then press **Two lists? Match them first** under
**Table**, and give it both lists, as CSV or Excel:

- **What you want to enter:** the list with the new values.
- **Where it belongs:** the list that you exported from your program or your site.

![Rows that a person looks at, in groups: which product it is, and whether a new price is right. Each button says what becomes of the price](screenshots/app-match.png)

The app finds the columns that both lists share, by their names and by what is in them. You can change them under **Columns that say the same**. Then it goes through the rows:

- **Sure:** a number, an email, a phone number or a whole name is the same, only one row has it, and nothing else speaks against it. `CHOAK001` is also `CH-OAK-001`, and "Park, Ada" is also "Ada Park". You can open the list and take some out.
- **Please look at these:** the number is of one row and the name of another, two rows fit, or a name is almost the same. You see what fits and click on the right one, or leave the row out.

The rows that wait are in groups, because each needs something else from you: **Which one is it?**, **Is the new value right?**, **Is it in already?** and **Not in the second list**.
When both lists have a price, each choice says what becomes of it, such as "New price: 297.00 becomes 3086.20 (+939.1%)".

**A big change.** A row can be the right one and its price wrong: a comma in the wrong place, or the price of a whole pack. From 40% more or less, the app asks you first. You can
change the number, or switch it off, under **Ask me about a big change of**. Prices and amounts are looked at by themselves. A stock or the hours go up and down, so there you switch it on.

It makes a normal table of it. You see it, try the first row, and run the rest. What was there before, such as the old price, is in the table under the name of
its file, and the app never chooses it for a field by itself. A row that this flow entered is left out when next week's list has it too, unless you switch on **Enter them once more**. One that
was being entered when the computer went off is asked about.

**Names you chose.** When you choose once who "M. Holm" is, the app knows it the next time that this list comes. It counts for lists with the same file name but for the
date in it, such as `Acme prices December.csv` and `Acme prices January.csv`, and for the same column. In the list of another supplier the app shows you that choice and asks, because
the same words can mean another thing there. Under **Sure**, each such row says which choice it comes from: the day, the file and the row. **Forget this name** takes it back. If you choose
somebody else for the same name in the same list later, it can mean both, and you are asked each time. Give the lists of two suppliers different file names. What you chose before version 1.0.23 counts for every list until you forget it, and so does who paid for whom
among payments.

Both lists stay on your computer, and no AI sees them. Sure is not always right: when a list has the number of another row, and nothing else in it says so, nobody can tell.

### The same two lists each day

Match the lists once and make the table. Then open **Schedule** and choose the time and the days. At that time the app reads both files again, enters the rows
that are new and sure, and leaves the others to you:

- **Rows that wait for you** stands on the flow, and the computer shows a message when there are new ones. **Look at them** opens the two lists where a person has to choose. **Leave them out** and the app does not ask about these rows again.
- **It stops when a list looks strange.** When more than 20% of the new rows do not fit, and at least 5 of them, nothing of the list goes in, not even the rows that are sure: maybe a column moved, or the prices are for a whole pack. You see how many rows it was. Look at them and make the table yourself, leave them out, or save a better list: then the app goes on by itself. Rows that your second list does not have do not count for this.
- **Three rows are enough when they changed by the same factor.** When at least 3 new rows are about 12 times as high as now, or half as much, the list stops too, however short it is, and the app says the factor. It looks at changes from 40% more or less. If every price goes up by 8%, because the currency is another one or because it all got more expensive, the app cannot tell the two apart. Compare one price yourself before the first run of a list from somebody new.
- When nobody looks for two days, the computer says it again, and then every two days. The flow shows since when the first row waits.
- Save the new lists under the same names in the same folder. A file that is not there, or that has lost a column, is told as a run that did not work.
- What went in before does not go in again, also when a column that the flow does not use, such as a status, has changed. A price that changed goes in. Rows that you took out stay out.
- What this app did not enter itself, it does not know. If you also enter some rows by hand, take them out of the list.

![Four rows of a price list wait for a person after the app entered the others by itself](screenshots/app-waiting.png)

In this run the first list had 12 prices. It grew to 42 lines, and at 08:14 the app entered 27 new prices by itself in 110 seconds and asked about 3. One of these had the number of another
desk and took one click, and two are not in the shop. All 40 prices were compared with the database, and all are right. It is real, in Odoo Community with a made-up company, cut, and sped up
where it says so.

<video class="ns-video" src="../videos/two-lists-daily.mp4" poster="../videos/posters/two-lists-daily.jpg" controls muted loop playsinline preload="none"
       aria-label="A real run of the app in Odoo: a price is changed once by hand, two lists are matched, and the flow gets a time; the list grows from 12 to 42 lines, and at 08:14 the app enters 27 new prices by itself without AI; it asks about 3 rows, and one of them is right after one click"></video>

### Payments and open invoices

A payment can be only a part of an invoice, or for several. When the lists are from your bank and from your invoice program, the app sees that and uses rules
for it: two things have to agree, such as the number and the amount, or the name and the amount. An invoice never gets more than is open on it, and a payment for
several invoices becomes one row for each. The switch **These are payments for open invoices** turns these rules on and off. A payment that is more than an invoice, one in another currency, and a discount are left to you.

In this run 17 payments were sure and 18 took one click. Three stayed out, because nobody can tell from the lists. The app made the 36 entries in 109 seconds. It is real, in Odoo Community with a
made-up company, cut, and sped up where it says so.

<video class="ns-video" src="../videos/two-lists.mp4" poster="../videos/posters/two-lists.jpg" controls muted loop playsinline preload="none"
       aria-label="A real run of the app in Odoo: a list of bank payments and a list of open invoices are given to it; 17 payments are sure, 18 take one click, and 3 stay out; one payment was entered by hand to show the steps, and the app enters the other 36 in 109 seconds without AI and opens each one again to compare it"></video>

## Is it really saved?

A site can say "Saved" and lose a field. So after a flow saved something, nightskill opens the record again in a new tab, fresh from the site, and compares each value
with what was typed. A date, a number or a phone number may be written in another way. No AI is asked.

<video class="ns-video" src="../videos/saved.mp4" poster="../videos/posters/saved.jpg" controls muted loop playsinline preload="none"
       aria-label="A real run of the app in Odoo, a CRM that was made to lose one field: nightskill fills in a deal, opens it again in a new tab, compares it with what was typed and says that the summary is not there; then it does a sheet of 27 deals and lists the 3 that are not as typed"></video>

A real run in a CRM (Odoo Community) with made-up deals. For this test the CRM was made to lose the summary of some of them.

![Saved, but not as you typed it: the summary is not on the site](screenshots/app-reopened.png)

- **As typed:** the run says which fields were compared.
- **Something else:** the run ends as "not sure" and says what the site has. In a table the app lists those rows, the result file says why for each, and none is sent a second time.
- **Not found again:** some sites have no page for what was sent, such as a contact form. The app says that nothing was compared, and after two runs it stops looking.

Some differences only show after two good runs of the flow, when nightskill knows where each value is on the page. If the same text was on that page
before, for example in an older note, it counts as there. Does the site always change a value on purpose? Press
**That is fine, do not compare it**. The check takes about as long as opening one page. The switch **Open it again after saving and compare** turns it off for a flow.

### Rows nobody is sure about

An email or a payment that went out cannot be taken back. When something breaks after that, the row does not run again by
itself. The app lists these rows: look at the site, tick those that are not there, and only they run again.

## When a site changes

Sites give their buttons other names. nightskill sees that by itself: it says what is not there any more and what it seems to be called now, and asks whether
to repair the step. Say yes and it goes on where it stopped. If it is another button, click on that one in the picture of the page.

![The question: Send is not on the page any more, it looks like it is called Send request now](screenshots/app-repair.png)

Turn on **Repair by itself, without asking me**, in the question or in Settings, and it does not ask any more. It then tells you afterwards what it repaired,
and you can take it back. It still asks when it is not sure:

- two buttons could be meant, or none is alike
- the new name says something else, such as "Save and pay" instead of "Save"
- the step sends something, and the flow has no check that it worked

When a flow saves something and the site names what was saved, that has to be what you typed. If the site names something else, the app says "Not sure whether
it worked" and does not do it again, so you can look.

Sometimes every step works, but the page looks different and the answer is somewhere else on it, as with two towns in an encyclopedia. Then nightskill shows
the page with what it takes for the answer. Say yes, or click on the right text in the picture, and it remembers that place as well. If it has no guess, it
can look with your AI key. It always asks here: a wrong number looks like a right one. When the site itself
says that it found nothing, or what you asked for is not on the page, the app tells you that and changes nothing in the flow.

Nothing fits? **Do it again and let me watch** opens the browser, and you show the job once more. And when a run stops half way, it says whether something was
already changed on the site.

A step is only repaired before anything was sent, a password only goes into a password field, and none of these repairs needs an AI. The web app asks the same question
and has the same switch. The picture of the page stays on your computer.

## When you use Claude Code

The page Copilot turns on [nightskill for your coding agent](copilot.md), with nothing else to install: it learns from your sessions in the background, and the page shows how many tokens were not sent. The switch "A small model looks first" is for larger models: the small one of the same agent finds the place in your code before they begin. Not with Opus, where it is cheaper without.

## On the web and on your phone

Sign in with Google and your flows are in the web app, too. A run that you start there happens on your computer, so that computer has to be on and the app
open. Without an account the app does all the rest.

## What stays on your computer

Your passwords, your keys and your tables. [What goes where](privacy.md)
