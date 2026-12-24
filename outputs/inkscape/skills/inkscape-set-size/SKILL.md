---
name: inkscape-set-size
description: Selects everything in the drawing and sets its width and height to the given values. Returns the drawing with the selection resized to those dimensions. Works on Inkscape; returns what the app shows after the last step.
---

# Inkscape Set Size

Selects everything in the drawing and sets its width and height to the given values. Returns the drawing with the selection resized to those dimensions.

An agent did this task once in Inkscape, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `inkscape_set_size` on the `nightskill-inkscape` MCP server
(`width`: width to set, in the document units (for example 80); `height`: height to set, in the document units (for example 60)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'Edit': open the Edit menu to find Select All
2. Click menu item 'Select All': select everything in the drawing
3. Type `{width}` into spin button 'W' (replacing its content): set the width of the selection
4. Type `{height}` into spin button 'H' (replacing its content): set the height of the selection
5. Press `Return`: confirm the height so it is applied
6. Read the result (fields)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### inkscape_make_qr_code -> inkscape_set_size

1. `inkscape_make_qr_code` (Creates a QR code of a given text or link in the open Inkscape document, placed on the page): leaves the app ready for `inkscape_set_size`.
2. `inkscape_set_size` (Selects everything in the drawing and sets its width and height to the given values): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
inkscape_make_qr_code(text="https://example.com")
inkscape_set_size(width="80", height="60")  # shows "80"
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
