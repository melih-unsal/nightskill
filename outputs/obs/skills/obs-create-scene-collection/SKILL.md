---
name: obs-create-scene-collection
description: Creates a new OBS scene collection with the given name through the Scene Collection menu and switches to it. Returns the app showing the new collection as the active one. Works on OBS Studio; returns what the app shows after the last step.
---

# Obs Create Scene Collection

Creates a new OBS scene collection with the given name through the Scene Collection menu and switches to it. Returns the app showing the new collection as the active one.

An agent did this task once in OBS Studio, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `obs_create_scene_collection` on the `nightskill-obs` MCP server
(`collection_name`: name of the new scene collection (for example Interviews)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu item 'Scene Collection': open the Scene Collection menu to find the new collection option
2. Click menu item 'New': open the New scene collection dialog from the Scene Collection submenu
3. Type `{collection_name}` into text (replacing its content): enter the name of the new scene collection
4. Click push button 'OK': confirm the new scene collection name
5. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
