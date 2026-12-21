---
name: gimp-2-10-emboss-legacy
description: Applies the legacy Emboss filter to the open image's layer in bumpmap or emboss mode. Returns the window title, which gains an asterisk once the image is modified. Works on GNU Image Manipulation Program; returns window title of the edited image.
---

# Gimp 2 10 Emboss Legacy

Applies the legacy Emboss filter to the open image's layer in bumpmap or emboss mode. Returns the window title, which gains an asterisk once the image is modified.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_emboss_legacy` on the `nightskill-gimp-2-10` MCP server
(`mode`: Filter mode; `depth`: Depth, e.g. 20; `elevation`: Elevation, e.g. 45; `azimuth`: Azimuth, e.g. 30).
It returns: window title of the edited image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Distorts'
4. Click menu item 'Emboss (legacy)...'
5. Click radio button '{mode}'
6. Type `{depth}` into spin button 'Depth' (replacing its content)
7. Press `Tab`
8. Type `{elevation}` into spin button 'Elevation' (replacing its content)
9. Press `Tab`
10. Type `{azimuth}` into spin button 'Azimuth' (replacing its content)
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
