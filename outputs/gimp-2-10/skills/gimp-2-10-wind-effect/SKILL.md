---
name: gimp-2-10-wind-effect
description: Applies the Wind filter to the open image's layer with the chosen style, direction and edge. Returns the window title, which gains an asterisk once the image is modified. Works on GNU Image Manipulation Program; returns window title of the edited image.
---

# Gimp 2 10 Wind Effect

Applies the Wind filter to the open image's layer with the chosen style, direction and edge. Returns the window title, which gains an asterisk once the image is modified.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_wind_effect` on the `nightskill-gimp-2-10` MCP server
(`style`: Wind style; `direction`: Wind direction; `edge_mode`: Which edge the effect starts from; `threshold`: Threshold, e.g. 10; `strength`: Strength, e.g. 10).
It returns: window title of the edited image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Distorts'
4. Click menu item 'Wind...'
5. Choose `{style}` in combo box 'Wind'
6. Choose `{direction}` in combo box 'Left'
7. Choose `{edge_mode}` in combo box 'Leading'
8. Type `{threshold}` into spin button 'Higher values restrict the effect to fewer areas of the imag' (replacing its content)
9. Press `Tab`
10. Type `{strength}` into spin button 'Higher values increase the magnitude of the effect' (replacing its content)
11. Press `Tab`
12. Click push button 'OK'
13. Wait 2.0 s
14. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#12, L2#401, L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
