---
title: "Automate a Java Swing app: why the tree is empty and how to fix it"
description: "A Java Swing app shows no controls to automation tools until its accessibility bridge is on. One variable took Sweet Home 3D from 0 to 66 controls. The setting for each system, and a flat furnished by script."
image: guides/img/sweethome-controls.png
date: 2026-12-25
---

# How to automate a Java Swing app

**Short answer.** Java draws its own buttons, so the system does not know them, and tools such as inspectors or AT-SPI scripts show an empty window. Switch on Java's accessibility bridge when the app starts. On Linux that is one variable, and with it Sweet Home 3D went from 0 to 66 visible controls. On Windows run `jabswitch -enable` once.

<figure class="ns-fig" markdown>
![Sweet Home 3D with a thin frame around each button, the lists and the plan](img/sweethome-controls.png)
<figcaption>Every frame is a control that the system knows after the bridge is on. Before that there was none.</figcaption>
</figure>

## Switch it on

=== "Linux"

    ```bash
    sudo apt install libatk-wrapper-java
    export JAVA_TOOL_OPTIONS="-Djavax.accessibility.assistive_technologies=org.GNOME.Accessibility.AtkWrapper -Xbootclasspath/a:/usr/share/java/java-atk-wrapper.jar"
    sweethome3d
    ```

    `JAVA_TOOL_OPTIONS` is read by every Java program, so you do not have to change the app's own start script.

=== "Windows"

    ```bat
    jabswitch -enable
    ```

    It comes with the JDK and JRE, in the `bin` folder. Start the app again after that. Then tools that know the Java Access Bridge see the controls. The normal inspector for UI Automation does not.

=== "macOS"

    Swing apps speak to the macOS accessibility interface by themselves. Allow your terminal under Privacy & Security > Accessibility.

<p class="ns-tested">We ran the first one, on 25 December 2026 on Ubuntu 24.04 with OpenJDK 21. The other two are from the documentation.</p>

## Read the window

With [read_window.py](automate-desktop-app-without-api.md):

```text
$ python3 read_window.py "sweet home"
frame 'Untitled - Sweet Home 3D'
  tool bar ''  at 0,21 size 1024x34
    push button 'Create a new home'  at 16,23 size 28x28
    push button 'Open a home'  at 44,23 size 28x28
    push button 'Save home'  at 72,23 size 28x28
```

Those button names are tooltips. Swing toolbars rarely give their buttons a name: here 0 of 32 had one, and 28 of 32 had a description.

## What is different in Java apps

- **Fields without a label.** Many forms do not link the text "Width:" to the field next to it. Take the label that comes right before the field in the tree.
- **The window's own position is -1,-1** in our output. The controls in it are right.
- **The bridge can crash.** With OpenRocket, a large Swing app, we saw it die every few forms when the garbage collector removed a control that the bridge was about to announce. Giving Java more room for new objects made it rare: `-XX:+UseSerialGC -Xmn1500m -Xmx2000m`. Save often all the same.

## Is there a way without the window?

Look for one first:

1. The app is a `.jar`, so its classes can be called from your own Java, Kotlin or Jython code. OpenRocket is used like that by [orhelper](https://github.com/SilentSys/orhelper).
2. A plug-in: Sweet Home 3D has an interface for plug-ins.
3. The file: a `.sh3d` file is a zip with XML in it.
4. For tests of your own Swing app: AssertJ Swing works inside of the same process and does not need the bridge.

## What you can do with it

<video class="ns-video" src="../../videos/flat.mp4" poster="../../videos/posters/flat.jpg" controls muted loop playsinline preload="none"
       aria-label="Sweet Home 3D is learned, then Claude Code furnishes an empty flat with 18 pieces for 2,992 of 3,000 euro"></video>

Here Claude Code with Haiku 5.5 furnishes an empty flat of 45 square meters from a price list with a limit of 3,000 euro. It placed 18 pieces for 2,992 euro in 6.5 minutes, for $0.02. A script checked the saved plan: prices, walls, overlaps, doors.

<figure class="ns-fig" markdown>
![Two desks with chairs in a room, drawn by Sweet Home 3D](img/flat-photo.jpg)
<figcaption>The work room, drawn by Sweet Home 3D's own photo function.</figcaption>
</figure>

It was the second try. In the first one the kitchen faced the wall, because our request did not say which way an angle turns a piece.

## Questions

### Does this work for JavaFX?

JavaFX has accessibility of its own on Windows and macOS. On Linux it has none, so there you need screenshots.

### Selenium for Swing?

There are drivers of that kind, for example Marathon. They need an agent inside the app, which is fine for your own app and difficult for one you only use.

## Where the agent's tools came from

[nightskill](../developers.md), our open source project, learned Sweet Home 3D from its window: 20 tools in 162 minutes for $2.93, two repair runs included. `nightskill install sweethome3d` gives them to your agent without that cost. It switches the bridge on by itself for Java apps.

## Read next

- [Optimize an OpenRocket design with an agent](openrocket-optimization-ai.md): a Java app that an agent worked in for 17 flights.
- [Run a GUI app without a screen](run-gui-app-without-screen.md): start the app on a server or in CI.
- [Computer use vs MCP tools](computer-use-vs-mcp-tools.md): when looking at the screen is good enough.
