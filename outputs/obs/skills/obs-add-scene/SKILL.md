---
name: obs-add-scene
description: Adds a new scene with the given name to the Scenes panel of OBS Studio and lists it there. Returns the updated list of scenes. Works on OBS Studio; returns what the app shows after the last step.
---

# Obs Add Scene

Adds a new scene with the given name to the Scenes panel of OBS Studio and lists it there. Returns the updated list of scenes.

An agent did this task once in OBS Studio, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `obs_add_scene` on the `nightskill-obs` MCP server
(`scene_name`: name of the new scene (for example Intro)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click push button 'Add': open the Add Scene dialog from the Scenes panel
2. Type `{scene_name}` into text (replacing its content): name the new scene {scene_name} in the dialog
3. Click push button 'OK': confirm the name so the scene is added to the list
4. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
