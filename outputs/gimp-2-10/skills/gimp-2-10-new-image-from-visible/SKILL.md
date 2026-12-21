---
name: gimp-2-10-new-image-from-visible
description: Creates a new single-layer image from the visible layers without changing the original. Returns the window title. Works on GNU Image Manipulation Program; returns Window title of the image.
---

# Gimp 2 10 New Image From Visible

Creates a new single-layer image from the visible layers without changing the original. Returns the window title.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_new_image_from_visible` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: Window title of the image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Layer'
3. Click menu item 'New from Visible'
4. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#47.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
