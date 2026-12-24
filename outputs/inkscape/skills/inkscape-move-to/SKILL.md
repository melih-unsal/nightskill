---
name: inkscape-move-to
description: Moves everything in the open Inkscape drawing to a given X and Y position on the page by selecting all and typing the coordinates into the toolbar. Returns the drawing with all objects moved to that position. Works on Inkscape; returns what the app shows after the last step.
---

# Inkscape Move To

Moves everything in the open Inkscape drawing to a given X and Y position on the page by selecting all and typing the coordinates into the toolbar. Returns the drawing with all objects moved to that position.

An agent did this task once in Inkscape, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `inkscape_move_to` on the `nightskill-inkscape` MCP server
(`x`: the X position to move the selection to (for example 20); `y`: the Y position to move the selection to (for example 30)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'Edit': open the Edit menu to find Select All
2. Click menu item 'Select All': select everything in the drawing
3. Type `{x}` into spin button 'X' (replacing its content): set the selection's X position in the toolbar
4. Type `{y}` into spin button 'Y' (replacing its content): set the selection's Y position in the toolbar
5. Press `Return`: confirm the Y value so the selection moves to the target position
6. Read the result (texts)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### inkscape_make_qr_code -> inkscape_move_to

1. `inkscape_make_qr_code` (Creates a QR code of a given text or link in the open Inkscape document, placed on the page): leaves the app ready for `inkscape_move_to`.
2. `inkscape_move_to` (Moves everything in the open Inkscape drawing to a given X and Y position on the page by selectin...): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
inkscape_make_qr_code(text="https://example.com")
inkscape_move_to(x="20", y="30")  # shows "Group of 2 objects in layer Layer 1. Click selection again to toggle scale/"
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
