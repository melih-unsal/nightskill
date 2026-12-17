---
description: "How nightskill plans, explores, stays safe and picks the app: the orchestrator, the LangGraph explorers, the todo list and the app finder."
---

# How it works

![nightskill architecture: the control room, CLI and MCP clients, the API, queue, orchestrator, explorers, dreaming jobs and generator, the sandbox desktops, storage and models](architecture.svg){ .ns-shot }

**The orchestrator is a task list planner, not a ReAct loop.** It reads the app goal, the L0 rules,
the relevant L2 memory and what earlier groups found, and writes a short list of *task groups*. Each group
has an objective, the tools it may use, a step and USD budget, and dependencies on other groups.
Independent groups run in parallel (`NIGHTSKILL_MAX_PARALLEL_AGENTS`, default 2), each on its own sandbox
slot. After a round it replans, and after generation it plans a repair round for tools whose tests failed.

**A run ends when the app's todo list does, not when the planner thinks it is enough.** Every menu, tab and
button an agent sees goes on the app's todo list (table `app_todo`, kept across runs). While items are open
the orchestrator keeps planning rounds and shares the items among the groups, adding groups of their own
when the planner has none. An item a group could not reach twice is dropped, and a round that clicks
nothing new ends exploring. Exploring may spend the budget minus a small reserve for generating the tools
(10%, at least one cent). When that is spent and items are still open, the run pauses and asks: raise the
budget and go on, or finish with what was learned.

**Each explorer is a LangGraph loop:** `observe -> decide -> act`.

- `observe` takes an accessibility snapshot, hashes the screen structure (content such as the display
  value is ignored, so `0` and `42` are the same screen), records the effect of the last action and
  stores the transition in the app graph. No model call.
- `decide` uses, in this order: the rest of its plan for this screen, what it or another agent planned
  earlier for this screen, the model for a screen it has not decided on yet, then its **todo list**, and
  finally the known app graph to go back to the nearest screen with work left. The model sees a compact
  text view of the screen, its L1 memory, the L0 rules, its todo list and seven worked examples
  ([`nightskill/prompts/explorer.v1.md`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/prompts/explorer.v1.md)).
- **The todo list** ([`nightskill/agents/todo.py`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/agents/todo.py)) is what keeps exploration
  broad. The first time an agent sees a screen, its menus, tabs, menu items, named buttons and links go on
  the list (never dangerous ones, and not OK or Cancel). An item is done once any agent, in this run or an
  earlier one, has clicked it, so the list shrinks as the agents work and grows whenever a menu, a submenu
  or a dialog shows new items. The items of a menu or dialog that just opened go first. Working through the
  list costs no model call except on new screens, and the agent goes on with it after its objective is
  reached, until the list is empty or the step budget is used. What is left stays on the app's todo list
  for the next round. On LibreOffice Calc, a run with the same budget went from 4
  screens and the File menu to 31 to 35 screens and most of the menus.
- `act` is the safe point where pause, step and stop take effect. Before a menu title is clicked, any
  other open menu is closed, so the click opens the menu every time. The effect of an action names the
  controls it showed ("showed menu item 'New', menu item 'Open...'"), so a menu that opens is never
  mistaken for "no visible change".
- **Dangerous** means: ends the session (Quit, Log out, ctrl+q), acts outside the sandbox (Send, Buy, Pay,
  Print, Sign in, Install) or wipes a disk (Format Drive). Those are never executed, only recorded as warnings.
  A model may flag a control as risky, but the flag counts only when the control leaves the sandbox: inside
  the scratch copy, Clear, Discard, Accept and Delete are explored like a user would use them. Opening
  something is never dangerous: menus, tabs, fields and items that open a window ("Save As...",
  "Preferences") are always explored, even when the model would rather not
  ([`nightskill/agents/safety.py`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/agents/safety.py)). A dialog that changes the document is
  filled and confirmed with OK; only program-wide settings are left with Cancel.

**What was clicked becomes a catalog of capabilities.** Before each planning round and before codegen, every
path of the app graph that is not in the catalog yet (the shortest route from the first screen, then one
action) goes to a small model with what it changed and the controls of the screen it opened. The model says
what the path is for: a capability with its arguments (example values, and the options a list or a group of
radio buttons offers), a dialog option, navigation, or nothing. A capability close to one already in the
catalog is a copy: very close by embedding similarity, or fairly close and confirmed by the model. The
catalog lives in the table `app_capabilities` and is kept across runs
([`nightskill/agents/catalog.py`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/agents/catalog.py)).

**Capabilities nobody has done become tasks.** The planner adds groups named "Use: ...", five capabilities
each, that do every one end to end with sample data and confirm what changed. Codegen then builds one tool
per capability from its recorded route, and every control a tool names must be one the exploration saw before
any test runs. [The pipeline](pipeline.md) plays one capability through every stage.

