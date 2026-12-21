---
name: gimp-2-10-save-to-channel
description: Saves the current selection of the open image as a channel for later reuse. Returns the window title of the image. Works on GNU Image Manipulation Program; returns the image window title.
---

# Gimp 2 10 Save To Channel

Saves the current selection of the open image as a channel for later reuse. Returns the window title of the image.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_save_to_channel` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: the image window title

## Steps (what the tool does in the app)

1. Click menu 'Select'
2. Click menu item 'Save to Channel'
3. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
