---
title: Run a GUI app without a screen (Xvfb) and take screenshots
description: "Start any desktop app on a virtual screen with Xvfb, on a server, in CI or next to your own work. A tested script with a picture of the window and its controls as text, and six fixes for the usual problems."
image: guides/img/six-apps.png
date: 2026-12-25
---

# How to run a GUI app without a screen

**Short answer.** Install `xvfb` and start the app with `xvfb-run -a yourapp`. That gives it a screen that exists only in memory. If you also want to see or operate it, use the script below: it adds the message bus that accessibility needs, waits, takes a picture and stops everything at the end.

<figure class="ns-fig" markdown>
![Six desktop apps on virtual screens: HomeBank, Inkscape, Audacity, LibreOffice Calc, GIMP, Sweet Home 3D](img/six-apps.png)
<figcaption>Six apps on six virtual screens, on a server with no monitor. None of these windows was ever shown anywhere.</figcaption>
</figure>

## The short way

```bash
sudo apt install xvfb
xvfb-run -a -s "-screen 0 1280x800x24" inkscape drawing.svg
```

`-a` picks a free screen number. That is enough for an app that does its work and ends.

## A screen that you can look at

```bash
sudo apt install xvfb dbus-x11 at-spi2-core imagemagick python3-gi gir1.2-atspi-2.0
```

```bash title="private_desktop.sh"
--8<-- "docs/guides/code/private_desktop.sh"
```

```bash
bash private_desktop.sh homebank.png homebank example.xhb
READ=read_window.py bash private_desktop.sh homebank.png homebank example.xhb   # and the controls as text
```

[read_window.py](automate-desktop-app-without-api.md) prints each button and field of the window.

What the less obvious lines do:

- `dbus-run-session` gives the app a message bus of its own. Many GTK apps wait for one, and accessibility needs it.
- `GTK_MODULES`, `QT_LINUX_ACCESSIBILITY_ALWAYS_ON` make older GTK and Qt apps publish their controls. Without a screen reader they do not do it by themselves.
- `unset WAYLAND_DISPLAY`: on a computer with Wayland the app would else open on your real screen.
- `trap` stops the virtual screen, also when something fails.

## When it does not work

| What you see | Reason | Fix |
| --- | --- | --- |
| `cannot open display` | `DISPLAY` is not set or Xvfb is not up yet | wait a second, check `xdpyinfo -display :77` |
| A black picture | the app was not ready | wait longer (`WAIT=15`), or wait for its window with `xdotool search --sync --name` |
| The window is small in a corner | there is no window manager | start `openbox &` first, it also makes "maximize" work |
| Dialogs do not get the keyboard | the same | the same |
| OpenGL errors | no graphics card | `LIBGL_ALWAYS_SOFTWARE=1`, and `+extension GLX` for Xvfb |
| It works alone and not twice at once | both use one settings folder or screen number | another `HOME` and another number for each |

For the pictures above we waited between 9 seconds (HomeBank) and 18 seconds (the Java app), with three apps starting at once.

## In GitHub Actions

```yaml
- run: sudo apt-get update && sudo apt-get install -y xvfb
- run: xvfb-run -a npm test
```

## Watch it live

```bash
x11vnc -display :77 -localhost -viewonly &
```

Then connect a VNC viewer to `localhost:5900`. Without `-localhost` everybody in the network can look at it.

## Questions

### Do I need this for a browser?

No. Chromium and Firefox have a headless mode of their own.

### Xvfb or a container?

Both, often: the container has Xvfb in it. The container separates files and network, Xvfb only the screen. An app in Xvfb can read your whole home folder.

### Is there the same for Wayland, Windows or macOS?

For Wayland there is `weston --backend=headless`. Windows and macOS have no such thing: there a virtual machine or a second user session does the job.

## For agents

An agent that operates desktop apps should have a screen of its own. Else it moves your mouse, and your click lands in its dialog. [nightskill](../developers.md), our open source tool, starts each learned app on such a private screen by itself, with a window manager and the bus, and stops it half an hour after the last call. [How that is set up](../platforms.md).

## Read next

- [Automate a Java Swing app](automate-java-swing-app.md): when the window shows no controls.
- [Automate Audacity](audacity-with-ai-agent.md): an app that also has a script pipe.
- [Set up OBS with a script or an agent](obs-with-ai-agent.md): an app that you can control over a WebSocket.
- [OpenClaw with desktop apps](openclaw-desktop-apps.md): give OpenClaw a screen of its own.
