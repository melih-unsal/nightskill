---
name: gimp-2-10-new-image-zoom-fit
description: Creates a blank image and turns on zoom-to-fit so the image fits the window. Returns the window title with the image size. Works on GNU Image Manipulation Program; returns Window title with the image size.
---

# Gimp 2 10 New Image Zoom Fit

Creates a blank image and turns on zoom-to-fit so the image fits the window. Returns the window title with the image size.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_new_image_zoom_fit` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: Window title with the image size

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu item 'New...'
4. Click push button 'OK'
5. Turn check box 'Zoom image when window size changes' on (click it unless it is on already)
6. Read the result (state of check box 'Zoom image when window size changes')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#29, L2#8.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
