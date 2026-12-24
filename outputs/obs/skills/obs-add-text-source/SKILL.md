---
name: obs-add-text-source
description: Adds a text source with the given name and text to the current scene of OBS Studio and shows it on the canvas. Returns the new source in the Sources list with its text set. Works on OBS Studio; returns what the app shows after the last step.
---

# Obs Add Text Source

Adds a text source with the given name and text to the current scene of OBS Studio and shows it on the canvas. Returns the new source in the Sources list with its text set.

An agent did this task once in OBS Studio, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `obs_add_text_source` on the `nightskill-obs` MCP server
(`source_name`: name of the new text source (for example Title); `text`: text the source shows (for example Hello world)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click push button 'Add (Sources)': open the Add menu under Sources
2. Click menu item 'Text (FreeType 2)': choose the Text (FreeType 2) source type
3. Type `{source_name}` into text (replacing its content): name the new source {source_name}
4. Click push button 'OK': create the text source and open its properties
5. Type `{text}` into text (replacing its content): enter the text in the Text field
6. Click push button 'OK': confirm the text with OK, closing the properties
7. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
