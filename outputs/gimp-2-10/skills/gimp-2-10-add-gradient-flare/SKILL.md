---
name: gimp-2-10-add-gradient-flare
description: Adds a gradient flare to the open image using a chosen flare gradient. Returns the window title after applying, which gains an asterisk. Works on GNU Image Manipulation Program; returns Window title of the edited image.
---

# Gimp 2 10 Add Gradient Flare

Adds a gradient flare to the open image using a chosen flare gradient. Returns the window title after applying, which gains an asterisk.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_add_gradient_flare` on the `nightskill-gimp-2-10` MCP server
(`gradient`: Flare gradient name).
It returns: Window title of the edited image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Light and Shadow'
4. Click menu item 'Gradient Flare...'
5. Click page tab 'Selector'
6. Click table cell '{gradient}'
7. Click push button 'OK'
8. Wait 2.0 s
9. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
