---
description: "Learn Linux, Windows, macOS and web apps through their accessibility APIs, with a vision model as the fallback."
---

# Operating systems

## What is proven

| System | Status |
| --- | --- |
| Web apps | proven: published learning runs, each with its report ([real runs](examples.md)) |
| Linux desktop apps | proven: published learning runs, each with its report ([real runs](examples.md)) |
| Windows desktop apps | **experimental**: the driver reads, clicks and types in the real Notepad, Calculator and Paint in every change of it, on GitHub's Windows Server ([the job](https://github.com/melih-unsal/nightskill/actions/workflows/windows.yml), [what it checks](https://github.com/melih-unsal/nightskill/blob/main/scripts/windows/real_apps.py)). No learning run on Windows is published yet |
| macOS desktop apps | **experimental**: the driver is tested against a simulated accessibility tree only |

## How each system is read

nightskill has a driver for desktop apps on Linux, Windows and macOS. Each one reads the app through the system's own
accessibility API, and the agent falls back to a vision model (VLM) on any of them when the
accessibility tree is missing or not useful for a screen.

| | Linux | Windows | macOS | Web |
| --- | --- | --- | --- | --- |
| Accessibility API | AT-SPI2 | UI Automation (UIA) | Accessibility API (AXUIElement) | the DOM: ARIA roles plus HTML hints |
| Driver | [`atspi.py`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/drivers/atspi.py) | [`windows_uia.py`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/drivers/windows_uia.py) | [`mac_ax.py`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/drivers/mac_ax.py) | [`browser.py`](https://github.com/melih-unsal/nightskill/blob/main/nightskill/drivers/browser.py) |
| Input | xdotool | SendInput (pynput), UIA Invoke | CGEvent (pynput), AXPress | Playwright |
| Sandbox | Docker desktop (Xvfb + noVNC), started by `docker compose up`, or without Docker a private desktop on your computer (`--lite`) | Windows Sandbox or a VM running `nightskill daemon` | macOS VM (tart, UTM) running `nightskill daemon`, or your own screen (`--lite`, asks first) | the same Docker desktop, or a headless Chromium (`--lite`) |
| Live view in the UI | noVNC stream | screenshots, refreshed every 1.5 s | screenshots, refreshed every 1.5 s | noVNC stream |
| Vision fallback | yes | yes | yes | yes |
| Example apps | `calculator`, `texteditor`, `libreoffice-calc` | `notepad-windows`, `calculator-windows` | `textedit-macos`, `calculator-macos` | `todo` |

**Without Docker.** `nightskill learn APP --lite` learns a desktop app installed on your Linux computer on a
private desktop: its own virtual screen, home folder and accessibility bus, so it never touches your screen and
works under X11 and Wayland. See [Desktop apps without Docker](getting-started.md#desktop-apps-without-docker).
Afterwards the learned tools start one by themselves.

All drivers produce the same snapshot (roles, names, values, states, boxes) and accept the same
actions, so the explorer, the memory, the generated skills and the MCP servers do not change from one
system to another. Keys use one syntax everywhere (`Return`, `Escape`, `ctrl+s`); on macOS the agent
is told that shortcuts use `cmd`. Window buttons (close, minimize) are never offered to the agent.

**How the agent picks between accessibility and vision.** Every step starts with the accessibility
snapshot, which costs nothing. When a screen has fewer than two named, actionable elements (a canvas,
a game, a custom drawn toolbar), the explorer switches to vision for that screen: a screenshot goes to
the vision model, which returns the controls and their boxes. The agent can also call `look_at_screen`
itself when it suspects the tree is missing something, or `vision_click` to find one control by description and click it.
An app that does not use the accessibility interface at all cannot be learned: one made with an old X
toolkit, such as xfig, or one that draws its whole window itself. `nightskill learn` opens the app first
and says so within about a minute, before it reads the web or plans anything.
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

Certificate errors behind a proxy, bot checks, CAPTCHAs, cookie walls and sites with strict risk controls have a
page of their own: [Hard to reach web apps](web-apps.md).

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
drivers are experimental. Both have unit tests against a simulated accessibility tree. The Windows one also drives
real apps in CI, without a model: it types and replaces text in Notepad, adds two numbers in Calculator and runs one tool
spec there, and turns on the gridlines in Paint. Reports from learning runs on Windows and macOS are very welcome.

To look at it yourself on a Windows computer or VM: `pip install "nightskill[windows]"`, then
`python scripts/windows/real_apps.py --out shots` in a clone of the repository. It prints each check and saves the screenshots.
