---
name: gimp-2-10-normal-map
description: Creates a normal map from the image brightness with a height scale. Returns the window title after applying. Works on GNU Image Manipulation Program; returns window title of the edited image.
---

# Gimp 2 10 Normal Map

Creates a normal map from the image brightness with a height scale. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_normal_map` on the `nightskill-gimp-2-10` MCP server
(`height_scale`: Height scale, e.g. 5.00).
It returns: window title of the edited image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Generic'
4. Click menu item 'Normal Map...'
5. Type `{height_scale}` into spin button 'The amount by which to scale the height values' (replacing its content)
6. Press `Tab`
7. Click push button 'OK'
8. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
