---
description: "Where an exploring agent spends its time on three complex web apps (draw.io, Gitea, Excalidraw), the bugs found on the way, what was fixed and what to do next."
---

# Performance on complex web apps: draw.io, Gitea, Excalidraw

Date: 2026-12-12. Branch: `claude/sharp-feynman-fr1tlw`.

## TL;DR

- Three self-hosted, much heavier web apps than the earlier demos were explored with nightskill's real
  explorer graph and sandbox, and every operation was timed: draw.io (a diagram editor, 3.7k DOM nodes,
  110 controls on its first screen), Gitea (a multi-page code hosting site) and Excalidraw (a canvas whiteboard).
- Four bugs showed up, all on the web driver. Three are fixed on this branch, with tests:
  1. **draw.io was not explored at all**: the first snapshot was taken on the loading splash, the agent saw
     0 controls and ended the group at step 0 ("explored every reachable screen").
  2. **A tab opened by the app hid the app** (the "draw.io" logo button opens www.drawio.com). The agent kept
     working on the hidden page: screenshots and the live view showed an error tab for the rest of the run, and
     every click took 1 to 4 s instead of 0.35 s, because Chromium throttles animation frames of a page that is
     not in front and Playwright waits for the element to be "stable".
  3. **Clicks that can never land** (a `pointer-events: none` link inside a disabled wrapper, Gitea's
     "Fork" for a signed-out user) were offered and retried twice, 4 s each.
  4. **Switching a sandbox slot from one web app to another broke the slot** until the daemon restarted
     ("Target page, context or browser has been closed").
- Result of the fixes, same apps and budgets (model calls stubbed, see Method):

| App | Steps | Screens | Wall time before | Wall time after | Per step before | Per step after |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| draw.io | 108 / 111 | 25 / 26 | 233 s | 148 s | 2.16 s | **1.33 s (-38%)** |
| Gitea | 67 / 63 | 35 / 35 | 100 s | 85 s | 1.49 s | **1.35 s (-9%)** |
| Excalidraw | 49 / 49 | 8 / 8 | 58 s | 60 s | 1.18 s | 1.22 s (same) |

  Before the splash fix, draw.io gave 0 steps and 0 screens.
- What is left is not one hot spot but three fixed costs paid on every step: a 0.6 s pacing sleep (45 to
  49% of the time), fixed waits after each action (300 ms per click, 250 ms per key) and a PNG screenshot
  encoded with `optimize=True` (80 to 150 ms). Together about 0.9 s of the 1.2 to 1.35 s a step costs.
  Proposals 1 to 3 below remove most of it: an estimated 0.35 to 0.45 s per step, about 3x faster.
- Storage (Postgres app graph, L3 memory, events, LangGraph checkpoints) is at most 10% of a step and the
  in-page snapshot script is 20 to 60 ms even on draw.io. Neither is a bottleneck today.

## Videos

- [drawio-before-after-4x.mp4](drawio-before-after-4x.mp4): the same draw.io run before (left) and after
  (right) the fixes, 4x speed. On the left the window shows the unreachable www.drawio.com tab from step 21 on.
- [explorer-runs-before-4x.mp4](explorer-runs-before-4x.mp4) and
  [explorer-runs-after-4x.mp4](explorer-runs-after-4x.mp4): draw.io, Gitea and Excalidraw one after the other,
  4x speed, with the real elapsed time in the corner.
- [drawio-splash-step0.png](drawio-splash-step0.png): what the agent saw on draw.io before fix 1.

## Method

- Sandbox: the normal `desktop` image (Xvfb, headed Chromium driven by Playwright through the slot daemon),
  Postgres and Redis from `docker-compose.yml`. API and worker code ran on the host.
- Apps, all in containers on the compose network: `jgraph/drawio` (offline mode), `gitea/gitea:1.22` seeded
  with a user, three repositories, six issues and a few files, and `excalidraw/excalidraw`.
