---
description: nightskill works beside Claude Code, Codex, Gemini CLI, Cursor and OpenClaw, learns from your sessions and makes the next ones cheaper. What it changes, what it counts, and how it was measured.
---

# A copilot for your coding agent

For Claude Code, Codex, Gemini CLI, Cursor and OpenClaw.

See your own number first. This reads the sessions on your computer and changes nothing:

```bash
uvx nightskill copilot check
```

Then switch it on:

```bash
uv tool install nightskill
nightskill copilot on
```

Then work as always. nightskill finds the agents on this computer, reads the sessions that they keep there, and makes the next ones cheaper. This page tells it for Claude Code, where everything was measured. [What is different with the others](#with-codex-gemini-cli-cursor-and-openclaw) is below.

## What it does

Claude Code sends everything so far again with each step. So the bill has three parts: what goes with every step, how many steps there are, and what Claude writes. nightskill works on the first two, and on the price of the cache, with what your own sessions show:

- **It puts away what you never use.** Claude Code sends the descriptions of its tools with every step, also of those that you never used. After ten sessions nightskill takes the unused ones out of the request, and shortens skills that you never used to their name. It tries it first and keeps it only when less is sent. When you ask for something that needs such a tool, it is back before Claude reads your request, and stays.
- **It tells Claude what earlier sessions found out.** How the tests of this project run here, what does not work on this computer, where things are. A small model writes these notes from your sessions. A command gets in only when it ran without an error in a session, anything else only when two sessions show it.
- **It finds the place in the code first.** Claude Code spends its first steps on searching. nightskill compares the words of your request with every function and class of the project, without a model, and names the most likely places. It also has a memory: the commits of the project and what was asked in earlier sessions. When an earlier change speaks of the same things as your request, the functions that it touched move up. With Sonnet or Fable, Haiku then reads on from there, twice at the same time and without knowing of each other. Your larger model begins with the code of the places that both named, and gets only the names of those that one of them named. What should change is its own decision: Haiku only says where to look. Haiku can only read and search, and you wait some seconds longer before the first answer. Switch it off with `nightskill copilot no-ahead`. Opus begins with the place that nightskill found: it was cheaper [without Haiku](#with-opus).
- **It looks whether it was right.** After each session nightskill compares the files that it named with those that were changed. In a project where fewer than half were right it sends no code any more, until it is right again.
- **It remembers what you had to correct.** When you have to say "no, every change needs a line in the changelog", that becomes a note of the project, and the next session does it right the first time.
- **It keeps the cache for as long as you need it.** What was sent before is cheap as long as it is in the cache of Claude. Keeping it for an hour costs more to write than keeping
  it for five minutes, so an hour pays off only for those who often pause longer. Your sessions show which one you are, and nightskill sets `promptCacheTtl` to what
  would have cost less. With a Claude subscription Claude Code starts with an hour, with an API key with five minutes.
- **It makes one call of a job that comes back.** A release, one more example, a form on a website: [one command, no model](jobs.md).

![In the background nightskill reads past sessions, the git history and the code. With a request, a finder and two searches by Haiku name the places, and only what both name goes along as code. Afterwards it compares what it named with what was changed](copilot-how.png)

It does not stand between Claude Code and its model, and it does not shorten what commands print. All of it is settings and hooks of Claude Code.

## With Codex, Gemini CLI, Cursor and OpenClaw

`nightskill copilot on` also connects the other agents that it finds. They share one memory, so what one agent found out about a project helps the next one.

| | Claude Code | Codex | Gemini CLI | OpenClaw | Cursor |
| --- | --- | --- | --- | --- | --- |
| Is told the notes of the project when a session begins | yes | yes | yes | yes | yes |
| Gets the place in the code with a request, found without a model | yes | yes | yes | yes | yes, in its terminal (`cursor-agent`) |
| A small model searches twice before a larger one begins | Haiku, not with Opus | GPT-6 Luna | Gemini Flash-Lite | its utility model | no |
| nightskill learns from its sessions, and shows their tokens and cost | yes | yes | yes | yes | no, its sessions do not hold the steps |
| Unused tools are put away, the cache time fits your pauses | yes | no | no | no | no |
| Jobs that come back become one call | yes | no | no | no | no |

- **Codex** asks you once whether a new hook may run. Open `codex`, type `/hooks` and trust nightskill. Until then Codex skips it, and `nightskill copilot` says "not heard from yet".
- **Gemini CLI** is for paid plans and API keys since June 2026.
- **OpenClaw** gets a small plugin in `~/.openclaw/extensions/nightskill-copilot`, and a Gateway that is running takes it up without a restart. The two searches run inside OpenClaw with the
  utility model that you set there, or with the small one of Anthropic, OpenAI or Google. They can read files and nothing else, and are not kept in your list of sessions.
- **Cursor** loads the hook from `~/.cursor/hooks.json`. What it does with a request was tried in its terminal program, not in its editor.
- `nightskill copilot off` takes the hook out of `~/.codex/hooks.json`, `~/.gemini/settings.json` and `~/.cursor/hooks.json` again, and the plugin out of OpenClaw, and nothing else.

Each was tried with the real program (Codex 0.180, Gemini CLI 0.74, Cursor 2026.12.29, OpenClaw 2026.12.27), against a stand-in for the model on the same computer: the notes and the code do arrive in the request that the model gets. How much they save there is not measured yet. The numbers on this page are from Claude Code.

## It gets better with the project

The memory has nothing to do with a model, so it can be tested on the past of a project: take the code as it was before a fix, give the finder the message of the fix, and see whether it names the right place. We did this for 453 fixes of 15 open source projects that were not used to build it:

| Earlier changes that it knows | Right file in the first 2 | Right function in the first 5 |
| --- | --- | --- |
| none | 74% | 63% |
| 30 | 76% | 65% |
| 300 | 78% | 67% |

[The script](https://github.com/melih-unsal/nightskill/blob/main/scripts/bench/copilot_memory.py) runs on any folder with git clones.

## What we tried, and what stayed

Each idea was tried on past fixes whose places are known, and had to hold on projects that were not used to choose it. Only what held is in nightskill.

| Idea | Result on other projects | In nightskill |
| --- | --- | --- |
| Haiku searches twice, each on its own | 83% of the places that changed are named, with one search 76%. The gain is 7 points, 95 percent range 5 to 11, 178 fixes | yes |
| Code only for what both searches name | such a place is right in 42 of 100, one that only one names in 10 of 100 | yes |
| A memory of earlier changes for the finder | the table above | yes |
| A graph of which function calls which, in the order of the places | 53% instead of 55% of the places in the first 8, 321 fixes | no |
| Files that often change together, in the order of the places | no change | no |
| Showing Haiku the earlier changes that are most like the request | 1 point more, range from 1 less to 3 more | no |
| Each project tunes the finder on its own past | 62% instead of 65% | no |
| Stopping Claude when it does the same again | in 169 sessions with 1,340 calls Sonnet never made the same call twice, so there is nothing to stop | no |
| Code only when the first place is clearly ahead of the next file | the right file is among the first two in 89% then, and in 70% otherwise, 1,108 changes of every kind | yes |
| More ordinary words left out of a request | no change, 1,108 changes | no |
| Haiku ahead of Opus | a fix was 12% cheaper without, at the same cache price, 8 bugs | no, only ahead of the others |
| The same general advice with every request, "try the cases beside it as well" | Sonnet wrote much more, and most of the saving was gone | no |


## What it saved

```bash
nightskill copilot        # in the terminal
nightskill copilot open   # the same as a page
```

The page shows the tokens of each day and session, what was not sent, the notes on your projects, and what was put away. A wrong note goes with one click and is not written again. The [VS Code extension](https://marketplace.visualstudio.com/items?itemName=nightskill.nightskill-copilot) shows it in the status bar, and installs nightskill with one click if it is not there, the [desktop app](app.md) has a page for it.

The number is counted, not estimated: the tokens that are no longer in a request, times the requests. The dollars next to it are the least it can be, as if all of these tokens had come from the cache. What the notes save is not in it, since nobody knows how a session would have gone without them.

## Off

```bash
nightskill copilot off
```

This takes back exactly what was added to `~/.claude/settings.json` and to the files of the other agents. What you wrote there yourself is never touched.

## Your data

The sessions stay on your computer. For the notes, a small model reads the steps of your sessions through your own login: the one that you set up with `nightskill init`, or else Haiku, GPT-6 Luna or Gemini Flash-Lite, whichever of these agents is on this computer, in this order. The page shows what that cost. By default it is at most $0.25 a day.

When the small model looks into a request first, that is a call of your own agent too, with your login. It counts toward your usage like any other, and the page shows how often it did so and what it cost.

## What came out

![The average cost of a job, alone and with nightskill. 16 bug fixes in Python: 0.223 and 0.131 dollars, 41% less. 17 new features in Python: 0.336 and 0.217 dollars, 36% less. 14 bug fixes in TypeScript and JavaScript: 0.212 and 0.146 dollars, 31% less](copilot-work.png)

47 real jobs in 25 projects, each done three times alone and three times with nightskill by Claude Sonnet 5.6, 282 runs. Each of the 47 was cheaper, and 93 of 141 runs were solved with nightskill, 87 of 141 without.

| | Solved, alone and with nightskill | Cost as billed | At the same cache price | Tokens |
| --- | --- | --- | --- | --- |
| [16 bug fixes, Python](#bug-fixes-in-python) | 38 and 39 of 48 | **41% less** (37% to 46%) | 24% less (18% to 29%) | 18% fewer (9% to 25%) |
| [17 new features, Python](#new-features-and-typescript) | 25 and 26 of 51 | **36% less** (32% to 40%) | 17% less (12% to 23%) | 14% fewer (23% fewer to 1% more) |
| [14 bug fixes, TypeScript and JavaScript](#new-features-and-typescript) | 24 and 28 of 42 | **31% less** (27% to 36%) | 11% less (5% to 17%) | 2% more (4% fewer to 8% more) |

In brackets is the 95 percent range. What Haiku costs when it goes first is included everywhere.

- **With a Claude subscription** Claude Code keeps the cache for an hour, and the column "as billed" is yours. A subscription is not billed by tokens, so read it as how much less of your usage a session is worth.
- **With an API key** the cache is at five minutes already, and the column "at the same cache price" is yours.

### Bug fixes in Python

![What a bug fix costs, 16 bugs, three times on each side: Claude Code alone 0.223 dollars with 38 of 48 solved, with nightskill 0.131 dollars with 39 of 48 solved, 41% less](copilot-cost.png)

16 real bug fixes in eight projects that nightskill had never seen, with Claude Sonnet 5.6, each three times alone and three times with nightskill:

| | Claude Code alone | with nightskill | change | 95 percent range |
| --- | --- | --- | --- | --- |
| Solved | 38 of 48 | 39 of 48 | 1 more | 0 to 3 more |
| Cost of a fix, as billed | $0.223 | $0.131 | **41% less** | 37% to 46% less |
| Cost at the same cache price | $0.172 | $0.131 | 24% less | 18% to 29% less |
| Tokens, those of Haiku included | 312,000 | 256,000 | 18% fewer | 9% to 25% fewer |
| Steps | 9.1 | 6.9 | 24% fewer | 16% to 32% fewer |

![The cost of each of the 16 bugs: with nightskill each one was cheaper, and each was solved at least as often](copilot-tasks.png)

Each of the 16 was cheaper, also at the same cache price, and none was solved less often. Three were never solved by either side. By the rules below this is a success.

### New features and TypeScript

| | Claude Code alone | with nightskill |
| --- | --- | --- |
| A new feature: cost | $0.336 | $0.217 |
| A new feature: tokens | 525,000 | 455,000 |
| A new feature: steps | 10.3 | 9.3 |
| A fix in TypeScript or JavaScript: cost | $0.212 | $0.146 |
| A fix in TypeScript or JavaScript: tokens | 269,000 | 275,000 |
| A fix in TypeScript or JavaScript: steps | 7.4 | 6.8 |

Each of the 31 was cheaper as billed, and 28 of them also at the same cache price. By the rules below both parts are a success. In TypeScript the tokens did not get fewer: what is saved there is the price of a token, since more of them come from a cheaper cache and fewer are written.

Three jobs were solved only with nightskill, in two of three runs each: a feature in black, and fixes in hono and cheerio. One was solved only without it, in one run of three: a feature in uvicorn. Seven of the features and four of the fixes were solved by neither side. A feature can be built in more than one way, and the hidden test accepts only what its project chose.

### With Opus

Eight bug fixes in Python, one of each of the eight projects, once on each side with Claude Opus 5.6:

| | Claude Code alone | with nightskill | change | 95 percent range |
| --- | --- | --- | --- | --- |
| Solved | 6 of 8 | 6 of 8 | the same | |
| Cost of a fix, as billed | $0.467 | $0.280 | **40% less** | 31% to 48% less |
| Cost at the same cache price | $0.341 | $0.280 | 18% less | 6% to 28% less |
| Tokens | 249,000 | 172,000 | 31% fewer | 9% to 53% fewer |
| Steps | 7.8 | 7.4 | 5% fewer | 30% fewer to 26% more |

Each of the eight was cheaper as billed, and six of them also at the same cache price. These are 16 runs, so the ranges are wide.

With Opus nightskill works without the search by Haiku, and names the place in the code by itself. We found that on the other eight bugs of these projects, once each:

| On the other eight bugs | Solved | Cost of a fix, as billed | At the same cache price |
| --- | --- | --- | --- |
| Opus alone | 7 of 8 | $0.447 | $0.337 |
| with Haiku ahead, as with Sonnet | 7 of 8 | $0.335, 25% less | $0.335, 1% less |
| with the places of Haiku as a list, without code | 6 of 8 | $0.292, 35% less | $0.292, 13% less |
| **without Haiku** | **7 of 8** | **$0.296, 34% less** | **$0.296, 12% less** |

Opus alone already looks at many places in one step, which leaves little for a search before it to save. Since this was chosen by these eight, the table above it, on bugs that had no part in the choice, is the one that counts.

#### Other work with Opus

Twelve jobs in twelve projects that are no bug fixes: four new features, tests for four changes, and four questions about the code. Once on each side:

| | Claude Code alone | with nightskill 0.11.3 | change | 95 percent range |
| --- | --- | --- | --- | --- |
| Solved | 11 of 12 | 11 of 12 | the same | |
| Cost of a job, as billed | $0.370 | $0.268 | **28% less** | 17% to 37% less |
| Cost at the same cache price | $0.270 | $0.268 | 1% less | 15% less to 14% more |
| Tokens | 183,000 | 150,000 | 18% fewer | 37% fewer to 8% more |
| Steps | 6.2 | 6.8 | 10% more | 7% fewer to 26% more |

As billed 11 of the 12 were cheaper, on a subscription that is what counts. At the same cache price nothing was left, so by [its own rules](#does-it-work-how-it-is-measured) this measurement is not a success. We looked for the reasons:

- **Notes that asked for too much.** A note told how all tests of a project are run, and that it takes a minute. So Claude ran them all after a small change, which it did not do alone, and some jobs took twice as long or more. Notes now say how the tests of one file are run.
- **Code from a place that was only a guess.** For a question in everyday words the places can be wrong. In 1,108 past changes of 62 projects the finder has the right file among its first two in 89% when its first place is clearly ahead, and in 70% otherwise. Now it says so when it is not sure, and sends the names of the places without their code.

Both are in nightskill since 0.11.4. Then the side with nightskill did the same twelve jobs again, with new notes from the same past sessions:

| | Claude Code alone | 0.11.3 | 0.11.4 |
| --- | --- | --- | --- |
| Solved | 11 of 12 | 11 of 12 | 11 of 12 |
| Cost of a job, as billed | $0.370 | $0.268 | **$0.252**, 32% less than alone |
| Cost at the same cache price | $0.270 | $0.268 | $0.252 |
| Tokens | 183,000 | 150,000 | 132,000 |
| Seconds | 56 | 89 | 61 |

At the same cache price that is 7% less than alone, with a range from 17% less to 5% more. So on an API key we do not say that nightskill saves something on these jobs with Opus. It is also a check on the jobs that showed us the two reasons, and not a new measurement. That is why the README has the 28% from the table before.

The finder itself is not made for bugs only. On the same past changes it has the right file among the first two for 82% of the fixes, 76% of the new features and 83% of all other changes.
[The script](https://github.com/melih-unsal/nightskill/blob/main/scripts/bench/copilot_sure.py) needs no model and runs on any folder with git clones.

### The measurements before

The bug fixes in Python are the fourth measurement, the new features and TypeScript are the fifth, and those with Opus are the sixth, the seventh and the eighth. The ones before led to this version, and all of them are [told below](#does-it-work-how-it-is-measured):

| | Tasks | Solved, alone and with nightskill | Cost as billed | At the same cache price |
| --- | --- | --- | --- | --- |
| Second, Sonnet | 18, once each | 12 and 10 of 18 | 42% less (33% to 49%) | 25% less |
| Third, Sonnet, ended early | 15, once each | 9 and 10 of 15 | 14% less (2% to 24%) | 12% more |
| **Fourth, Sonnet** | **16, three times each** | **38 and 39 of 48** | **41% less (37% to 46%)** | **24% less** |
| **Fifth, Sonnet, new features** | **17, three times each** | **25 and 26 of 51** | **36% less (32% to 40%)** | **17% less** |
| **Fifth, Sonnet, TypeScript and JavaScript** | **14, three times each** | **24 and 28 of 42** | **31% less (27% to 36%)** | **11% less** |
| Eighth, Opus, no bug fixes | 12, once each | 11 and 11 of 12 | 28% less (17% to 37%) | 1% less |
| Sixth, Opus, with Haiku ahead | 8, once each | 7 and 7 of 8 | 25% less (16% to 35%) | 1% less |
| **Seventh, Opus, without Haiku** | **8 others, once each** | **6 and 6 of 8** | **40% less (31% to 48%)** | **18% less** |

The [first measurement](#does-it-work-how-it-is-measured), 20 tasks with Haiku, had only two of the parts on: unused tools put away, and the cache time. Typical means the geometric mean over the tasks:

| | Solved | Typical cost of a task | 95 percent range |
| --- | --- | --- | --- |
| Claude Code alone | 23 of 40 | | |
| with RTK | 9 of 20 | 14% less | 32% less to 5% more |
| with nightskill, two parts | 18 of 34 | 24% less | 10% to 35% less |

RTK was not run with Sonnet, so it cannot be put beside the tables above.
Every run is in [copilot.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot.json) (the fourth), [copilot-features.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-features.json) and [copilot-typescript.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-typescript.json) (the fifth), [copilot-opus.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-opus.json) (the sixth), [copilot-opus-check.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-opus-check.json) (the seventh), [copilot-third.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-third.json), [copilot-second.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-second.json) and [copilot-first.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-first.json), and
[the script](https://github.com/melih-unsal/nightskill/blob/main/scripts/bench/copilot.py) does it again.

## Does it work? How it is measured

The rules were written down before the first result:

- The tasks are real bug fixes from public projects: the newest commits of each project that fix something in one to four files and bring a test that fails before and passes after. Claude Code gets the message of the commit as the request. The tests stay hidden and say whether it is done.
- nightskill was developed on other projects than those in the measurement.
- Each project has older fixes, done by Claude Code alone. nightskill learns from those sessions only. Then come four newer fixes. None of them is a repeat.
- The sides do the same tasks: Claude Code as it comes, with all its tools; Claude Code with [RTK](https://github.com/rtk-ai/rtk), which shortens what commands print; and Claude Code with nightskill.
- It counts as a success when as many tasks are solved as by Claude Code alone, up to two fewer, and the billed cost is lower with a 95 percent range that does not reach zero.

Four measurements follow these rules. The first was done with Haiku, before nightskill looked for the place in the code. It was ended early, after 94 of its 180 runs, to make nightskill better. A fault in the set-up also kept the notes from reaching Claude in it, so it shows what putting tools away and the cache time do, and nothing else.

The second is done with Sonnet, on projects that were not in the first, with all parts on. Of 21 projects that were looked at, the nine with at least three older and two newer fixes are in it, each with its two newest, which makes 18 tasks. Claude Code alone and Claude Code with nightskill do each task once. RTK is in the first one only. What Haiku costs when it goes first is counted on the side of nightskill, and the cost is given twice: as billed, and as if both sides paid the same price for the cache. The same fault was found in the first two runs of nightskill here, before any result was looked at; they were thrown away and begun again. 

Claude Code alone solved two more of these 18 than Claude Code with nightskill. We looked at why: the change was at the right place and missed a case beside the one in the request. So the memory of earlier changes, the list of what is missed most often and the notes from corrections were added, and these 18 tasks became tasks for development.

The third measurement is for the version with these parts, and its rules were written down before its first run. 26 projects that were in none of the others are looked at. Each one that can be installed and has five fixes that tests can prove here is in it, 24 at most: its two newest fixes are the tasks, and its three older ones are the past sessions. That gave 24 tasks of 12 projects. The installed copy of a project holds the fix, so it is taken away on both sides. Sonnet does each task once on each side, since more different tasks say more than the same ones again, and twice when there are fewer than 25. The checkout has the history of the project since April 2026 up to the fix, on both sides. It is a success when at least as many tasks are solved as by Claude Code alone and the billed cost is lower with a 95 percent range that does not reach zero.

We ended the third measurement after 15 of its 24 tasks. Claude Code with nightskill had solved 10 and Claude Code alone 9, but the cost was only 14% lower (2% to 24%), and at the same cache price 12% higher. A paragraph of general advice was most likely the cause: with it Sonnet wrote clearly more. It was taken out, Haiku now searches twice, and these 24 tasks became tasks for development.

The fourth measurement is for the version after that. Its rules are those of the third, and were written down before its first run. The projects come from a list of 30 that were in none of the others: in the order of the list, the first ten that can be installed and have five fixes that tests can prove here. Eight of the 30 do, which makes 16 tasks. Sonnet does each task three times on each side, since the same task is sometimes solved and sometimes not. The solved runs of both sides are compared, and the cost by task. Nothing in nightskill is changed between its first run and its last. It is a success when at least as many tasks are solved as by Claude Code alone and the billed cost is lower with a 95 percent range that does not reach zero.

It was a success: 39 of 48 were solved with nightskill and 38 of 48 without, and a fix cost 41% less, with a range from 37% to 46%.

The fifth measurement asks whether this holds for other work than bug fixes in Python, with the same version of nightskill. Its rules were written down before its first run. It has two parts that are counted apart. New features: one commit that adds something, in each of 17 projects of the third and fourth measurement. None of these commits was looked at before, and where a hidden test uses a name that nobody could guess, the request says the name on both sides. TypeScript and JavaScript: 14 bug fixes in seven projects that were in none of the others, with three older fixes of each as the past sessions. Sonnet does each task three times on each side. What counts as a success is the same as in the fourth.

Both parts were a success: 26 and 25 of 51 solved and 36% less for new features, 28 and 24 of 42 solved and 31% less for TypeScript and JavaScript.

The sixth is a small check with a larger model. Everything is as in the fourth, the version of nightskill, the past sessions and the requests, and only the model is another one: Claude Opus 5.6 as Claude Code sets it up. The first bug in the list of each of the eight projects, once on each side, makes 16 runs. It is a success when at least as many are solved as by Claude Code alone and the billed cost is lower with a 95 percent range that does not reach zero. With one run for each side it can say something about the cost, and little about how often a job is solved. Its rules were written down before its first run.

It was a success, 7 and 7 of 8 solved and 25% less, and it showed that with Opus the saving is the cheaper cache and nothing else.

Two changes for Opus were then tried on the same eight bugs, once each. With the places that Haiku finds as a list, and no code, a fix cost 13% less than with Opus alone at the same cache price, and 6 of 8 were solved. Without Haiku, and only with the place that nightskill finds itself, it cost 12% less and 7 of 8 were solved. So the second one is what we check.

The seventh measurement is that check, on bugs that were not used to choose it: the other bug of each of the eight projects, once on each side, Opus alone and with nightskill without the search by Haiku. Everything else is as in the sixth. It is a success when at least as many are solved as by Claude Code alone, and the cost is lower both as billed and at the same cache price, each with a 95 percent range that does not reach zero. If it is, Haiku no longer goes ahead of Opus. Its rules were written down before its first run.

It was a success: 6 and 6 of 8 solved, 40% less as billed and 18% less at the same cache price. So since 0.11.3 Haiku does not go ahead of Opus.

The eighth measurement asks about work that is not a bug fix, with Opus and with nightskill 0.11.3 as it is released. Twelve jobs in twelve projects, four of each kind, once on each side:

- **New features:** the first four of the fifth measurement that Sonnet alone solved three times of three. The hidden tests of the project decide.
- **Writing tests:** the last commit of a project is there without its tests, and Claude writes them. They count when they all pass, and at least one of them fails without the change.
- **Questions about the code:** nothing is to be changed. An answer counts when it names all facts of a list that was written from the code before any answer was seen.

It is a success when at least as many of the twelve are solved as by Claude Code alone and the cost of all twelve is lower, as billed and at the same cache price, each with a 95 percent range that does not reach zero. The three kinds are shown apart, but four jobs are too few to judge one of them. Its rules were written down before its first run.

It was not a success: 28% less as billed, but only 1% less at the same cache price. The first count was 11 and 10 of 12. The tests that Claude had written for uvicorn with nightskill were in a file that needs the package httpx2, and that was missing where they were graded. With the package on both sides they pass with the change and fail without it, so we count 11 and 11. The report has both.

Then the two changes are checked on the same twelve jobs, once each, with new notes from the same past sessions. Only the side with nightskill runs again, and it is compared with the runs of Claude Code alone from the eighth measurement. So it shows whether the two reasons are gone, and it is not a new measurement on other jobs. The changes are released when at least 11 of the 12 are solved, the cost at the same cache price is not higher than before the changes, and the jobs take less time than before. We only say that nightskill saves something here at the same cache price when the 95 percent range does not reach zero. These rules were written down before its first run.

All three held: 11 of 12 solved, $0.252 instead of $0.268 at the same cache price, and 61 seconds instead of 89. The range against Claude Code alone at the same cache price reaches zero.

All are reported, however they come out.
