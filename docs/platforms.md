---
description: "Learn Linux, Windows, macOS and web apps through their accessibility APIs, with a vision model as the fallback."
---

# Operating systems

nightskill learns desktop apps on Linux, Windows and macOS. Each one is read through its own
accessibility API, and the agent falls back to a vision model (VLM) on any of them when the
accessibility tree is missing or not useful for a screen.

| | Linux | Windows | macOS | Web |
| --- | --- | --- | --- | --- |
| Accessibility API | AT-SPI2 | UI Automation (UIA) | Accessibility API (AXUIElement) | the DOM: ARIA roles plus HTML hints |
| Driver | [`atspi.py`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/drivers/atspi.py) | [`windows_uia.py`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/drivers/windows_uia.py) | [`mac_ax.py`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/drivers/mac_ax.py) | [`browser.py`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/drivers/browser.py) |
| Input | xdotool | SendInput (pynput), UIA Invoke | CGEvent (pynput), AXPress | Playwright |
| Sandbox | Docker desktop (Xvfb + noVNC), started by `docker compose up` | Windows Sandbox or a VM running `nightskill daemon` | macOS VM (tart, UTM) running `nightskill daemon` | the same Docker desktop |
| Live view in the UI | noVNC stream | screenshots, refreshed every 1.5 s | screenshots, refreshed every 1.5 s | noVNC stream |
| Vision fallback | yes | yes | yes | yes |
| Example apps | `calculator`, `texteditor`, `libreoffice-calc` | `notepad-windows`, `calculator-windows` | `textedit-macos`, `calculator-macos` | `todo` |

All drivers produce the same snapshot (roles, names, values, states, boxes) and accept the same
actions, so the explorer, the memory, the generated skills and the MCP servers do not change from one
system to another. Keys use one syntax everywhere (`Return`, `Escape`, `ctrl+s`); on macOS the agent
is told that shortcuts use `cmd`. Window buttons (close, minimize) are never offered to the agent.

**How the agent picks between accessibility and vision.** Every step starts with the accessibility
snapshot, which costs nothing. When a screen has fewer than two named, actionable elements (a canvas,
a game, a custom drawn toolbar), the explorer switches to vision for that screen: a screenshot goes to
the vision model, which returns the controls and their boxes. The agent can also call `look_at_screen`
itself when it suspects the tree is missing something, or `vision_click` to find one control by description and click it.
Screenshots are taken in the same coordinate space as the accessibility API (points on a Retina Mac),
so what the vision model finds can be clicked directly. Every vision call shows up in the Cost page.

**Web apps** get more than an accessibility tree, because the DOM knows more:

- a stable selector for each control when the page has one (`data-testid`, a hand written `#id`, a
  form field `name`; generated ids such as `react-select-123` are ignored),
- where a link goes (`href=/settings`), and whether it leaves the app (such links are never followed),
- which list row or form a control belongs to, so the agent knows which task a "Delete" button removes,
- placeholder, input type, required, `aria-expanded` and the options of a select,
- the page URL: two pages with the same widgets on different routes are different screens.

The agent can open a route directly with `open_url` (same site only), and an `href` such as `/logout`
marks a link as dangerous even when its label only says "Account". Generated tools for web apps find
their controls by that stable selector first, then by ARIA role and name, so they keep working when
the page re-renders.

**CAPTCHAs** do not stop a run. The CAPTCHA solver finds them in the page and its frames without a model, then
a vision model reads a distorted code (typed into its field), "I am not a robot" boxes are ticked like a person,
and the model picks the tiles of a "select all images with ..." puzzle. It runs when a page opens and as the
explorer's `solve_captcha` tool. Try it on one page with `nightskill captcha URL`, and see the
[recording](https://github.com/melih-unsal/nightskill/blob/main/docs/captcha/captcha-solver.mp4).
`NIGHTSKILL_CAPTCHA_SOLVER=checkbox` only ticks boxes, `off` turns it off, and `NIGHTSKILL_CAPTCHA_DENY` lists
hosts where CAPTCHAs are never solved.

**Linux** needs nothing beyond `docker compose up`: the desktop container is the sandbox.

**Windows.** Run the daemon on the Windows machine that should run the apps. Windows Sandbox is the
easiest throwaway desktop: edit the folder in [`scripts/windows/nightskill-sandbox.wsb`](https://github.com/melih-unsal/nightskill/blob/main/scripts/windows/nightskill-sandbox.wsb)
and open it. On a VM or a normal machine:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\windows\start-daemon.ps1
```

**macOS.** Run the daemon in a macOS VM (or on your Mac, if you accept that agents use its desktop),
and allow Accessibility and Screen Recording for the terminal when macOS asks:

```bash
scripts/macos/start-daemon.sh
```

Both scripts install `nightskill[windows]` or `nightskill[macos]`, create a token and print the two lines
to add to `.env` on the machine that runs `docker compose`:

```bash
NIGHTSKILL_EXTRA_SLOTS=win1=http://192.168.1.50:7101,mac1=http://192.168.1.51:7101
NIGHTSKILL_DAEMON_TOKEN=...
```

Restart `api` and `worker`, then `nightskill learn notepad-windows` or `nightskill learn textedit-macos`.
Each daemon reports its platform and every app in [`config/apps.yaml`](https://github.com/melih-unsal/nightskill/blob/main/config/apps.yaml) declares its own
(`platform: windows`), so the pool only gives an app a slot of the right system. Linux and web apps keep
using the Docker desktop. To add your own app, give `launch` and `process` (Windows: the exe name, plus
`window_title` for UWP apps; macOS: `bundle_id`).

The daemon moves the mouse and types on the desktop it runs on, so keep it on a private network and
always set the token when it listens beyond `localhost`.

Status: the Linux driver is the reference and is exercised by real learning runs. The Windows and macOS
drivers share all of their logic with it and are covered by unit tests against a simulated
accessibility tree; reports from runs on real Windows and macOS apps are very welcome.
