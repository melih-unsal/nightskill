---
title: "Set up OBS with an AI agent or a script: scenes, titles, profiles"
description: "Make OBS scenes, text sources and profiles without clicking: with obs-websocket and Python, by copying the scene file, or from one sentence with an AI agent. The agent took 30 seconds and $0.002."
image: guides/img/obs-done.jpg
date: 2026-12-25
---

# How to set up OBS with a script or an AI agent

**Short answer.** OBS has a WebSocket server built in since version 28. Switch it on under Tools > WebSocket Server Settings and control scenes, sources and recording from Python or from an agent. To copy a finished setup to another computer you need no script at all: export the scene collection and the profile.

<figure class="ns-fig" markdown>
![OBS in studio mode with two scenes and their titles, 7 tool calls, 30 seconds, $0.002](img/obs-done.jpg)
</figure>

## With Python and the WebSocket

```bash
pip install obsws-python
```

```python
import os

import obsws_python as obs

client = obs.ReqClient(host="localhost", port=4455, password=os.environ["OBS_PASSWORD"])
for scene, title in {"Intro": "Season 2", "Interview": "Q and A"}.items():
    client.create_scene(scene)
    client.create_input(scene, f"{scene} title", "text_ft2_source_v2", {"text": title}, True)
client.set_current_program_scene("Intro")
```

The kind of the text source depends on the system: `text_ft2_source_v2` on Linux and macOS, `text_gdiplus_v3` on Windows. `client.get_input_kind_list(False)` tells you what yours has. This is an example from the interface's documentation. We did not run it for this page. What we ran is the agent below.

Keep the password. The WebSocket can start a recording or a stream, so nobody else in your network should reach it.

## Without any code

- **Scene Collection > Export** gives a JSON file with all scenes and sources. Import it on the other computer and correct the paths to pictures and videos.
- **Profile > Export** has the settings for resolution, bitrate and recording. It can also contain your stream key: do not send that folder to anybody.

## From one sentence

<video class="ns-video" src="../../videos/obs.mp4" poster="../../videos/posters/obs.jpg" controls muted loop playsinline preload="none"
       aria-label="Claude Haiku 5.5 sets up OBS Studio from one message: a profile, a scene collection, two scenes with titles and studio mode, 7 tool calls"></video>

"Set up OBS for my podcast: a profile called Podcast and a scene collection called Season 2. Make a scene Intro with the text "Season 2" and a scene Interview with the text "Q and A". Then turn on studio mode."

```text
create_profile(profile_name="Podcast")
create_scene_collection(collection_name="Season 2")
add_scene(scene_name="Intro")
add_text_source(scene="Intro", text="Season 2")
add_scene(scene_name="Interview")
add_text_source(scene="Interview", text="Q and A")
turn_on_studio_mode()
```

Seven calls, 30 seconds, $0.002 with Claude Haiku 5.5.

## Which way for what

| You want | Use |
| --- | --- |
| The same setup on five computers | export and import |
| Switch scenes when something happens | the WebSocket |
| A button on your desk | a stream deck or the WebSocket |
| A new setup, described in words, once | an agent |
| Somebody who directs a live show | a person |

An agent needs a second or more for each step. That is fine before a show and too slow in one.

## Questions

### Can an agent start my stream?

Over the WebSocket, yes. Leave that out of the tools you give it. A stream that starts by mistake cannot be taken back.

### Where does OBS keep its scenes?

On Linux in `~/.config/obs-studio/basic/scenes/`, one JSON file for each collection. Close OBS before you change one, because it writes the file again when it ends.

### Can it place the camera and the slides?

Our tools cannot. With the WebSocket it works: `set_scene_item_transform` takes a position and a size.

## The tools in the video

They are from [nightskill](../developers.md), our open source project, which learned them from OBS's own menus: scene, text source, scene collection, profile, studio mode. `nightskill install obs` adds them to Claude Code or another agent. For anything live, use the WebSocket. [All learned apps](../hub.md).

## Read next

- [Automate Audacity](audacity-with-ai-agent.md): clean up the sound afterwards.
- [Run a GUI app without a screen](run-gui-app-without-screen.md): try a setup without covering your screen.
- [Automate a desktop app that has no API](automate-desktop-app-without-api.md): for apps without a WebSocket server.
