---
name: inkscape-save-as
description: Saves the open drawing as an SVG file at a given full file path, using Save As in the File menu. Returns the document saved at that path. Works on Inkscape; returns what the app shows after the last step.
---

# Inkscape Save As

Saves the open drawing as an SVG file at a given full file path, using Save As in the File menu. Returns the document saved at that path.

An agent did this task once in Inkscape, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `inkscape_save_as` on the `nightskill-inkscape` MCP server
(`file_path`: full path of the SVG file to save, including the folder and the .svg name (for example /tmp/drawing.svg)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'File': open the File menu to reach Save As
2. Click menu item 'Save As...': open the Save As dialog to save the drawing as SVG at the given path
3. Type `{file_path}` into text 'Name' (replacing its content): enter the full save path in the Name field
4. Click push button 'Save': the file type is Inkscape SVG and the full path in the name writes the SVG file
5. Read the result (window)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### inkscape_make_qr_code -> inkscape_save_as

1. `inkscape_make_qr_code` (Creates a QR code of a given text or link in the open Inkscape document, placed on the page): leaves the app ready for `inkscape_save_as`.
2. `inkscape_save_as` (Saves the open drawing as an SVG file at a given full file path, using Save As in the File menu): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
inkscape_make_qr_code(text="https://example.com")
inkscape_save_as(file_path="/tmp/drawing.svg")
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
