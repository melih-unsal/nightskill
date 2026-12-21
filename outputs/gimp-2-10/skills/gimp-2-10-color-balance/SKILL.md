---
name: gimp-2-10-color-balance
description: Shifts shadows, midtones or highlights of the active layer toward cyan-red, magenta-green or yellow-blue. Returns the visible text after applying. Works on GNU Image Manipulation Program; returns Visible text after applying.
---

# Gimp 2 10 Color Balance

Shifts shadows, midtones or highlights of the active layer toward cyan-red, magenta-green or yellow-blue. Returns the visible text after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_color_balance` on the `nightskill-gimp-2-10` MCP server
(`range`: Tonal range to adjust; `yellow_blue`: Yellow-Blue value, e.g. 10; `magenta_green`: Magenta-Green value, e.g. -5; `cyan_red`: Cyan-Red value, e.g. 15).
It returns: Visible text after applying

## Steps (what the tool does in the app)

1. Click menu 'Colors'
2. Click menu item 'Color Balance...'
3. Click radio button '{range}'
4. Type `{yellow_blue}` into spin button 'Yellow-Blue' (replacing its content)
5. Press `Tab`
6. Type `{magenta_green}` into spin button 'Magenta-Green' (replacing its content)
7. Press `Tab`
8. Type `{cyan_red}` into spin button 'Cyan-Red' (replacing its content)
9. Press `Tab`
10. Click push button 'OK'
11. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
