---
name: gimp-2-10-adjust-curves
description: Opens the Curves dialog, picks the channel and curve type, and applies. Returns the window title. Works on GNU Image Manipulation Program; returns window title.
---

# Gimp 2 10 Adjust Curves

Opens the Curves dialog, picks the channel and curve type, and applies. Returns the window title.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_adjust_curves` on the `nightskill-gimp-2-10` MCP server
(`channel`: Channel to edit).
It returns: window title

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Colors'
3. Click menu item 'Curves...'
4. Choose `{channel}` in combo box 'Value'
5. Click push button 'OK'
6. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
