---
name: gimp-2-10-add-supernova
description: Adds a supernova starburst to the layer with given radius and spokes. Returns the window title. Works on GNU Image Manipulation Program; returns window title.
---

# Gimp 2 10 Add Supernova

Adds a supernova starburst to the layer with given radius and spokes. Returns the window title.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_add_supernova` on the `nightskill-gimp-2-10` MCP server
(`radius`: Radius, e.g. 30; `spokes`: Number of spokes, e.g. 100).
It returns: window title

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Light and Shadow'
4. Click menu item 'Supernova...'
5. Type `{radius}` into spin button 'Radius of supernova' (replacing its content)
6. Press `Tab`
7. Type `{spokes}` into spin button 'Number of spokes' (replacing its content)
8. Press `Tab`
9. Click push button 'OK'
10. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
