---
name: inkscape-make-qr-code
description: Creates a QR code of a given text or link in the open Inkscape document, placed on the page. Returns the QR code as a vector group in the document. Works on Inkscape; returns what the app shows after the last step.
---

# Inkscape Make Qr Code

Creates a QR code of a given text or link in the open Inkscape document, placed on the page. Returns the QR code as a vector group in the document.

An agent did this task once in Inkscape, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `inkscape_make_qr_code` on the `nightskill-inkscape` MCP server
(`text`: the text or link to encode in the QR code (for example https://example.com)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'Extensions': open the Extensions menu to reach Render, Barcode, QR Code
2. Click menu 'Render': open the Render submenu to find Barcode
3. Click menu 'Barcode': open the Barcode submenu of Render
4. Click menu item 'QR Code...': open the QR Code dialog
5. Type `{text}` into text 'Text' (replacing its content): set the QR text field to the link
6. Click push button 'Apply': apply the QR code with the typed text
7. Click push button 'Close': close the QR Code window now that Apply has run
8. Read the result (window)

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
