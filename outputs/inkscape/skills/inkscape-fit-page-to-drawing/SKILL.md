---
name: inkscape-fit-page-to-drawing
description: Selects all objects in the drawing and resizes the page to fit them exactly. Returns the drawing with the page boundary matching the objects' bounding box. Works on Inkscape; returns what the app shows after the last step.
---

# Inkscape Fit Page To Drawing

Selects all objects in the drawing and resizes the page to fit them exactly. Returns the drawing with the page boundary matching the objects' bounding box.

An agent did this task once in Inkscape, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown).

## Fastest way: the MCP tool

Call `inkscape_fit_page_to_drawing` on the `nightskill-inkscape` MCP server
(no arguments).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'Edit': open the Edit menu to reach Select All
2. Click menu item 'Select All': select all objects so the page can be fitted to them
3. Click menu 'Edit': open the Edit menu to reach Resize Page to Selection
4. Click menu item 'Resize Page to Selection': resize the page to the selected objects
5. Read the result (fields)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### inkscape_make_qr_code -> inkscape_fit_page_to_drawing

1. `inkscape_make_qr_code` (Creates a QR code of a given text or link in the open Inkscape document, placed on the page): leaves the app ready for `inkscape_fit_page_to_drawing`.
2. `inkscape_fit_page_to_drawing` (Selects all objects in the drawing and resizes the page to fit them exactly): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
inkscape_make_qr_code(text="https://example.com")
inkscape_fit_page_to_drawing()
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
