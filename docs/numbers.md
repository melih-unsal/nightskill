---
description: "Each cost, time and token number on the nightskill pages, what it is, and the log, report or script it comes from."
---

# Where the numbers come from

Each cost, time and token number in the README and on the main pages of these docs is from a real run. This page names the file for it.

- **A report** is `report.md` in the folder of an app in [`outputs/`](https://github.com/melih-unsal/nightskill/tree/main/outputs). `nightskill learn` writes it at the end of a run.
- **A run file** in [`reports/runs/`](https://github.com/melih-unsal/nightskill/tree/main/reports/runs) has the numbers of one set of runs, taken from the logs: what was
  asked, the date, the model, and for each run the time, the cost and the tool calls. It also says which part of the log each number is from. Other takes of the same
  job are in it too, where their logs are still there, also the bad ones. Paths, names and ids were taken out.
- **A script** in [`scripts/bench/`](https://github.com/melih-unsal/nightskill/tree/main/scripts/bench) makes the runs again.

Most of these are single runs on one computer. Yours will differ.

## Learning an app

| Number | What it is | File |
| --- | --- | --- |
| $0.06 to $1.29, with screens, actions and tools | what one learning run of an app cost | `report.md` of each app, linked in the [table](examples.md) |
| 372 tools in 23 apps | the tools in the hub | [`outputs/hub.json`](https://github.com/melih-unsal/nightskill/blob/main/outputs/hub.json) |
| under $0.40 for 17 of the 23 apps | 13 learning runs and 4 apps that were taught tool by tool | the reports, [taught-apps.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/taught-apps.json) |
| $2.94, 1005 screens, 2010 actions | the full run of GIMP | [report](https://github.com/melih-unsal/nightskill/blob/main/outputs/gimp-2-10/report.md) |
| 2 h 16 min, 108 tools | the same run of GIMP: its time, and the tools that passed. The report has more tools, since those of an earlier run were added | [the commit with the run](https://github.com/melih-unsal/nightskill/commit/dbcaa26d98a37b0d8db3326e136c9c82e625e846) |
| 162 min, $2.93, 20 tools | Sweet Home 3D, with two repair runs | [report](https://github.com/melih-unsal/nightskill/blob/main/outputs/sweethome3d/report.md), [flat.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/flat.json) |
| 129 min, $1.68, 420 settings, 132 proven | OpenRocket | [report](https://github.com/melih-unsal/nightskill/blob/main/outputs/openrocket/report.md), [rocket.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/rocket.json) |
| $0.36 and 9 tools, $0.39 and 7 tools | Typora and PDF Studio Viewer, two closed-source apps. This is the run that made the tools in the hub. Earlier runs of the same two apps cost $0.34 and $0.52 more: they showed what nightskill could not learn yet, and it was improved in between | [Typora](https://github.com/melih-unsal/nightskill/blob/main/outputs/typora/report.md), [PDF Studio Viewer](https://github.com/melih-unsal/nightskill/blob/main/outputs/pdf-studio-viewer/report.md) |
| $0.46, 16 tools | the football manager game Bygfoot, the last run. Its earlier runs cost about $2.70 together, for the same reason | [report](https://github.com/melih-unsal/nightskill/blob/main/outputs/bygfoot/report.md) |
| 19 tools passed and 29 failed, 36 min, $0.30 | the note app Zim, learned from its name alone by the version that had never seen it. Seven other apps were learned the same way while nightskill was improved: 2 to 29 tools passed in a run, and more failed than passed in most. One app, xfig, cannot be learned at all | [unseen-apps.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/unseen-apps.json) |
| $0.46, nine tools | Acme CRM in the video, before the run went on | [acme-crm-video.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/acme-crm-video.json) |
| less than a cent, one to three minutes | one lesson of `nightskill teach` | [which model](record.md#which-model) |
| 286 model calls, about $0.16 | what the Cost page shows | [the picture itself](cost.md) |

## An agent with the tools

| Number | What it is | File |
| --- | --- | --- |
| $0.055 and $0.005, 2:09 and 1:28, 51 and 11 calls; 10x cheaper | [OpenClaw alone and with nightskill](examples.md#one-message-two-apps-openclaw), three runs each | [openclaw.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/openclaw.json) |
| 88 s and $0.007, then 48 s and $0 | [a spending report](examples.md#done-once-then-one-command), once by an agent and once as a job | [spending-report.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/spending-report.json) |
| 30 s, 46 s, 21 s; $0.002, $0.002, $0.001 | [OBS Studio, Inkscape and Audacity](examples.md#one-message-each-obs-studio-inkscape-audacity) | [three-apps.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/three-apps.json) |
| 6.5 min, $0.02, 18 pieces for 2,992 euro | [the furnished flat](examples.md#furnish-a-flat-sweet-home-3d) | [flat.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/flat.json) |
| 15 min, $0.20, 317 m to 510 m in 17 flights | [the rocket](examples.md#tune-a-rocket-openrocket), in simulation | [rocket.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/rocket.json) |
| 4 min 13 s, $0.36, 20 calls | [five remixes of the Mona Lisa](examples.md#remix-the-mona-lisa-gimp) | [mona-lisa.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/mona-lisa.json) |
| 5/10 and 3/10, $0.011 and $0.027, 305 s and 141 s | [The Starry Night](examples.md#paint-the-starry-night-gimp), nightskill and computer use, three runs each | [paint-race.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/paint-race.json), [script](https://github.com/melih-unsal/nightskill/blob/main/scripts/bench/gimp.py) |
| 52 s, $0.073, 6 calls | [a photo edited in GIMP](tour.md#compared-with-screenshots-and-clicks), five runs | [gimp-photo.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/gimp-photo.json), [script](https://github.com/melih-unsal/nightskill/blob/main/scripts/bench/gimp.py) |

## The copilot

| Number | What it is | File |
| --- | --- | --- |
| 41% less, $0.223 and $0.131, 18% fewer tokens, 24% fewer steps, 38 and 39 of 48 solved | [16 bug fixes in eight projects](copilot.md#what-came-out) with Sonnet 5.6, Claude Code alone and with nightskill, three times each. The fourth measurement | [copilot.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot.json) |
| 24% less | the same runs, as if both sides had paid the price of a cache of five minutes, as with an API key | [copilot.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot.json) |
| 36% less, $0.336 and $0.217, 25 and 26 of 51 solved | [17 new features](copilot.md#new-features-and-typescript), one in each of 17 projects, three times on each side. The first part of the fifth measurement | [copilot-features.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-features.json) |
| 31% less, $0.212 and $0.146, 24 and 28 of 42 solved | [14 bug fixes in seven TypeScript and JavaScript projects](copilot.md#new-features-and-typescript), three times on each side. The second part of the fifth measurement | [copilot-typescript.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-typescript.json) |
| 17% and 11% less | the same runs at the price of a cache of five minutes, as with an API key | the same files |
| 40% less, $0.467 and $0.280, 31% fewer tokens, 6 and 6 of 8 solved. At the price of a cache of five minutes 18% less | [Opus 5.6](copilot.md#with-opus), eight bug fixes, once on each side. The seventh measurement | [copilot-opus-check.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-opus-check.json) |
| 25%, 35% and 34% less | the eight bugs on which the way for Opus was chosen, with Haiku ahead, with a list only, and without Haiku. The sixth measurement | [copilot-opus.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-opus.json) |
| 28% less, $0.370 and $0.268, 11 and 11 of 12 solved. At the price of a cache of five minutes 1% less | [Opus 5.6](copilot.md#other-work-with-opus), new features, tests and questions, once on each side. The eighth measurement | [copilot-opus-kinds.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-opus-kinds.json) |
| $0.252 and 61 seconds, before $0.268 and 89, 11 of 12 solved | [the same twelve jobs again](copilot.md#other-work-with-opus) with 0.11.4, the side with nightskill only | [copilot-opus-kinds-check.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-opus-kinds-check.json) |
| 82%, 76% and 83% of the files found, 89% when sure and 70% when not | the finder on 1,108 past changes of 62 projects, fixes, new features and others, without a model | [copilot-finder-kinds.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-finder-kinds.json) |
| 47 jobs, 36% less in total, 87 and 93 of 141 solved | the fourth and the fifth measurement together, 282 runs in 25 projects: $36.77 and $23.46 | the three files above |
| 14% less, 9 and 10 of 15 solved | the third measurement, ended after 15 of its 24 tasks | [copilot-third.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-third.json) |
| 42% less, 12 and 10 of 18 solved | the second measurement, 18 bug fixes in nine projects, once each | [copilot-second.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-second.json) |
| 24% and 14% less | the first measurement, 20 tasks with Haiku: nightskill with two of its parts, and RTK, each against Claude Code alone | [copilot-first.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/copilot-first.json) |
| 1.5M tokens not sent, 28% | the page in the picture of the README: the 18 sessions with nightskill of the second measurement | the page itself |

## Once with an agent, then a command

| Number | What it is | File |
| --- | --- | --- |
| 22 s and $0.011, then 30 orders in 23 s | [a demo web shop](examples.md#once-with-claude-then-a-command) | [watch.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/watch.json) |
| 23.7 s and $0.0085, 6.8 s and $0.0004, 2.2 s and $0 | [the same request in three ways](jobs.md#in-your-own-words), three runs each | [words.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/words.json) |
| 18% and 34% fewer tokens | [eight jobs that come back in git projects](jobs.md#jobs-that-come-back-in-a-git-project): with nightskill, against Claude Code alone and with a `CLAUDE.md` | [project-jobs.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/project-jobs.json), [script](https://github.com/melih-unsal/nightskill/blob/main/scripts/bench/project_jobs.py) |
| 16% fewer tokens, with a range from 39% less to 17% more | an idea that did not hold and is not in nightskill: the first steps of past sessions, run before each request | [first-steps.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/first-steps.json) |
| 2,133,242 tokens in ten sessions, then 0 tokens in 8.9 s | [the same job, ten times](examples.md#the-same-job-ten-times) | [ten-sessions.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/ten-sessions.json) |
| 15 s and $0.009, then 5 s and $0 | [a forecast as a link](share.md) | [share.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/share.json) |
| 3.5x to 10.8x faster, 42 of 42 answers right | [seven jobs](jobs.md#without-a-lesson-what-your-agent-does-in-its-browser), six runs each | [jobs-measured.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/jobs-measured.json) |
| 26 of 27 tries, 78 of 78 answers, 21 tries with nothing learned | jobs with detours, and jobs that could not be done | [jobs-hard.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/jobs-hard.json) |
| 14 of 14, 10 of 10, 5 of 5 | a job on pages that were changed on purpose | [changed-pages.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/changed-pages.json) |
| 66 s, 59 s and 12.7 s | 25 leads into a CRM at once | [crm-table.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/crm-table.json) |
| 24 s and $0.0007, then 19 s, and four more | [five jobs in desktop and web apps](jobs.md#five-jobs) | [five-jobs.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/five-jobs.json) |

## The app, and the rest

| Number | What it is | File |
| --- | --- | --- |
| 19 s and 342 MB | the [two commands that start the demo](https://github.com/melih-unsal/nightskill#apps-with-no-api) on GitHub's Ubuntu, from nothing to the first answer of a tool. A bare Ubuntu 24.04 container took 35 s and 477 MB, a bare Python 3.12 container 33 s and 439 MB: there the demo first stops and prints one command that installs what is missing | [the run](https://github.com/melih-unsal/nightskill/actions/runs/52870656096), [workflow](https://github.com/melih-unsal/nightskill/blob/main/.github/workflows/quickstart.yml) |
| 40 receipts in 12 s, 29 deals in 73 s, 28 deals in 2 minutes, 36 payments in 109 s, 27 prices in 110 s | [tables in the desktop app](app.md) | [app.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/app.json) |
| 19 of 20 pictures, $0.0014 together | [text CAPTCHAs of our own test page](faq.md#does-it-get-past-captchas-and-bot-checks) | [captcha.json](https://github.com/melih-unsal/nightskill/blob/main/reports/runs/captcha.json) |

## Run it again

The runs in GIMP have a script. It needs GIMP 2.10, Xvfb, openbox, xdotool and your own API key, and it costs money:

```bash
ANTHROPIC_API_KEY=... python scripts/bench/gimp.py --arms A,C --repeats 3    # the photo
ANTHROPIC_API_KEY=... python scripts/bench/gimp.py --task paint --repeats 3  # The Starry Night
python scripts/bench/gimp.py --task paint --summary
```

For the others, the run file has the request word for word where the log has it: give it to your agent with the same tools, or learn the app with `nightskill learn`.

Is a number missing here, or wrong? [Open an issue](https://github.com/melih-unsal/nightskill/issues).
