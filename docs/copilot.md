---
description: nightskill works beside Claude Code, learns from its sessions and makes the next ones cheaper. What it changes, what it counts, and how it was measured.
---

# A copilot for Claude Code

```bash
uv tool install nightskill
nightskill copilot on
```

Use Claude Code as always, in the terminal, in VS Code or in the Claude app. nightskill reads the sessions that Claude Code keeps on your computer, and makes the next ones cheaper.

## What it does

Claude Code sends everything so far again with each step. So the bill has three parts: what goes with every step, how many steps there are, and what Claude writes. nightskill works on the first two, and on the price of the cache, with what your own sessions show:

- **It puts away what you never use.** Claude Code sends the descriptions of its tools with every step, also of those that you never used. After ten sessions nightskill takes the unused ones out of the request, and shortens skills that you never used to their name. It tries it first and keeps it only when less is sent. When you ask for something that needs such a tool, it is back before Claude reads your request, and stays.
- **It tells Claude what earlier sessions found out.** How the tests of this project run here, what does not work on this computer, where things are. A small model writes these notes from your sessions. A command gets in only when it ran without an error in a session, anything else only when two sessions show it.
- **It finds the place in the code first.** Claude Code spends its first steps on searching. nightskill compares the words of your request with every function and class of the project, without a model, and names the most likely places. With Sonnet, Opus or Fable, Haiku then reads on from there and names the lines that matter. Your larger model begins with the code of these places. What should change is its own decision: Haiku only says where to look. Haiku can only read and search, and you wait some seconds longer before the first answer. Switch it off with `nightskill copilot no-ahead`.
- **It keeps the cache for as long as you need it.** What was sent before is cheap as long as it is in the cache of Claude. Keeping it for an hour costs more to write than keeping
  it for five minutes, so an hour pays off only for those who often pause longer. Your sessions show which one you are, and nightskill sets `promptCacheTtl` to what
  would have cost less. With a Claude subscription Claude Code starts with an hour, with an API key with five minutes.
- **It makes one call of a job that comes back.** A release, one more example, a form on a website: [one command, no model](jobs.md).

It does not stand between Claude Code and its model, and it does not shorten what commands print. All of it is settings and hooks of Claude Code.

## What it saved

```bash
nightskill copilot        # in the terminal
nightskill copilot open   # the same as a page
```

The page shows the tokens of each day and session, what was not sent, the notes on your projects, and what was put away. A wrong note goes with one click and is not written again. The [VS Code extension](https://github.com/melih-unsal/nightskill/tree/main/vscode) shows it in the status bar, the [desktop app](app.md) has a page for it.

The number is counted, not estimated: the tokens that are no longer in a request, times the requests. The dollars next to it are the least it can be, as if all of these tokens had come from the cache. What the notes save is not in it, since nobody knows how a session would have gone without them.

## Off

```bash
nightskill copilot off
```

This takes back exactly what was added to `~/.claude/settings.json`. What you wrote there yourself is never touched.

## Your data

The sessions stay on your computer. For the notes, a small model (Haiku) reads the steps of your sessions through your own Claude login, or the model that you set up with `nightskill init`. The page shows what that cost. By default it is at most $0.25 a day.

When Haiku looks into a request first, that is a call of your own Claude Code too, with your login. It counts toward your usage like any other, and the page shows how often it did so and what it cost.

## Does it work? How it is measured

The rules were written down before the first result:

- The tasks are real bug fixes from public projects: the newest commits of each project that fix something in one to four files and bring a test that fails before and passes after. Claude Code gets the message of the commit as the request. The tests stay hidden and say whether it is done.
- nightskill was developed on other projects than those in the measurement.
- Each project has older fixes, done by Claude Code alone. nightskill learns from those sessions only. Then come four newer fixes. None of them is a repeat.
- Three sides do the same tasks: Claude Code as it comes, with all its tools; Claude Code with [RTK](https://github.com/rtk-ai/rtk), which shortens what commands print; and Claude Code with nightskill.
- It counts as a success when as many tasks are solved as by Claude Code alone, up to two fewer, and the billed cost is lower with a 95 percent range that does not reach zero.

Two measurements follow these rules. The first was done with Haiku, before nightskill looked for the place in the code. It was ended early, after 94 of its 180 runs, to make nightskill better. A fault in the set-up also kept the notes from reaching Claude in it, so it shows what putting tools away and the cache time do, and nothing else.

The second is done with Sonnet, on projects that were not in the first, with all parts on. Of 21 projects that were looked at, the nine with at least three older and two newer fixes are in it, each with its two newest, which makes 18 tasks. Claude Code alone and Claude Code with nightskill do each task once. RTK is in the first one only. What Haiku costs when it goes first is counted on the side of nightskill, and the cost is given twice: as billed, and as if both sides paid the same price for the cache. The same fault was found in the first two runs of nightskill here, before any result was looked at; they were thrown away and begun again. Both are reported, however they come out.
