---
title: The nightskill app
description: "Show a boring job in the browser once. The app keeps it as a flow you can see, and does it again without AI: once, for a whole table, or every morning."
---

# The app

The app is nightskill for people who never open a terminal. It learns a job in the browser from one time: you do it, your
assistant does it, or you say it. It keeps the job as a flow of cards, and does it
again as often as you like, without AI.

![The first page of the app with three flows](screenshots/app-home.png)

## Get it

| Your computer | Download |
| --- | --- |
| Windows | [nightskill for Windows](https://github.com/melih-unsal/nightskill/releases/download/app-v1.0.4/nightskill-1.0.4-win-x64.exe) |
| Mac with an Apple chip (M1 or newer) | [nightskill for Apple chips](https://github.com/melih-unsal/nightskill/releases/download/app-v1.0.4/nightskill-1.0.4-mac-arm64.dmg) |
| Mac with an Intel chip | [nightskill for Intel](https://github.com/melih-unsal/nightskill/releases/download/app-v1.0.4/nightskill-1.0.4-mac-x64.dmg) |
| Ubuntu | [nightskill for Ubuntu](https://github.com/melih-unsal/nightskill/releases/download/app-v1.0.4/nightskill-1.0.4-linux-amd64.deb) |
| Another Linux | [nightskill as an AppImage](https://github.com/melih-unsal/nightskill/releases/download/app-v1.0.4/nightskill-1.0.4-linux-x86_64.AppImage) |

It needs Chrome or Edge, which most computers have. This first version is not signed by Microsoft or Apple yet, so the computer asks once if you trust it:

- **Windows:** choose "More info", then "Run anyway".
- **Mac:** open it once and close the message. Then go to System Settings, Privacy & Security, scroll down and choose "Open Anyway".
- **Ubuntu:** open the file and choose "Install". If nothing opens, type this in a terminal:
  `cp ~/Downloads/nightskill-1.0.4-linux-amd64.deb /tmp && sudo apt install /tmp/nightskill-1.0.4-linux-amd64.deb`

[All files and their checksums](https://github.com/melih-unsal/nightskill/releases/tag/app-v1.0.4)

## Three ways to teach

| | What you do | What it needs |
| --- | --- | --- |
| **Show me** | A browser opens. You do the job once, and the app watches. | nothing |
| **Let your assistant do it** | Claude, Codex, Cursor, OpenClaw or another assistant does it once with the app's browser. | the assistant you already have |
| **Say it** | You write what you want in a sentence. | your own key from Anthropic, OpenAI or Google |

After that no run needs an AI. A flow does the same steps every time.

## What you can do with a flow

![A flow while it runs: each card gets a check when it is done](screenshots/app-flow.png)

- **Run it once** and type the new values.
- **Run it for a table.** Drop a CSV or Excel file. Each row is one run, and the result file says how each row went.
- **Run it by itself**, at the time and on the days that you choose, while the computer is on.
- **Change it.** Click a card to change what it types, make a value one that you are asked for, or take the card out.
- **Share it** as a link. The link has the steps and never your logins or your values. [More about links](share.md)

## On the web and on your phone

Sign in with Google and your flows are in the web app, too. A run that you start there happens on your computer, so that computer has to be on and the app
open. Without an account the app does all the rest.

## What stays on your computer

Your passwords, your keys and your tables. [What goes where](privacy.md)
