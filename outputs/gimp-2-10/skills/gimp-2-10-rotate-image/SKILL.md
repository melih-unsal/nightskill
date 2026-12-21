---
name: gimp-2-10-rotate-image
description: Rotates the open image 90 degrees clockwise. Returns the window title with the swapped size. Works on GNU Image Manipulation Program; returns Window title with the rotated size.
---

# Gimp 2 10 Rotate Image

Rotates the open image 90 degrees clockwise. Returns the window title with the swapped size.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_rotate_image` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: Window title with the rotated size

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Image'
3. Click menu 'Transform'
4. Click menu item 'Rotate 90° clockwise'
5. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#87, L2#95.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
