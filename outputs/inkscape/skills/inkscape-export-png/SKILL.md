---
name: inkscape-export-png
description: Exports the drawing of the open Inkscape document as a PNG picture to a given file path. Returns a confirmation that the drawing was exported to that path. Works on Inkscape; returns what the app shows after the last step.
---

# Inkscape Export Png

Exports the drawing of the open Inkscape document as a PNG picture to a given file path. Returns a confirmation that the drawing was exported to that path.

An agent did this task once in Inkscape, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `inkscape_export_png` on the `nightskill-inkscape` MCP server
(`path`: full file path for the PNG file to write (for example /tmp/drawing.png)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'File': open the File menu to reach export
2. Click menu item 'Export...': open the Export dialog to export as PNG
3. Type `{path}` into text (replacing its content): set the export file name to the requested path
4. Click push button 'Export': export the drawing as PNG to that path
5. Read the result (texts)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### inkscape_make_qr_code -> inkscape_export_png

1. `inkscape_make_qr_code` (Creates a QR code of a given text or link in the open Inkscape document, placed on the page): leaves the app ready for `inkscape_export_png`.
2. `inkscape_export_png` (Exports the drawing of the open Inkscape document as a PNG picture to a given file path): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
inkscape_make_qr_code(text="https://example.com")
inkscape_export_png(path="/tmp/drawing.png")  # shows "/tmp/drawing.png."
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
