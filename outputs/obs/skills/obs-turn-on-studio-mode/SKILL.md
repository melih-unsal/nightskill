---
name: obs-turn-on-studio-mode
description: Turns Studio Mode on in OBS Studio by clicking its checkbox in the Controls dock, which shows the preview and program panes side by side. Returns the app with Studio Mode enabled. Works on OBS Studio; returns what the app shows after the last step.
---

# Obs Turn On Studio Mode

Turns Studio Mode on in OBS Studio by clicking its checkbox in the Controls dock, which shows the preview and program panes side by side. Returns the app with Studio Mode enabled.

An agent did this task once in OBS Studio, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown).

## Fastest way: the MCP tool

Call `obs_turn_on_studio_mode` on the `nightskill-obs` MCP server
(no arguments).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click check box 'Studio Mode': Click the Studio Mode checkbox in the Controls dock to enable it, which opens the preview and program panes
2. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
