---
name: inkscape-set-page-size
description: Sets the width and height of the page in Inkscape's Document Properties. Returns the document with the page set to the given size. Works on Inkscape; returns what the app shows after the last step.
---

# Inkscape Set Page Size

Sets the width and height of the page in Inkscape's Document Properties. Returns the document with the page set to the given size.

An agent did this task once in Inkscape, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `inkscape_set_page_size` on the `nightskill-inkscape` MCP server
(`width`: page width in mm (for example 120); `height`: page height in mm (for example 80)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'File': open the File menu to reach Document Properties
2. Click menu item 'Document Properties...': open Document Properties from the File menu
3. Type `{width}` into spin button 'Width' (replacing its content): set the page width to {width} mm
4. Type `{height}` into spin button 'Height' (replacing its content): set the page height to {height} mm
5. Read the result (fields)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
