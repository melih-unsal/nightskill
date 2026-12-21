---
name: gimp-2-10-threshold
description: Opens Threshold on the active layer and confirms it with defaults, turning the image to black and white. Returns the window title after applying. Works on GNU Image Manipulation Program; returns Window title of the image.
---

# Gimp 2 10 Threshold

Opens Threshold on the active layer and confirms it with defaults, turning the image to black and white. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_threshold` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: Window title of the image

## Steps (what the tool does in the app)

1. Click menu 'Colors'
2. Click menu item 'Threshold...'
3. Click push button 'OK'
4. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
