---
name: gimp-2-10-adjust-brightness-contrast
description: Changes brightness and contrast of the active layer. Returns the visible text after applying. Works on GNU Image Manipulation Program; returns Visible text after applying the change.
---

# Gimp 2 10 Adjust Brightness Contrast

Changes brightness and contrast of the active layer. Returns the visible text after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_adjust_brightness_contrast` on the `nightskill-gimp-2-10` MCP server
(`brightness`: Brightness, e.g. 10; `contrast`: Contrast, e.g. 20).
It returns: Visible text after applying the change.

## Steps (what the tool does in the app)

1. Click menu 'Colors'
2. Click menu item 'Brightness-Contrast...'
3. Type `{brightness}` into spin button 'Brightness' (replacing its content)
4. Press `Tab`
5. Type `{contrast}` into spin button 'Contrast' (replacing its content)
6. Press `Tab`
7. Click push button 'OK'
8. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
