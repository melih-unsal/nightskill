---
name: libreoffice-impress-set-layout
description: Changes the layout of the open slide by picking one entry in the Layouts list of the Properties sidebar. Returns the slide with that layout's placeholders for title and content. Works on LibreOffice Impress; returns what the app shows after the last step.
---

# Libreoffice Impress Set Layout

Changes the layout of the open slide by picking one entry in the Layouts list of the Properties sidebar. Returns the slide with that layout's placeholders for title and content.

An agent did this task once in LibreOffice Impress, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `libreoffice_impress_set_layout` on the `nightskill-libreoffice-impress` MCP server
(`layout`: the layout to pick from the Layouts list (for example Title and 2 Content)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click list item '{layout}': picks the layout {layout} in the Layouts list, so the slide gets two content placeholders
2. Read the result (fields)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
