---
name: gimp-2-10-crop-to-content
description: Crops the open image to its content. Returns the window title with the new image size. Works on GNU Image Manipulation Program; returns Window title with the new size.
---

# Gimp 2 10 Crop To Content

Crops the open image to its content. Returns the window title with the new image size.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_crop_to_content` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: Window title with the new size

## Steps (what the tool does in the app)

1. Click menu 'Image'
2. Click menu item 'Crop to Content'
3. Wait 1.0 s
4. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#86, L2#94, L2#450.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
