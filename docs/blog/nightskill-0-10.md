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
- **What a session found out about a project, the next one knows**: how the tests run here, what does not work on this computer. Each note has to be proven by
  your sessions, and one click takes it away.
- **Jobs that come back are still one call.** [How that works](../jobs.md).
- **You see what it saves.** `nightskill copilot` in the terminal, `nightskill copilot open` as a page, a page in the [desktop app](../app.md), and an
  [extension for VS Code](https://github.com/melih-unsal/nightskill/releases/latest/download/nightskill-copilot.vsix) with the number in the status bar. It counts
  tokens that were not sent, and estimates nothing.
- **Off means off.** `nightskill copilot off` takes back exactly what was added to the settings of Claude Code.

![What a bug fix costs, average of 18: Claude Code alone 0.272 dollars, with nightskill 0.159 dollars](../copilot-cost.png)

We let Claude Code with Sonnet 5.6 fix 18 real bugs in nine projects that nightskill had never seen, once alone and once with nightskill. With nightskill a fix cost 42% less, with a 95 percent range from
33% to 49%, and needed 33% fewer tokens. Each of the 18 was cheaper. Claude Code alone solved 12 of them, with nightskill it was 10, which one try of each cannot tell from chance.
On an API key, where the cache is cheaper from the start, it is 25% less.

[What it does and how it was measured](../copilot.md)