## Choosing an app: the app finder

There is no list to pick from. You type what to learn on the Runs page, and the app finder
([`nightskill/agents/app_finder.py`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/agents/app_finder.py)) turns it into an app the agents can
start:

```mermaid
flowchart TD
    classDef you fill:#1a1440,stroke:#8b5cf6,color:#e5e9f5
    classDef step fill:#0f2233,stroke:#22d3ee,color:#e5e9f5
    classDef ask fill:#2b2210,stroke:#fbbf24,color:#e5e9f5
    classDef ok fill:#1d2a12,stroke:#84cc16,color:#e5e9f5

    Q["You type: a name, a description or a link"]:::you
    Q --> L{"A link?"}:::step
    L -- "web page" --> WEB["Web app, opened in the sandbox browser"]:::ok
    L -- ".deb file" --> ASKD["Download and install it?"]:::ask
    L -- no --> EX{"Exact name of an app the sandbox has?<br/>(no model call)"}:::step
    EX -- yes --> READY["Ready: Start learning"]:::ok
    EX -- no --> M["Model (SMALL): which installed app fits?<br/>otherwise apt search terms and package guesses"]:::step
    M -- "the app you named" --> READY
    M -- "a similar app" --> ASK1["Did you mean X? It is already installed"]:::ask
    M -- "nothing installed fits" --> APT["apt-cache search in the sandbox<br/>model picks up to 3 desktop apps"]:::step
    APT -- found --> ASK2["Did you mean X? Install it with apt?"]:::ask
    APT -- nothing --> NONE["Describe it differently, or paste a link"]:::you
    ASK1 & ASK2 & ASKD -- yes --> INST["Install if needed, start the app once<br/>to read its process, window class and a11y name"]:::step
    INST --> READY
    ASK1 & ASK2 & ASKD -- no --> NONE
```

- **Nothing is installed without your yes.** Searching only reads; the install happens when you press
  "Yes, install ... with apt". The sandbox user may run `apt-get update` and `apt-get install` as root and
  nothing else (a sudoers rule in the desktop image). Set `ALLOW_APP_INSTALL=false` in `.env` and rebuild the
  desktop image to leave sudo out entirely: then only preinstalled apps and web links can be learned.
- **It suggests, it does not guess silently.** When what you typed is only close to an app ("a spreadsheet"
  for LibreOffice Calc, a paint program for KolourPaint), it asks "did you mean ...?" and offers up to three
  apps, each with the reason it fits.
- **New apps are configured for you.** After the install the finder starts the app once on a free slot and
  reads what the accessibility driver needs (process, window class, name on the AT-SPI bus), then adds the
  app to `data/apps.user.yaml` with a learning goal. The commands come from the sandbox's own desktop entries,
  never from the browser.
- **It is cheap.** An exact name costs nothing; a description costs one or two SMALL calls (about $0.0003
  each with Claude Haiku), shown under the `app_finder` role on the Cost page.
- Installs live in the desktop container, so they are gone when it is recreated. The app stays in
  `data/apps.user.yaml`; type its name again and the finder offers to reinstall it.
- The finder installs apps in the Linux sandbox. Windows and macOS apps still go in `config/apps.yaml`.

Then a run:

```mermaid
sequenceDiagram
    autonumber
    actor You
    participant UI as Control room
    participant API
    participant W as Worker (orchestrator)
    participant E as Explorer
    participant D as Desktop slot
    participant M as Model (SMALL tier)
    participant MEM as Memory

    You->>UI: type "a spreadsheet", answer "did you mean ...?"
    UI->>API: POST /api/apps/find, then /api/apps/accept
    You->>UI: Start learning
    UI->>API: POST /api/runs
    API->>W: enqueue learn_run (Hatchet)
    W->>MEM: load L0 + L1 for the goal
    W->>M: plan task groups
    M-->>W: groups, tools, budgets, dependencies
    par each independent group
        W->>E: run group on a free slot
        loop until objective, budget or nothing left
            E->>D: accessibility snapshot
            alt new screen
                E->>M: decide (screen, L1, L0)
                M-->>E: plan of actions, warnings, skill ideas
            else known screen
                E->>E: reuse plan or navigate (free)
            end
            E->>D: act (click, type, key)
            E->>MEM: write L3 (action, effect, screenshot)
            E-->>UI: live events over WebSocket
        end
    end
    W->>MEM: dreaming: L3 to L2 (async jobs)
    W->>M: generate tool specs from confident L2
    W->>D: run generated tests on a fresh slot
    W-->>UI: verified tools, report, cost
```
