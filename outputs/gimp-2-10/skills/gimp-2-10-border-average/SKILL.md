---
name: gimp-2-10-border-average
description: Computes the average colour along the border of the open image with a chosen border thickness. Returns the visible text after the dialog is confirmed. Works on GNU Image Manipulation Program; returns visible text after computing the border average.
---

# Gimp 2 10 Border Average

Computes the average colour along the border of the open image with a chosen border thickness. Returns the visible text after the dialog is confirmed.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_border_average` on the `nightskill-gimp-2-10` MCP server
(`thickness`: Border thickness value as shown in the combo box, e.g. 16).
It returns: visible text after computing the border average

## Steps (what the tool does in the app)

1. Click menu 'Colors'
2. Click menu 'Info'
3. Click menu item 'Border Average...'
4. Choose `{thickness}` in combo box '16'
5. Click push button 'OK'
6. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