- [`scripts/perf/profile_explorer.py`](https://github.com/melih-unsal/nightskill/blob/main/scripts/perf/profile_explorer.py) runs one task group through
  the real explorer graph (`orchestrator._run_group`, so the slot pool, driver, state hashing, app graph,
  todo list, L3 writes, events and the Postgres checkpointer are all the production code) and wraps every
  driver call, store call, graph node and the pacing sleep with a timer. `--fresh` clears the app graph first.
- The model: this session could not reach the Anthropic API key (it was added to the environment after the
  session started, and environment variables are only read when a session starts). The runs therefore use
  `--llm stub`: each model call returns an empty plan at once, and the agent works through its todo list
  (every menu, tab, button and link it sees), which is exactly what it does between model calls in a real run.
  The size of every prompt that would have been sent is recorded. The same script runs with the real model
  with `--llm real`; that is the first thing to do in a session that has the key (see Next steps).
- [`scripts/perf/snapshot_bench.py`](https://github.com/melih-unsal/nightskill/blob/main/scripts/perf/snapshot_bench.py) times the in-page snapshot
  script on a list of URLs.
- Recording: `ffmpeg -f x11grab` on the slot's X display inside the desktop container, 8 fps.
- Raw per-operation tables: [`results/`](https://github.com/melih-unsal/nightskill/tree/main/docs/performance/results) (`<app>-before.json`, `<app>-after.json`).

## Where a step goes (after the fixes)

Mean per step, model call excluded:

| | draw.io | Gitea | Excalidraw |
| --- | ---: | ---: | ---: |
| Pacing sleep before every action (`action_delay_s`) | 601 ms | 601 ms | 601 ms |
| `driver.act` (click or key, includes a fixed 300 ms / 250 ms wait) | 368 ms | 409 ms | 368 ms |
| `driver.screenshot` (full screen, PNG `optimize=True`, every step) | 147 ms | 119 ms | 81 ms |
| `driver.snapshot` (DOM walk + HTTP + JSON) | 60 ms | 27 ms | 27 ms |
| Store: app graph, todo, L3, events, checkpoints (about 20 round trips) | at most 130 ms | at most 160 ms | at most 125 ms |
| **Step total** | **1.33 s** | **1.35 s** | **1.22 s** |

Snapshot script alone (headless, median of 7): draw.io editor 43 ms for 3,726 DOM nodes and 111 controls,
Gitea file view 31 ms, Gitea issues 23 ms, Excalidraw 13 ms. The JSON a snapshot sends is 2 to 21 KB.

The model: the explorer was asked once per new screen, 27 times in 111 draw.io steps, 36 times in 63 Gitea
steps and 9 times in 49 Excalidraw steps. Each prompt was 13k to 18k characters (about 3.5k to 5k tokens),
of which the system prompt (about 10k characters) is marked for prompt caching. Every second of model latency
therefore adds about 27 s (18%) to the draw.io run and 36 s (42%) to the Gitea run; the earlier real
regex101 run averaged 4.6k input and 450 output tokens per explorer call (`outputs/regex101/report.md`).
Measuring that latency is the open item of this report.

## Findings and fixes

### 1. The first snapshot was taken while a single page app was still loading (fixed)

`BrowserDriver._new_page` waited for `domcontentloaded` plus 500 ms. draw.io shows a splash for several
seconds after that. The snapshot had 0 controls, the todo list stayed empty, no path led anywhere and the
group finished on step 0 with "explored every reachable screen". With a real model the explorer would also
have been asked about an empty screen (or the vision fallback paid for it).

Fix: `_settle()` waits until the page shows a visible control (up to 15 s), then for network idle (up to
3 s, so a page that keeps polling costs at most 3 s), on launch, reset and `open_url`.
Effect: draw.io went from 0 steps to 111 steps and 26 screens.

### 2. A tab the app opened covered the app (fixed)

draw.io's logo button calls `window.open("https://www.drawio.com")`. The external link guard only looks at
`<a href>`, so the click went through, Chromium opened a second tab in front, and the driver kept using the
first one. From then on:

- the live view and every screenshot showed the other tab (see the left half of the video), so vision
  fallback and the screenshots in memory were wrong;
- the hidden page got throttled animation frames, and Playwright's actionability check ("visible, enabled
  and stable") needs two animation frames: clicks took 1.0 to 4.0 s instead of 0.35 s
  (`driver.act` p95 2.26 s). Replaying the run's first 30 actions with and without the extra tab reproduces
  it exactly: 2.0, 1.8, 1.0, 2.1, 4.0 s against 0.34 s each.

Fix: the browser context closes any page the app opens and brings the app's page back to the front.
Effect on draw.io: `driver.act` mean 1,232 ms to 368 ms, p95 2,263 ms to 418 ms; run 233 s to 148 s.

### 3. Controls no click can reach were offered and retried (fixed)

Gitea renders "Fork" for signed-out users as a link with `pointer-events: none` inside a disabled wrapper.
The snapshot reported it as an enabled link, Playwright retried the click until its 4 s timeout, and the
todo list tried it twice. Four such failures cost 16 s of Gitea's 41 s of action time.

Fix: an element with computed `pointer-events: none` is reported as `insensitive`, so it is not offered.
Effect on Gitea: failed clicks 4 to 0, `driver.act` p95 4,026 ms to 459 ms.

### 4. A slot that switched web apps stayed broken (fixed)

The daemon calls `close()` on the browser driver when a slot moves to another app and then `launch()` on the
same driver object. `close()` stopped Playwright but kept the handles, so `launch()` reused a closed browser:
"Browser.new_context: Target page, context or browser has been closed", on every later launch, until the
desktop container restarted. In normal use this hits the second web app learned on a slot.

Fix: `close()` forgets its handles, and `launch()` starts a new browser when the old one is no longer
connected.

### 5. Coverage notes (not fixed, no change proposed yet)

- Excalidraw: 8 screens, 41 menu and toolbar items, and nothing drawn. Its canvas is one `<canvas>`; the
  vision fallback only starts when a screen has fewer than two named controls, which a toolbar never does.
  A rule such as "a canvas larger than a third of the window gets one `look_at_screen` per new screen" would
  give the explorer the drawing surface.
- Done items carry over between runs by role and name: a second Gitea run ended on step 0 because the first
  run had already clicked all nine controls of the home page. That is intended, but a link named "Home" on
  one page also counts as done on every other page.

## Proposals for what is left, in order of gain

1. **Pacing sleep, 0.6 s per action (45 to 49% of a step).** `action_delay_s` exists so a person can follow
   the live view. Make it 0 for runs nobody watches (the CLI with `--no-browser`, scheduled runs) and keep the
   speed slider for the control room, or apply it only while a control room client is connected.
   Gain: 0.6 s per step.
2. **Fixed waits after actions (300 ms per click, 250 ms per key, more in `_pick_option`).** Replace them with
   a settle check: resolve when no DOM mutation and no running animation was seen for about 100 ms, capped at
   1 s (a `MutationObserver` plus `document.getAnimations()` in one `evaluate`). Most clicks that only toggle
   something settle in one or two frames. Estimated gain: 150 to 250 ms per step.
3. **Screenshot every step, 80 to 150 ms.** Measured in the sandbox for one 1280x800 frame: grab 7 ms,
   PNG `optimize=True` 109 ms (78 KB), PNG `compress_level=1` 20 ms (92 KB), WebP q70 21 ms (42 KB), JPEG q75
   3 ms (77 KB). Use `compress_level=1` (or JPEG for the timeline and keep PNG only for vision calls), and take
   the screenshot concurrently with the snapshot instead of after it. Estimated gain: 80 to 130 ms per step.
4. **Clicks that are intercepted still cost 4 s.** Fix 3 removes the case where no click can land, but an
   element under a sticky header or another overlay ("New Pull Request" under Gitea's list header) still waits
   for the full timeout. Lower the click timeout to about 1.5 s for elements the last snapshot showed as
   visible, and do not retry a todo item whose click failed with "intercepts pointer events" on the same screen.
5. **Model calls on the critical path.** Every new screen blocks the agent for one explorer call. Options, to
   be measured with `--llm real` before choosing:
   - fewer output tokens: `state_summary`, `observations` and `skill_candidates` are generated on every call
     (about 450 output tokens per call on regex101); ask for them only on screens with a new window title, and
     cap the plan;
   - keep working while the model thinks: start the call, and meanwhile click todo items that are on the
     current screen and cannot leave it (tabs, menus, toggles), then apply the plan;
   - smaller screen text: `snap.compact(90)` sends up to 90 elements; content lists are already folded, toolbars
     are not (draw.io's 60 shape buttons all go in).
6. **Store round trips grow with the app graph.** `todo.done_keys` reads every edge of the app on every
   decide (`graph_store.all_edges`), and `path_to_frontier` reads all states with their element lists and
   structures. Today that is 5 ms per call at about 100 edges; on an app learned over several runs (regex101
   had 482 actions in one run) it grows linearly on every step. Keep the done set in memory per group and
   update it from `add_edge`, and select only `hash, priorities` in `path_to_frontier`.

## Next steps

1. In a session that has `ANTHROPIC_API_KEY`, run the same three apps with the real model:
   `python scripts/perf/profile_explorer.py drawio --steps 150 --llm real --fresh --out perf/drawio-real.json`.
   That gives the model latency per call, the output tokens, the prompt cache hit rate and the share of the
   model in a real step, which is the part this report could only estimate.
2. Implement proposals 1 to 3 (small, local changes in `subagent.act`, `BrowserDriver.act` and
   `take_screenshot_png`) and rerun the stub profile to confirm the estimated 3x.

## Reproduce

```bash
docker compose up -d postgres redis desktop
docker run -d --name drawio --network nightskill_default --network-alias drawio jgraph/drawio:latest
docker run -d --name gitea --network nightskill_default --network-alias gitea \
  -e GITEA__security__INSTALL_LOCK=true -e GITEA__database__DB_TYPE=sqlite3 gitea/gitea:1.22
docker run -d --name excalidraw --network nightskill_default --network-alias excalidraw excalidraw/excalidraw:latest
# add the three apps to data/apps.user.yaml (kind: web, url: http://drawio:8080/?offline=1, http://gitea:3000/, http://excalidraw/)
python scripts/perf/profile_explorer.py drawio --steps 150 --llm stub --fresh --out perf/drawio.json
```
