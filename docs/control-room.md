---
description: "The nightskill control room: live sandbox desktops, replay timeline, memory, learned tools, cost and settings."
---

# The control room

Seven pages, all live over a WebSocket:

| Page | What it shows |
| --- | --- |
| **Runs** | The app finder (type an app, a description or a link; it asks before installing anything), the budget of the next run, and every run with its cost against its budget. |
| **Live** | The desktop of every slot (noVNC) with a box drawn over the element each agent is acting on, the reason whenever the app is restarted, each agent's todo list (left, done, next), the plan with the status of every task group, the activity feed, the L1 working memory of the selected agent, player controls (pause, resume, step, stop, speed) and a live cost counter that turns into a "budget reached" dialog. |
| **Timeline** | Replay of a run: a scrubber over every step with the screenshot, the action box, the decision and the effect. |
| **Memory** | L0 rules (approve, edit, demote, reject), L1 retrieval playground (vector search and ripgrep), L2 inferences with their L3 evidence and screenshots, raw L3. |
| **Learned** | The app graph, the generated tools and skills with status and reason, the report, the MCP server code, and a button that installs the skills into Claude Code, Codex, Gemini CLI or GitHub Copilot CLI (or shows the commands to run on your machine). |
| **Cost** | Spend by model, role, agent, task group and run, vision calls, every call with a link to its Langfuse trace, and a cross check against Langfuse. |
| **Settings** | Provider status, the model of every role (change it from the UI), limits and memory thresholds. |

<p align="center">
  <img class="ns-shot" src="../screenshots/runs.png" alt="Runs page: the app finder asks did you mean Gnome Paint for a simple paint program; every run with its cost against its budget" width="49%">
  <img class="ns-shot" src="../screenshots/settings.png" alt="Settings page: enabled providers, and the model alias each agent role resolves to" width="49%">
  <br>
  <sub>Type an app and the app finder asks before it uses or installs anything (left). Every role is routed to a provider and tier you choose (right).</sub>
</p>

<p align="center">
  <img class="ns-shot" src="../screenshots/timeline-desktop.png" alt="Timeline of a real run: an agent opens the File menu of galculator, a Linux desktop app, through its accessibility tree" width="49%">
  <img class="ns-shot" src="../screenshots/timeline-web.png" alt="Timeline of a real run: an agent clicks the Completed filter of a web app in the sandbox browser" width="49%">
  <br>
  <sub>Replays of two real runs: a desktop app (galculator, read through AT-SPI) and a web app (read through the DOM).
  The cyan box is the element the agent acted on.</sub>
</p>
