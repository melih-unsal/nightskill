---
title: How to automate a desktop app that has no API
description: "Five ways to automate a desktop app without an API, from its command line to its accessibility tree. With a 30 line script that prints every button of an open window, and what it found in six real apps."
image: guides/img/homebank-controls.png
date: 2026-12-25
---

# How to automate a desktop app that has no API

**Short answer.** Check four things in this order: a command line option, the file format, a built-in script language, and the accessibility tree of the window. The last one works for most apps: it is the list of buttons, menus and fields that screen readers use, with names and positions, and a script can press them by name. Clicking at fixed
positions on the screen is the way to choose when nothing else is left.

<figure class="ns-fig" markdown>
![The window of the finance app HomeBank with a thin frame around each button, menu and table cell](img/homebank-controls.png)
<figcaption>380 controls of one HomeBank window. Every frame is drawn at the position that the accessibility tree gave.</figcaption>
</figure>

## 1. Is it really without an API?

| Look for | Examples |
| --- | --- |
| A command line | `soffice --headless --convert-to pdf`, `inkscape --export-type=png`, `gimp -i -b` |
| A file you can read | HomeBank's `.xhb` is XML, LibreOffice files are zipped XML, many apps use SQLite |
| A script language inside | Script-Fu in GIMP, macros in Office, scripting in Audacity |
| A local server | OBS has a WebSocket |

Ten minutes of searching here can save days. The guides to [HomeBank](homebank-monthly-report.md), [LibreOffice](libreoffice-calc-ai-agent.md), [GIMP](gimp-with-ai-agent.md) and [Inkscape](inkscape-qr-code.md) start with that way.

## 2. The accessibility tree

Every large system has one:

| System | Interface | Usual library |
| --- | --- | --- |
| Windows | UI Automation | `pywinauto`, `uiautomation` |
| macOS | Accessibility API | `atomacos`, AppleScript with System Events |
| Linux | AT-SPI | `gi.repository.Atspi`, `dogtail` |

This script prints the tree of the open windows. It is for AT-SPI, and the idea is the same on the others:

```python title="read_window.py"
--8<-- "docs/guides/code/read_window.py"
```

```text
frame 'example.xhb - HomeBank Sample File - HomeBank'  at 0,0 size 1024x600
  menu bar ''  at 0,0 size 1024x25
    menu 'File'  at 0,0 size 38x25
  tool bar ''  at 0,25 size 1024x42
    push button 'New'  at 4,29 size 43x35
    push button 'Statistics'  at 600,29 size 43x35
```

To press the button, find it and call its action, `node.get_action_iface().do_action(0)`. No mouse moves, and the window may be covered by another one.

### What we found in six apps

| App | Controls listed | Buttons | Buttons with a name | As text for a model |
| --- | ---: | ---: | ---: | ---: |
| HomeBank | 403 | 28 | 28 | 9,970 tokens |
| Sweet Home 3D (Java) | 66 | 32 | 28 | |
| GIMP 2.10 | 108 | 38 | 22 | 2,729 tokens |
| Inkscape, welcome window | 53 | 3 | 2 | 1,254 tokens |
| Audacity | 37 | 9 | 9 | 847 tokens |
| LibreOffice Calc | 72 | 1 | 1 | 1,629 tokens |

<p class="ns-tested">Run on 25 December 2026 on Ubuntu 24.04, each app freshly started. The number of controls is the number of printed lines.</p>

Two traps cost us time:

- **Buttons with a picture have no name.** In GIMP 1 of 38 had one, in Sweet Home 3D none. Their tooltip is in another place, the *description*. The script takes that when the name is empty: GIMP went to 22, Sweet Home 3D to 28.
- **Positions can be wrong.** In the CSV import window of LibreOffice, the cells of the preview table say they are at the top left corner of the screen. So press by action where you can, and do not trust a position without looking.

<figure class="ns-fig" markdown>
![The CSV import window of LibreOffice; frames for the table cells are drawn over the top left corner instead of the table](img/calc-import.png)
<figcaption>The frames at the top left belong to the table at the bottom.</figcaption>
</figure>

## 3. Pictures and positions

Some windows are one large drawing: games, CAD, remote desktops. Then you need screenshots and clicks, with a template image, OCR or a vision model. It works, and it breaks when the theme, the font size or the window changes. Fix all three, and check the result after each step.

## Make it reliable

1. **Start the app new for each run**, with the same settings folder.
2. **Wait for a control, not for seconds.** "Until the button 'Export' is there" in place of `sleep 5`.
3. **Expect windows that you did not ask for**: tips, updates, "recover the last file?".
4. **Check the file at the end**, not the clicks.
5. **Give it a screen of its own**, so that it does not fight you for the mouse: [run a GUI app without a screen](run-gui-app-without-screen.md).

## Questions

### Does RPA software do the same?

Yes. UiPath and Power Automate Desktop use the same interfaces and add a recorder and a place to run jobs. For one app, a script is less to look after.

### Can an AI agent do it?

It can, with computer use or with tools for the app. [We measured both on the same job](computer-use-vs-mcp-tools.md).

### A Java app shows nothing at all

It needs a switch: [automate a Java Swing app](automate-java-swing-app.md).

## A tool that learns the window

[nightskill](../developers.md) is our open source program that does this work by itself. It opens the app on a private screen, reads the tree, tries menus and forms, and writes functions such as `homebank_add_transaction(...)` that a coding agent can call. Each is tested on a fresh copy of the app. Learning costs model money once, for
example $0.23 for HomeBank. Several apps are [learned already](../hub.md). For one button in one app, use the script above.

## Read next

- [OpenClaw with desktop apps](openclaw-desktop-apps.md): the same question for OpenClaw users.
- [Automate Audacity](audacity-with-ai-agent.md): an app with a script pipe.
- [Set up OBS with a script or an agent](obs-with-ai-agent.md): an app with a WebSocket server.
- [Optimize an OpenRocket design with an agent](openrocket-optimization-ai.md): an agent that tries, reads the result and tries again.
- [When automation breaks after an app update](tools-break-after-app-update.md): what to do when the next version moves a button.
