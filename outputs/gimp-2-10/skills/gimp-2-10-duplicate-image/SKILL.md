---
name: gimp-2-10-duplicate-image
description: Makes a copy of the open image as a new untitled image window, leaving the original untouched. Returns the window title of the new image. Works on GNU Image Manipulation Program; returns Window title of the duplicated image.
---

# Gimp 2 10 Duplicate Image

Makes a copy of the open image as a new untitled image window, leaving the original untouched. Returns the window title of the new image.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_duplicate_image` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: Window title of the duplicated image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Image'
3. Click menu item 'Duplicate'
4. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#83, L2#88.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
