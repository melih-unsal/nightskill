---
name: gimp-2-10-drop-shadow
description: Opens an image file from a full path in a new GIMP window so other tools can act on it. Returns the window title with the image size. Works on GNU Image Manipulation Program; returns window title of the opened image.
---

# Gimp 2 10 Drop Shadow

Opens an image file from a full path in a new GIMP window so other tools can act on it. Returns the window title with the image size.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_drop_shadow` on the `nightskill-gimp-2-10` MCP server
(`path`: Path of the image, full or relative to the folder you work in, e.g. /tmp/nightskill-samples/photo.png).
It returns: window title of the opened image

**Destructive:** its name says it removes data (gimp_2_10_drop_shadow). The MCP server marks it with `destructiveHint`, so clients ask
before running it. Confirm with the user before you call it.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu item 'Open...'
4. Type `{path}` into text 'Location' (replacing its content)
5. Press `Return`
6. Wait 2.0 s
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#320, L2#557, L2#588.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
