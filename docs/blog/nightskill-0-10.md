---
description: "What is new in nightskill 0.10: a copilot for Claude Code that learns from your sessions, makes the next ones need fewer tokens, and shows what was not sent."
---

# nightskill 0.10: a copilot for Claude Code

Until now nightskill helped with jobs that come back. Most of the work in a project does not: a bug is fixed once. 0.10 helps there too. It stays beside
Claude Code, learns from your sessions and makes the next ones need fewer tokens.

```bash
uv tool install "nightskill[lite]"
nightskill copilot on
```

- **Tools that you never use are put away.** Claude Code sends the descriptions of its tools with every step. After ten sessions nightskill knows which ones
  you never used. They are no longer sent, and one is back before Claude reads your request when you ask for something that needs it.
- **It finds the place in the code first.** nightskill compares your request with the whole project and with earlier changes, without a model. Haiku then searches twice, each on its own,
  and your model begins with the code that both named. nightskill checks afterwards whether it was right, and sends no code in a project where it is mostly wrong.
- **What a session found out about a project, the next one knows**: how the tests run here, what does not work on this computer. Each note has to be proven by
  your sessions, and one click takes it away.
- **Jobs that come back are still one call.** [How that works](../jobs.md).
- **You see what it saves.** `nightskill copilot` in the terminal, `nightskill copilot open` as a page, a page in the [desktop app](../app.md), and an
  [extension for VS Code](https://github.com/melih-unsal/nightskill/releases/latest/download/nightskill-copilot.vsix) with the number in the status bar. It counts
  tokens that were not sent, and estimates nothing.
- **Off means off.** `nightskill copilot off` takes back exactly what was added to the settings of Claude Code.

![What a bug fix costs, 16 bugs, three times on each side: Claude Code alone 0.223 dollars with 38 of 48 solved, with nightskill 0.131 dollars with 39 of 48 solved, 41% less](../copilot-cost.png)

We let Claude Code with Sonnet 5.6 fix 16 real bugs in eight projects that nightskill had never seen, three times alone and three times with nightskill. Hidden tests decide what is solved.
With nightskill 39 of 48 were solved, without it 38. A fix cost 41% less, with a 95 percent range from 37% to 46%, and needed 24% fewer steps. Each of the 16 bugs was cheaper to fix.
On an API key, where the cache is cheaper from the start, it is 24% less.

It took four measurements to get there. In the second the cost was already 42% lower, but two fewer bugs were solved, so we looked at why and went on. What we tried and threw away is
[on the page too](../copilot.md#what-we-tried-and-what-stayed).

[What it does and how it was measured](../copilot.md)
