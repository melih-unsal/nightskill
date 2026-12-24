---
name: inkscape-rotate-drawing
description: Rotates all objects in the open Inkscape drawing 90 degrees clockwise by selecting everything and using the Object menu rotate command. Returns the drawing with its objects turned, with the selection still active. Works on Inkscape; returns what the app shows after the last step.
---

# Inkscape Rotate Drawing

Rotates all objects in the open Inkscape drawing 90 degrees clockwise by selecting everything and using the Object menu rotate command. Returns the drawing with its objects turned, with the selection still active.

An agent did this task once in Inkscape, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown).

## Fastest way: the MCP tool

Call `inkscape_rotate_drawing` on the `nightskill-inkscape` MCP server
(no arguments).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'Edit': open the Edit menu to reach Select All
2. Click menu item 'Select All': select all objects in the drawing so they can be rotated together
3. Click menu 'Object': open the Object menu to reach the rotate command
4. Click menu item 'Rotate 90° CW': rotate the selection 90 degrees clockwise
5. Read the result (texts)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### inkscape_make_qr_code -> inkscape_rotate_drawing

1. `inkscape_make_qr_code` (Creates a QR code of a given text or link in the open Inkscape document, placed on the page): leaves the app ready for `inkscape_rotate_drawing`.
2. `inkscape_rotate_drawing` (Rotates all objects in the open Inkscape drawing 90 degrees clockwise by selecting everything and...): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
inkscape_make_qr_code(text="https://example.com")
inkscape_rotate_drawing()  # shows "Group of 2 objects in layer Layer 1."
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
