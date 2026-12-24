---
name: inkscape-set-opacity-of-all-objects
description: Selects all objects in the open Inkscape document and sets their opacity to a given percentage. Returns the document with every object at that opacity. Works on Inkscape; returns what the app shows after the last step.
---

# Inkscape Set Opacity Of All Objects

Selects all objects in the open Inkscape document and sets their opacity to a given percentage. Returns the document with every object at that opacity.

An agent did this task once in Inkscape, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `inkscape_set_opacity_of_all_objects` on the `nightskill-inkscape` MCP server
(`opacity`: opacity in percent to set on all objects (for example 40)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'Edit': open the Edit menu to reach Select All
2. Click menu item 'Select All': select all objects in the document
3. Type `{opacity}` into spin button 'O' (replacing its content): type the opacity into the O field to set the selection's opacity
4. Press `Return`: press Enter to apply the typed opacity to the selected objects
5. Read the result (texts)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### inkscape_make_qr_code -> inkscape_set_opacity_of_all_objects

1. `inkscape_make_qr_code` (Creates a QR code of a given text or link in the open Inkscape document, placed on the page): leaves the app ready for `inkscape_set_opacity_of_all_objects`.
2. `inkscape_set_opacity_of_all_objects` (Selects all objects in the open Inkscape document and sets their opacity to a given percentage): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
inkscape_make_qr_code(text="https://example.com")
inkscape_set_opacity_of_all_objects(opacity="40")  # shows "Group of 2 objects in layer Layer 1."
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
