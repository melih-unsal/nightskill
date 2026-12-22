---
name: openrocket-save-decal
description: Exports a decal image of the design as a PNG file. Returns the window title. Works on OpenRocket; returns window title.
---

# Openrocket Save Decal

Exports a decal image of the design as a PNG file. Returns the window title.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_save_decal` on the `nightskill-openrocket` MCP server
(`decal`: Decal to export; `file_name`: Full path of the PNG to write).
It returns: window title

## Steps (what the tool does in the app)

1. Click menu 'File'
2. Click menu item 'Save decal image…'
3. Choose `{decal}` in combo box 'decals/BodyStripe.png'
4. Type `{file_name}` into text 'File Name:' (replacing its content)
5. Click push button 'Save'
6. Click push button 'Yes' if it shows
7. Read the result (window)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### openrocket_set_nose_cone -> openrocket_save_decal

1. `openrocket_set_nose_cone` (Changes any settings of 'Nose cone' in one call: Nose cone shape, Length, Base diameter, Wall thi...): leaves the app ready for `openrocket_save_decal`.
2. `openrocket_save_decal` (Exports a decal image of the design as a PNG file): returns window title.

Example, with the arguments of the test that passed:

```
openrocket_set_nose_cone(length=12)
openrocket_save_decal(decal="decals/TailStripe.png", file_name="/tmp/nightskill-samples/TailStripe2.png")  # shows "*A simple model rocket"
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
