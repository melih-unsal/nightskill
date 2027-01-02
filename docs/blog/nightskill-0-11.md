---
description: "What is new in nightskill 0.11: the copilot also works beside Codex, Gemini CLI, Cursor and OpenClaw, and they share what was learned about your projects."
---

# nightskill 0.11: beside Codex, Gemini CLI, Cursor and OpenClaw too

The copilot learned from Claude Code only. Now `nightskill copilot on` connects every agent that it finds on your computer:

```bash
uv tool install --upgrade "nightskill[lite]"
nightskill copilot on
```

- **One memory for all.** What one agent found out about a project, how its tests run or what you had to correct, the next one is told when a session begins. It does not matter
  which of them you use today.
- **The place in the code comes with the request.** nightskill finds it without a model. In Codex GPT-6 Luna then searches twice before a larger model begins, in Gemini CLI Flash-Lite does, in OpenClaw its utility
  model, and the code that both searches name goes along.
- **Your sessions in one view.** Tokens and cost of Claude Code, Codex, Gemini CLI and OpenClaw, at API prices: `nightskill copilot open`, or the page in the [desktop app](../app.md).
  `uvx nightskill copilot check` shows it without changing anything.
- **Off means off** for all of them.
- **No terminal needed** (0.11.1). The [extension for VS Code](https://marketplace.visualstudio.com/items?itemName=nightskill.nightskill-copilot) installs nightskill with one click, if it is not there yet.
- **Measured on more kinds of work** (0.11.2). [47 real jobs, 282 runs](../copilot.md#what-came-out): each one cost less. Bug fixes in Python 41%, new features 36%, fixes in TypeScript and JavaScript 31%.
- **Made for Opus too** (0.11.3). With Opus nightskill names the place by itself, without a search by Haiku. On eight bugs that were not used to find this out [a fix cost 40% less](../copilot.md#with-opus).
- **For any kind of work** (0.11.4). On new features, tests and questions about code [a job with Opus cost 28% less](../copilot.md#other-work-with-opus). Notes now lead to shorter test runs, and code goes along only when nightskill is sure of the place.

Codex asks once whether the new hook may run: type `/hooks` there and trust nightskill. Cursor gets the notes and the place, in its terminal program, but keeps no steps to learn from.
[What works with which agent](../copilot.md#with-codex-gemini-cli-cursor-and-openclaw).

We tried it with the real programs: the notes and the code arrive in the request that the model gets. How much it saves was measured with Claude Code so far, where each of 47 jobs
[cost less](../copilot.md#what-came-out).
