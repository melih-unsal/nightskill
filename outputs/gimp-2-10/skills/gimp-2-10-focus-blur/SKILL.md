---
name: gimp-2-10-focus-blur
description: Applies a Focus Blur to the current layer with a chosen blur shape, method and radius. Returns the window title after applying. Works on GNU Image Manipulation Program; returns Window title of the edited image (gains an asterisk).
---

# Gimp 2 10 Focus Blur

Applies a Focus Blur to the current layer with a chosen blur shape, method and radius. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_focus_blur` on the `nightskill-gimp-2-10` MCP server
(`blur_type`: Blur shape; `blur_radius`: Out-of-focus blur radius, e.g. 10).
It returns: Window title of the edited image (gains an asterisk).

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Blur'
4. Click menu item 'Focus Blur...'
5. Choose `{blur_type}` in combo box 'Circle'
6. Type `{blur_radius}` into spin button 'Out-of-focus blur radius' (replacing its content)
7. Press `Tab`
8. Click push button 'OK'
9. Wait 2.0 s
10. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#12.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
